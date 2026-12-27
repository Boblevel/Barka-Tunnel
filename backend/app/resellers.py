from __future__ import annotations

import base64
import calendar
import hashlib
import hmac
import secrets
import string
import uuid
from contextlib import nullcontext
from datetime import datetime, timezone

from fastapi import Header, HTTPException, status

from .admin_ops import delete_activation_code, list_activation_codes
from .config import settings
from .db import connect, transaction
from .plans import get_plan
from . import reseller_quotas
from .security import activation_code_for_source, code_hash
from .services import now_ts, iso
from .reseller_audit import record_event
from .reseller_deletion import remove_reseller_access
from .reseller_access import RENEWAL_MESSAGE, code_suspended, settle_reseller_pauses


PASSWORD_ITERATIONS = 600_000
SESSION_LIFETIME_SECONDS = 12 * 60 * 60
MAX_ACCOUNT_LIFETIME_SECONDS = 10 * 365 * 24 * 60 * 60


def reseller_panel_url() -> str:
    return f"{settings.public_base_url}/reseller"


def _expiry_timestamp(value: datetime) -> int:
    aware = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    timestamp = int(aware.timestamp())
    now = now_ts()
    if timestamp <= now:
        raise ValueError("La date d'expiration doit être dans le futur.")
    if timestamp - now > MAX_ACCOUNT_LIFETIME_SECONDS:
        raise ValueError("La date d'expiration ne peut pas dépasser 10 ans.")
    return timestamp


def _encode(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _decode(value: str) -> bytes:
    return base64.b64decode(value.encode("ascii"), validate=True)


def _password_digest(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
    )


def _recoverable_password(nonce: str) -> str:
    if not settings.code_secret or settings.code_secret == "CHANGE_ME":
        raise RuntimeError("CODE_SECRET n'est pas configuré")
    digest = hmac.new(settings.code_secret.encode("utf-8"),
                      ("barka-reseller-password-v1:" + nonce).encode("ascii"),
                      hashlib.sha256).digest()
    encoded = base64.urlsafe_b64encode(digest).decode("ascii")
    return encoded[:8] if nonce.startswith("v2:") else "Bt7!" + encoded[:24]


def reseller_credentials(reseller_id: int) -> dict:
    cx = connect()
    try:
        row = cx.execute("SELECT * FROM reseller_accounts WHERE id=? AND deleted_at IS NULL", (reseller_id,)).fetchone()
        if not row:
            raise ValueError("Sous-panel introuvable.")
        password = _recoverable_password(row["password_nonce"]) if row["password_nonce"] else None
        # A changed CODE_SECRET must never display incorrect credentials.
        if password is not None and not _verify_password(password, row):
            password = None
        result = _public_account(row)
        result.update(password=password, password_reset_required=password is None)
        return result
    finally:
        cx.close()


def reset_reseller_password(reseller_id: int) -> dict:
    nonce = "v2:" + secrets.token_hex(32)
    password = _recoverable_password(nonce)
    salt = secrets.token_bytes(16)
    with transaction() as cx:
        row = cx.execute("SELECT id FROM reseller_accounts WHERE id=? AND deleted_at IS NULL", (reseller_id,)).fetchone()
        if not row:
            raise ValueError("Sous-panel introuvable.")
        now = now_ts()
        cx.execute("UPDATE reseller_accounts SET password_hash=?, password_salt=?, password_nonce=?, updated_at=? WHERE id=?",
                   (_encode(_password_digest(password, salt)), _encode(salt), nonce, now, reseller_id))
        _revoke_sessions(cx, reseller_id, now)
        record_event(cx, reseller_id, "password_reset")
    return reseller_credentials(reseller_id)


def renew_reseller_month(reseller_id: int, months: int = 1, expected_expires_at: datetime | None = None) -> dict:
    if type(months) is not int or not 1 <= months <= 120:
        raise ValueError("Indiquez entre 1 et 120 mois.")
    with transaction() as cx:
        row = cx.execute("SELECT * FROM reseller_accounts WHERE id=? AND deleted_at IS NULL", (reseller_id,)).fetchone()
        if not row:
            raise ValueError("Sous-panel introuvable.")
        if expected_expires_at is not None and int(expected_expires_at.timestamp()) != int(row["expires_at"]):
            raise ValueError("L’expiration a changé. Rechargez le sous-panel avant de prolonger.")
        now = now_ts()
        start = datetime.fromtimestamp(max(now, int(row["expires_at"])), timezone.utc)
        month_index = start.year * 12 + start.month - 1 + months
        year, month = month_index // 12, month_index % 12 + 1
        end = start.replace(year=year, month=month, day=min(start.day, calendar.monthrange(year, month)[1]))
        expiry = _expiry_timestamp(end)
        settle_reseller_pauses(cx, reseller_id, now)
        cx.execute("UPDATE reseller_accounts SET expires_at=?, updated_at=? WHERE id=?", (expiry, now, reseller_id))
        _revoke_sessions(cx, reseller_id, now)
        reseller_quotas.renewed(cx, reseller_id, now)
        record_event(cx, reseller_id, "renewed", detail=iso(expiry))
        row = cx.execute("SELECT * FROM reseller_accounts WHERE id=?", (reseller_id,)).fetchone()
        result = {**_public_account(row), "quota_reset": True,
                  "quota": reseller_quotas.summary(cx, row, now)}
    return result


def _generate_password() -> str:
    required = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%+-_"),
    ]
    alphabet = string.ascii_letters + string.digits + "!@#$%+-_"
    required.extend(secrets.choice(alphabet) for _ in range(14))
    secrets.SystemRandom().shuffle(required)
    return "".join(required)


def _public_account(row) -> dict:
    now = now_ts()
    account_status = str(row["status"])
    if int(row["expires_at"]) <= now:
        account_status = "expired"
    return {
        "id": int(row["id"]),
        "username": str(row["username"]),
        "status": account_status,
        "expires_at": datetime.fromtimestamp(
            int(row["expires_at"]), tz=timezone.utc
        ).isoformat().replace("+00:00", "Z"),
        "created_at": datetime.fromtimestamp(
            int(row["created_at"]), tz=timezone.utc
        ).isoformat().replace("+00:00", "Z"),
        "panel_url": reseller_panel_url(),
    }


def public_reseller_account(row) -> dict:
    return _public_account(row)


def find_reseller_by_name(cx, username: str):
    key = username.strip().lower()
    # Use the existing index first. SQLite lower() only maps ASCII characters.
    row = cx.execute(
        "SELECT * FROM reseller_accounts WHERE lower(username)=? AND deleted_at IS NULL", (key,)
    ).fetchone()
    if row is not None:
        return row
    cx.create_function("barka_lower", 1, str.lower)
    return cx.execute(
        "SELECT * FROM reseller_accounts WHERE deleted_at IS NULL AND barka_lower(username)=?", (key,)
    ).fetchone()


def create_reseller(username: str, expires_at: datetime, quota_limit: int = 30) -> dict:
    if type(quota_limit) is not int or quota_limit not in (30, 70):
        raise ValueError("Choisissez 30 ou 70 codes par mois.")
    display_name = username.strip()
    expiry = _expiry_timestamp(expires_at)
    nonce = "v2:" + secrets.token_hex(32)
    password = _recoverable_password(nonce)
    salt = secrets.token_bytes(16)
    digest = _password_digest(password, salt)
    now = now_ts()

    try:
        with transaction() as cx:
            if find_reseller_by_name(cx, display_name) is not None:
                raise ValueError("Ce nom d'utilisateur existe déjà.")
            cursor = cx.execute(
                """
                INSERT INTO reseller_accounts(
                    username, password_hash, password_salt, status,
                    expires_at, created_at, updated_at, password_nonce
                ) VALUES(?,?,?,'active',?,?,?,?)
                """,
                (
                    display_name,
                    _encode(digest),
                    _encode(salt),
                    expiry,
                    now,
                    now,
                    nonce,
                ),
            )
            row = cx.execute(
                "SELECT * FROM reseller_accounts WHERE id=?",
                (cursor.lastrowid,),
            ).fetchone()
            period = reseller_quotas.current_period(cx, row, now)
            cx.execute("UPDATE reseller_quota_periods SET code_limit=? WHERE id=?", (quota_limit, period['id']))
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise ValueError("Ce nom d'utilisateur existe déjà.") from exc
        raise

    result = _public_account(row)
    result["password"] = password
    return result


def list_resellers() -> list[dict]:
    cx = connect()
    try:
        rows = cx.execute(
            """
            SELECT * FROM reseller_accounts
            WHERE deleted_at IS NULL
            ORDER BY id DESC
            """
        ).fetchall()
    finally:
        cx.close()
    return [_public_account(row) for row in rows]


def _revoke_sessions(cx, reseller_id: int, now: int) -> None:
    cx.execute(
        """
        UPDATE reseller_sessions
        SET revoked_at=?
        WHERE reseller_id=? AND revoked_at IS NULL
        """,
        (now, reseller_id),
    )


def freeze_reseller(reseller_id: int) -> dict:
    now = now_ts()
    with transaction() as cx:
        row = cx.execute(
            "SELECT * FROM reseller_accounts WHERE id=? AND deleted_at IS NULL",
            (reseller_id,),
        ).fetchone()
        if not row:
            raise ValueError("Sous-panel introuvable.")
        cx.execute(
            "UPDATE reseller_accounts SET status='frozen', updated_at=? WHERE id=?",
            (now, reseller_id),
        )
        _revoke_sessions(cx, reseller_id, now)
        row = cx.execute(
            "SELECT * FROM reseller_accounts WHERE id=?",
            (reseller_id,),
        ).fetchone()
    return _public_account(row)


def reactivate_reseller(reseller_id: int) -> dict:
    now = now_ts()
    with transaction() as cx:
        row = cx.execute(
            "SELECT * FROM reseller_accounts WHERE id=? AND deleted_at IS NULL",
            (reseller_id,),
        ).fetchone()
        if not row:
            raise ValueError("Sous-panel introuvable.")
        if int(row["expires_at"]) <= now:
            raise ValueError("Prolongez d'abord la date d'expiration de ce sous-panel.")
        cx.execute(
            "UPDATE reseller_accounts SET status='active', updated_at=? WHERE id=?",
            (now, reseller_id),
        )
        row = cx.execute(
            "SELECT * FROM reseller_accounts WHERE id=?",
            (reseller_id,),
        ).fetchone()
    return _public_account(row)


def update_reseller_expiry(reseller_id: int, expires_at: datetime) -> dict:
    expiry = _expiry_timestamp(expires_at)
    now = now_ts()
    with transaction() as cx:
        row = cx.execute(
            "SELECT * FROM reseller_accounts WHERE id=? AND deleted_at IS NULL",
            (reseller_id,),
        ).fetchone()
        if not row:
            raise ValueError("Sous-panel introuvable.")
        settle_reseller_pauses(cx, reseller_id, now)
        cx.execute(
            "UPDATE reseller_accounts SET expires_at=?, updated_at=? WHERE id=?",
            (expiry, now, reseller_id),
        )
        if expiry > int(row["expires_at"]):
            reseller_quotas.renewed(cx, reseller_id, now)
            record_event(cx, reseller_id, "renewed", detail=iso(expiry))
        else:
            updated = cx.execute("SELECT * FROM reseller_accounts WHERE id=?", (reseller_id,)).fetchone()
            reseller_quotas.current_period(cx, updated, now)
        _revoke_sessions(cx, reseller_id, now)
        quota_reset = expiry > int(row["expires_at"])
        row = cx.execute(
            "SELECT * FROM reseller_accounts WHERE id=?",
            (reseller_id,),
        ).fetchone()
        result = {**_public_account(row), "quota_reset": quota_reset,
                  "quota": reseller_quotas.summary(cx, row, now)}
    return result


def delete_reseller(reseller_id: int, *, connection=None) -> None:
    now = now_ts()
    with (nullcontext(connection) if connection is not None else transaction()) as cx:
        row = cx.execute(
            "SELECT id FROM reseller_accounts WHERE id=? AND deleted_at IS NULL",
            (reseller_id,),
        ).fetchone()
        if not row:
            raise ValueError("Sous-panel introuvable.")
        settle_reseller_pauses(cx, reseller_id, now)
        cx.execute(
            """
            UPDATE reseller_accounts
            SET status='frozen', deleted_at=?, updated_at=?, password_nonce=NULL
            WHERE id=?
            """,
            (now, now, reseller_id),
        )
        _revoke_sessions(cx, reseller_id, now)
        remove_reseller_access(cx, reseller_id, now)


def _verify_password(password: str, row) -> bool:
    try:
        actual = _password_digest(password, _decode(str(row["password_salt"])))
        expected = _decode(str(row["password_hash"]))
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def login_reseller(username: str, password: str, client_ip: str | None = None) -> dict:
    cx = connect()
    try:
        row = find_reseller_by_name(cx, username)
    finally:
        cx.close()

    valid_password = False
    if row:
        valid_password = _verify_password(password, row)
    else:
        _password_digest(password, b"\0" * 16)

    now = now_ts()
    if (
        not row
        or not valid_password
        or str(row["status"]) != "active"
        or int(row["expires_at"]) <= now
    ):
        if row:
            with transaction() as tx:
                record_event(tx, int(row["id"]), "login_failed", client_ip)
        if row and valid_password and int(row["expires_at"]) <= now:
            raise ValueError(RENEWAL_MESSAGE)
        raise ValueError("Identifiants invalides ou sous-panel indisponible.")

    token = secrets.token_urlsafe(32)
    token_digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    session_expiry = min(int(row["expires_at"]), now + SESSION_LIFETIME_SECONDS)
    with transaction() as tx:
        current = tx.execute("SELECT * FROM reseller_accounts WHERE id=?", (row["id"],)).fetchone()
        if current["deleted_at"] is None and current["expires_at"] <= now_ts():
            raise ValueError(RENEWAL_MESSAGE)
        if current["deleted_at"] is not None or current["status"] != "active" or current["expires_at"] <= now_ts():
            raise ValueError("Identifiants invalides ou sous-panel indisponible.")
        session_expiry = min(session_expiry, int(current["expires_at"]))
        record_event(tx, int(row["id"]), "login_success", client_ip)
        tx.execute(
            "DELETE FROM reseller_sessions WHERE expires_at<=? OR revoked_at IS NOT NULL",
            (now,),
        )
        tx.execute(
            """
            INSERT INTO reseller_sessions(
                reseller_id, token_hash, created_at, expires_at
            ) VALUES(?,?,?,?)
            """,
            (int(row["id"]), token_digest, now, session_expiry),
        )

    return {
        "token": token,
        "session_expires_at": datetime.fromtimestamp(
            session_expiry, tz=timezone.utc
        ).isoformat().replace("+00:00", "Z"),
        "account": _public_account(row),
    }


def _bearer_token(authorization: str | None) -> str:
    value = (authorization or "").strip()
    scheme, separator, token = value.partition(" ")
    if separator != " " or scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Connexion revendeur requise",
        )
    return token.strip()


def require_reseller(authorization: str | None = Header(default=None)) -> dict:
    token = _bearer_token(authorization)
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = now_ts()
    cx = connect()
    try:
        row = cx.execute(
            """
            SELECT r.*, s.id AS session_id, s.expires_at AS session_expires_at
            FROM reseller_sessions s
            JOIN reseller_accounts r ON r.id=s.reseller_id
            WHERE s.token_hash=?
              AND s.revoked_at IS NULL
              AND r.deleted_at IS NULL
            """,
            (digest,),
        ).fetchone()
    finally:
        cx.close()
    if row and int(row["expires_at"]) <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=RENEWAL_MESSAGE)
    if not row or row["status"] != "active" or int(row["session_expires_at"]) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session revendeur expirée ou refusée. Reconnectez-vous ; si votre sous-panel a expiré, veuillez vous réabonner.",
        )
    return dict(row)


def logout_reseller(authorization: str | None) -> None:
    token = _bearer_token(authorization)
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with transaction() as cx:
        cx.execute(
            "UPDATE reseller_sessions SET revoked_at=? WHERE token_hash=? AND revoked_at IS NULL",
            (now_ts(), digest),
        )


def _issue_reseller_code(reseller_id: int, plan_id: str, duration_seconds: int, request_id: str | None = None) -> str:
    source_ref = f"RESELLER:{reseller_id}:{plan_id}:{uuid.uuid4().hex}"
    code = activation_code_for_source(source_ref)
    now = now_ts()
    with transaction() as cx:
        now = now_ts()
        account = cx.execute(
            """
            SELECT * FROM reseller_accounts
            WHERE id=? AND deleted_at IS NULL AND status='active' AND expires_at>?
            """,
            (reseller_id, now),
        ).fetchone()
        if not account:
            if code_suspended(cx, reseller_id, now):
                raise PermissionError(RENEWAL_MESSAGE)
            raise PermissionError("Sous-panel expiré, gelé ou supprimé.")
        if request_id:
            previous = cx.execute("SELECT plan_id,source_ref FROM reseller_generation_requests WHERE reseller_id=? AND request_id=?", (reseller_id, request_id)).fetchone()
            if previous:
                if previous['plan_id'] != plan_id:
                    raise ValueError("Cette demande correspond déjà à une autre durée.")
                return activation_code_for_source(previous['source_ref'])
        if not plan_id.startswith("test_"):
            period = reseller_quotas.current_period(cx, account, now)
            if period is None or period['remaining'] == 0:
                raise PermissionError("Quota atteint. Les codes de test restent disponibles.")
            cx.execute("UPDATE reseller_quota_periods SET used=used+1 WHERE id=?", (period['id'],))
        if request_id:
            cx.execute("INSERT INTO reseller_generation_requests VALUES(?,?,?,?)", (reseller_id, request_id, plan_id, source_ref))
        cx.execute(
            """
            INSERT INTO activation_codes(
                code_hash, source_ref, plan_id, duration_seconds,
                status, created_at, created_by_reseller_id
            ) VALUES(?,?,?,?, 'issued', ?,?)
            """,
            (
                code_hash(code),
                source_ref,
                plan_id,
                int(duration_seconds),
                now,
                reseller_id,
            ),
        )
        record_event(cx, reseller_id, "code_created", detail=plan_id)
    return code


def generate_reseller_subscription(reseller_id: int, plan_id: str, request_id: str | None = None) -> str:
    plan = get_plan(plan_id)
    if not plan:
        raise ValueError("Offre inconnue.")
    return _issue_reseller_code(
        reseller_id,
        plan_id,
        int(plan["duration_seconds"]),
        request_id,
    )


def generate_reseller_test(reseller_id: int, duration_hours: int = 2, request_id: str | None = None) -> str:
    if type(duration_hours) is not int or duration_hours not in (2, 3, 6):
        raise ValueError("Durée de test autorisée : 2, 3 ou 6 heures.")
    return _issue_reseller_code(reseller_id, f"test_{duration_hours}h", duration_hours * 3600, request_id)


def list_reseller_codes(reseller_id: int, limit: int = 200, offset: int = 0) -> list[dict]:
    return list_activation_codes(limit=limit, reseller_id=reseller_id, offset=offset)


def reset_reseller_stats(reseller_id: int) -> str:
    now = now_ts()
    with transaction() as cx:
        account = cx.execute("SELECT id FROM reseller_accounts WHERE id=? AND deleted_at IS NULL AND status='active' AND expires_at>?", (reseller_id, now)).fetchone()
        if not account:
            raise HTTPException(403, "Sous-panel indisponible.")
        last_id = cx.execute("SELECT COALESCE(MAX(id),0) FROM activation_codes WHERE created_by_reseller_id=?", (reseller_id,)).fetchone()[0]
        for suffix, value in (("id", last_id), ("at", now)):
            cx.execute("INSERT INTO admin_state(key,value,updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at", (f"reseller_stats_{reseller_id}_{suffix}", str(value), now))
        record_event(cx, reseller_id, "stats_reset")
    return iso(now)


def adjust_reseller_quota(reseller_id: int, *, limit: int | None = None, reset: bool = False) -> dict:
    if limit is not None and (type(limit) is not int or not 0 <= limit <= 100000):
        raise ValueError("Le quota doit être un entier entre 0 et 100000.")
    with transaction() as cx:
        account = cx.execute("SELECT * FROM reseller_accounts WHERE id=? AND deleted_at IS NULL", (reseller_id,)).fetchone()
        if not account:
            raise ValueError("Sous-panel introuvable.")
        now = now_ts()
        if int(account['expires_at']) <= now:
            raise ValueError("Renouvelez le sous-panel avant de modifier son quota.")
        period = reseller_quotas.current_period(cx, account, now)
        if period is None:
            raise ValueError("Renouvelez le sous-panel avant de modifier son quota.")
        cx.execute("INSERT OR IGNORE INTO reseller_quota_adjustments(period_id) VALUES(?)", (period['id'],))
        if limit is not None:
            cx.execute("UPDATE reseller_quota_adjustments SET custom_limit=? WHERE period_id=?", (limit, period['id']))
        if reset:
            reseller_quotas.reset_slots(cx, reseller_id, now, manual=True)
            cx.execute("UPDATE reseller_quota_periods SET used=0 WHERE id=?", (period['id'],))
        cx.execute("UPDATE reseller_quota_adjustments SET revision=revision+1 WHERE period_id=?", (period['id'],))
        record_event(cx, reseller_id, "quota_reset" if reset else "quota_customized",
                     detail=f"Cycle {period['starts_at']} ; consommés avant={period['used']} ; plafond={limit if limit is not None else period['code_limit']}")
        return reseller_quotas.summary(cx, account, now)


def reseller_quota(reseller_id: int) -> dict:
    cx = connect()
    try:
        cx.execute("PRAGMA query_only=ON")
        cx.execute("BEGIN")
        account = cx.execute("SELECT * FROM reseller_accounts WHERE id=?", (reseller_id,)).fetchone()
        if not account:
            raise ValueError("Sous-panel introuvable.")
        return reseller_quotas.summary(cx, account, now_ts(), read_only=True)
    except reseller_quotas.QuotaUpdateRequired:
        pass
    finally:
        cx.close()
    with transaction() as cx:
        account = cx.execute("SELECT * FROM reseller_accounts WHERE id=?", (reseller_id,)).fetchone()
        if not account:
            raise ValueError("Sous-panel introuvable.")
        return reseller_quotas.summary(cx, account, now_ts())


def reseller_dashboard_stats(reseller_id: int) -> dict:
    now = now_ts()
    cx = connect()
    try:
        baseline = cx.execute("SELECT value FROM admin_state WHERE key=?", (f"reseller_stats_{reseller_id}_id",)).fetchone()
        since = cx.execute("SELECT value FROM admin_state WHERE key=?", (f"reseller_stats_{reseller_id}_at",)).fetchone()
        row = cx.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status='issued' THEN 1 ELSE 0 END) AS available,
                SUM(
                    CASE
                        WHEN status='redeemed' AND applied_until>? THEN 1
                        ELSE 0
                    END
                ) AS active,
                SUM(
                    CASE
                        WHEN status='redeemed'
                         AND applied_until IS NOT NULL
                         AND applied_until<=? THEN 1
                        ELSE 0
                    END
                ) AS expired
            FROM activation_codes
            WHERE created_by_reseller_id=? AND deleted_at IS NULL AND id>?
            """,
            (now, now, int(reseller_id), int(baseline[0]) if baseline else 0),
        ).fetchone()
    finally:
        cx.close()
    return {
        "stats_reset_at": iso(int(since[0])) if since else None,
        "total": int(row["total"] or 0),
        "available": int(row["available"] or 0),
        "active": int(row["active"] or 0),
        "expired": int(row["expired"] or 0),
    }


def delete_reseller_code(reseller_id: int, code: str) -> tuple[bool, str]:
    success, message = delete_activation_code(code, reseller_id=reseller_id)
    if not success:
        return False, "Code introuvable ou non autorisé."
    return True, message
