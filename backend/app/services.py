from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone

from .config import settings
from .db import connect, transaction
from .plans import get_plan
from .moderation import app_blocked
from .security import activation_code_for_source, code_hash
from .reseller_access import code_suspended, subscription_expiry, settle_device_pause


def now_ts() -> int:
    return int(time.time())


def iso(ts: int | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def trial_week_start(timestamp: int) -> int:
    # Burkina Faso : UTC, lundi 00:00 (1970-01-05 = 345600).
    return ((timestamp - 345600) // 604800) * 604800 + 345600


def _touch_device(cx, device_id, now):
    cx.execute(
        """INSERT INTO devices(device_id, created_at, last_seen_at)
           VALUES(?,?,?)
           ON CONFLICT(device_id) DO UPDATE SET last_seen_at=excluded.last_seen_at""",
        (device_id, now, now),
    )
    settle_device_pause(cx, device_id, now)


def ensure_device(device_id: str) -> None:
    from .db import device_write
    device_write(lambda cx: _touch_device(cx, device_id, now_ts()))


def mark_connection_attempt(device_id: str) -> None:
    from .db import device_write
    def write(cx):
        now = now_ts()
        _touch_device(cx, device_id, now)
        cx.execute("UPDATE devices SET last_connect_attempt_at=? WHERE device_id=?", (now, device_id))
    device_write(write)


def access_state(device_id: str) -> dict:
    ensure_device(device_id)
    return _read_access_state(device_id)


def _read_access_state(device_id: str) -> dict:
    now = now_ts()
    cx = connect()
    try:
        cx.execute("BEGIN")  # One consistent snapshot for time, moderation and grants.
        row = cx.execute(
            "SELECT * FROM devices WHERE device_id=?",
            (device_id,),
        ).fetchone()
        moderated = app_blocked(cx, device_id)
        unlimited_code = cx.execute(
            """SELECT redeemed_at FROM activation_codes
               WHERE redeemed_device_id=? AND plan_id='unlimited'
                 AND created_by_reseller_id IS NULL AND status='redeemed'
                 AND deleted_at IS NULL LIMIT 1""", (device_id,)
        ).fetchone()
        sub_exp = subscription_expiry(cx, device_id, row["subscription_expires_at"], now)
        week = trial_week_start(now)
        claimed = cx.execute(
            "SELECT 1 FROM weekly_trial_claims WHERE device_id=? AND week_start>=? LIMIT 1",
            (device_id, week),
        ).fetchone() is not None
    finally:
        cx.close()

    weekly = {
        "access_revision": int(row["access_revision"]),
        "app_blocked": moderated,
        "trial_week_start": week,
        "trial_week_used": claimed,
        "server_timestamp": now,
    }
    if bool(row["access_disabled"]) or moderated:
        return {
            **weekly,
            "trial_used": row["trial_started_at"] is not None,
            "allowed": False,
            "access_type": "NONE",
            "server_time": iso(now),
            "started_at": None,
            "expires_at": None,
            "remaining_seconds": 0,
        }

    if unlimited_code is not None:
        return {
            **weekly, "trial_used": row["trial_started_at"] is not None,
            "allowed": True, "unlimited": True, "access_type": "SUBSCRIPTION",
            "server_time": iso(now), "started_at": iso(unlimited_code["redeemed_at"]),
            "expires_at": None, "remaining_seconds": 0,
        }

    if sub_exp is not None and int(sub_exp) > now:
        start = row["subscription_started_at"]
        return {
            **weekly,
            "trial_used": row["trial_started_at"] is not None,
            "allowed": True,
            "access_type": "SUBSCRIPTION",
            "server_time": iso(now),
            "started_at": iso(start),
            "expires_at": iso(sub_exp),
            "remaining_seconds": max(0, int(sub_exp) - now),
        }

    trial_exp = row["trial_expires_at"]
    if trial_exp is not None and int(trial_exp) > now:
        start = row["trial_started_at"]
        return {
            **weekly,
            "trial_used": row["trial_started_at"] is not None,
            "allowed": True,
            "access_type": "TRIAL",
            "server_time": iso(now),
            "started_at": iso(start),
            "expires_at": iso(trial_exp),
            "remaining_seconds": max(0, int(trial_exp) - now),
        }

    return {
        "allowed": False,
        **weekly,
        "trial_used": row["trial_started_at"] is not None,
        "access_type": "NONE",
        "server_time": iso(now),
        "started_at": None,
        "expires_at": None,
        "remaining_seconds": 0,
    }


def start_trial(device_id: str) -> tuple[dict, bool, str]:
    ensure_device(device_id)
    # Vérification, crédit et historique dans la même transaction SQLite.
    # BEGIN IMMEDIATE sérialise aussi les processus serveur concurrents.
    started_now = False
    with transaction() as cx:
        now = now_ts()
        week = trial_week_start(now)
        row = cx.execute(
            "SELECT * FROM devices WHERE device_id=?", (device_id,)
        ).fetchone()
        claimed = cx.execute(
            "SELECT 1 FROM weekly_trial_claims WHERE device_id=? AND week_start>=? LIMIT 1",
            (device_id, week),
        ).fetchone()
        if bool(row["access_disabled"]) or app_blocked(cx, device_id):
            message = "Accès désactivé par l’administration."
        elif claimed:
            message = "Cadeau déjà utilisé cette semaine. Disponible lundi à 00 h (Burkina Faso)."
        else:
            subscription_expiry = int(row["subscription_expires_at"] or 0)
            trial_expiry = int(row["trial_expires_at"] or 0)
            expires = max(now, subscription_expiry, trial_expiry) + 7200
            if subscription_expiry > now:
                cx.execute(
                    """
                    UPDATE devices SET subscription_expires_at=?, last_seen_at=?
                    WHERE device_id=?
                    """,
                    (expires, now, device_id),
                )
            else:
                cx.execute(
                    """
                    UPDATE devices SET trial_started_at=?, trial_expires_at=?, last_seen_at=?
                    WHERE device_id=?
                    """,
                    (now, expires, now, device_id),
                )
            cx.execute(
                """
                INSERT INTO weekly_trial_claims(device_id, week_start, claimed_at, applied_until)
                VALUES(?,?,?,?)
                """,
                (device_id, week, now, expires),
            )
            started_now = True
            message = "Cadeau de la semaine activé : 2 heures ajoutées."

    return access_state(device_id), started_now, message


def issue_activation_code(
    source_ref: str,
    plan_id: str,
    payment_reference: str | None = None,
) -> str:
    # Admin-only plan: no arbitrary distant expiration and no paid catalog entry.
    plan = {"duration_seconds": 0} if plan_id == "unlimited" else get_plan(plan_id)
    if not plan:
        raise ValueError("Plan inconnu")

    code = activation_code_for_source(source_ref)
    hashed = code_hash(code)
    now = now_ts()

    with transaction() as cx:
        cx.execute(
            """
            INSERT OR IGNORE INTO activation_codes(
                code_hash, source_ref, plan_id, duration_seconds,
                payment_reference, status, created_at
            ) VALUES(?,?,?,?,?,'issued',?)
            """,
            (
                hashed,
                source_ref,
                plan_id,
                int(plan["duration_seconds"]),
                payment_reference,
                now,
            ),
        )
    return code


def issue_redeem_code(source_ref: str, duration_seconds: int, max_users: int) -> str:
    duration = int(duration_seconds)
    limit = int(max_users)
    if duration <= 0:
        raise ValueError("Durée invalide")
    if limit <= 0:
        raise ValueError("Limite utilisateurs invalide")

    code = activation_code_for_source(source_ref)
    hashed = code_hash(code)
    now = now_ts()
    with transaction() as cx:
        cx.execute(
            """
            INSERT OR IGNORE INTO redeem_codes(
                code_hash, source_ref, duration_seconds, max_users, status, created_at
            ) VALUES(?,?,?,?,'active',?)
            """,
            (hashed, source_ref, duration, limit, now),
        )
    return code


def _redeem_shared_code(cx, device_id: str, hashed: str, now: int) -> tuple[bool, str] | None:
    row = cx.execute(
        "SELECT * FROM redeem_codes WHERE code_hash=? AND deleted_at IS NULL",
        (hashed,),
    ).fetchone()
    if not row:
        return None
    if row["status"] != "active":
        return False, "Ce code Redeem a été désactivé."

    existing = cx.execute(
        "SELECT applied_until FROM redeem_usages WHERE redeem_code_id=? AND device_id=?",
        (row["id"], device_id),
    ).fetchone()
    if existing:
        if int(existing["applied_until"] or 0) <= now:
            return False, "Ce code Redeem a expiré sur cet appareil."
        return True, "Ce code Redeem a déjà été utilisé sur cet appareil."

    usage_count = int(cx.execute(
        "SELECT COUNT(*) AS n FROM redeem_usages WHERE redeem_code_id=?",
        (row["id"],),
    ).fetchone()["n"])
    if usage_count >= int(row["max_users"]):
        return False, "La limite d’utilisateurs de ce code Redeem est atteinte."

    device = cx.execute(
        "SELECT * FROM devices WHERE device_id=?",
        (device_id,),
    ).fetchone()
    current_exp = device["subscription_expires_at"]
    if current_exp is not None and int(current_exp) > now:
        base = int(current_exp)
        started = int(device["subscription_started_at"] or now)
    else:
        base = now
        started = now
    new_exp = base + int(row["duration_seconds"])

    cx.execute(
        """
        UPDATE devices
        SET subscription_started_at=?, subscription_expires_at=?, last_seen_at=?
        WHERE device_id=?
        """,
        (started, new_exp, now, device_id),
    )
    cx.execute(
        """
        INSERT INTO redeem_usages(
            redeem_code_id, device_id, redeemed_at, applied_from, applied_until
        ) VALUES(?,?,?,?,?)
        """,
        (row["id"], device_id, now, base, new_exp),
    )
    return True, "Code Redeem activé avec succès."


def _prioritize_paid_code(cx, device_id, code_id, now):
    """Rotate only the waiting portion ahead of a frozen queue. No new credit."""
    from .reseller_access import _blocked_from
    blocked = _blocked_from(cx, device_id, now)
    if blocked is None or blocked > now:
        return
    boundary = now
    credit = cx.execute("""SELECT applied_from, applied_until, duration_seconds FROM activation_codes
        WHERE id=? AND redeemed_device_id=? AND status='redeemed' AND deleted_at IS NULL""",
        (code_id,device_id)).fetchone()
    if not credit or not credit["applied_until"] or not credit["applied_from"]:
        return
    start,end = int(credit["applied_from"]), int(credit["applied_until"])
    length = end-start
    if start <= boundary or length <= 0 or length > int(credit["duration_seconds"]):
        return
    # Move earlier intervals forward, keeping the total expiry and their remaining lengths.
    cx.execute("""UPDATE activation_codes SET applied_from=MAX(COALESCE(applied_from,redeemed_at),?)+?,
        applied_until=applied_until+? WHERE redeemed_device_id=? AND status='redeemed' AND deleted_at IS NULL
        AND applied_until>? AND applied_until<=? AND id<>?""",
        (boundary,length,length,device_id,boundary,start,code_id))
    cx.execute("""UPDATE redeem_usages SET applied_from=MAX(applied_from,?)+?,applied_until=applied_until+?
        WHERE device_id=? AND applied_until>? AND applied_until<=?
        AND redeem_code_id IN (SELECT id FROM redeem_codes WHERE status='active' AND deleted_at IS NULL)""",
        (boundary,length,length,device_id,boundary,start))
    cx.execute("""UPDATE weekly_trial_claims SET applied_until=applied_until+?
        WHERE device_id=? AND applied_until>? AND applied_until<=?""",(length,device_id,boundary,start))
    cx.execute("UPDATE activation_codes SET applied_from=?,applied_until=? WHERE id=?",
               (boundary,boundary+length,code_id))


def redeem_activation_code(device_id: str, code: str) -> tuple[bool, str, dict]:
    hashed = code_hash(code)
    success = False
    message = "Code invalide."

    # Enrol and check the device inside the same durable transaction as the code.
    with transaction() as cx:
        now = now_ts()
        _touch_device(cx, device_id, now)
        row = cx.execute(
            "SELECT * FROM activation_codes WHERE code_hash=?",
            (hashed,),
        ).fetchone()

        current_device = cx.execute("SELECT access_disabled FROM devices WHERE device_id=?", (device_id,)).fetchone()
        if bool(current_device["access_disabled"]) or app_blocked(cx, device_id):
            message = "Accès désactivé par l’administration."
        elif not row:
            shared_result = _redeem_shared_code(cx, device_id, hashed, now)
            if shared_result is None:
                success = False
                message = "Code invalide."
            else:
                success, message = shared_result
        elif row["deleted_at"] is not None or row["status"] == "revoked":
            success = False
            message = "Ce code a été désactivé."
        elif code_suspended(cx, row["created_by_reseller_id"], now):
            success = False
            message = "Ce code est gelé : le sous-panel du revendeur a expiré. Contactez votre revendeur pour son réabonnement."
        elif row["status"] == "redeemed":
            if row["redeemed_device_id"] == device_id:
                if not str(row["plan_id"]).startswith("test_") and row["applied_until"]:
                    settle_device_pause(cx,device_id,now)
                    _prioritize_paid_code(cx,device_id,row["id"],now)
                    row = cx.execute("SELECT * FROM activation_codes WHERE id=?", (row["id"],)).fetchone()
                unlimited = row["plan_id"] == "unlimited" and row["created_by_reseller_id"] is None
                success = unlimited or int(row["applied_until"] or 0) > now
                message = "Ce code est déjà actif sur cet appareil." if success else "Ce code a expiré sur cet appareil."
            else:
                success = False
                message = "Ce code a déjà été utilisé."
        elif row["status"] != "issued" or any(row[k] is not None for k in
                ("redeemed_device_id", "redeemed_at", "applied_from", "applied_until")):
            success = False
            message = "Ce code a été désactivé."
        elif str(row["plan_id"]).startswith("test_") and cx.execute(
            """SELECT 1 FROM activation_codes WHERE redeemed_device_id=?
               AND status='redeemed' AND deleted_at IS NULL
               AND plan_id IN ('test_2h','test_3h','test_6h') AND applied_until>? LIMIT 1""",
            (device_id, now),
        ).fetchone():
            message = "Un code de test est déjà actif. Attendez sa fin avant d’en activer un autre."
        elif row["plan_id"] == "unlimited" and row["created_by_reseller_id"] is None:
            cx.execute(
                """UPDATE activation_codes SET status='redeemed', redeemed_at=?,
                   redeemed_device_id=?, applied_from=?, applied_until=NULL WHERE id=?""",
                (now, device_id, now, row["id"]),
            )
            success = True
            message = "Abonnement illimité activé avec succès."
        elif str(row["plan_id"]).startswith("test_") and subscription_expiry(cx,device_id,now+1,now) <= now:
            message = "Un forfait est gelé sur cet appareil. Code de test non consommé."
        elif int(row["duration_seconds"] or 0) <= 0:
            message = "Durée du code invalide. Code non consommé."
        else:
            settle_device_pause(cx,device_id,now)
            device = cx.execute(
                "SELECT * FROM devices WHERE device_id=?",
                (device_id,),
            ).fetchone()

            current_exp = device["subscription_expires_at"]
            if current_exp is not None and int(current_exp) > now:
                base = int(current_exp)
                started = int(device["subscription_started_at"] or now)
            else:
                base = now
                started = now

            new_exp = base + int(row["duration_seconds"])

            cx.execute(
                """
                UPDATE devices
                SET subscription_started_at=?,
                    subscription_expires_at=?,
                    last_seen_at=?
                WHERE device_id=?
                """,
                (started, new_exp, now, device_id),
            )

            cx.execute(
                """
                UPDATE activation_codes
                SET status='redeemed', redeemed_at=?, redeemed_device_id=?,
                    applied_from=?, applied_until=?
                WHERE id=?
                """,
                (now, device_id, base, new_exp, row["id"]),
            )

            if not str(row["plan_id"]).startswith("test_"):
                _prioritize_paid_code(cx,device_id,row["id"],now)
            success = True
            message = "Abonnement activé avec succès."

        # An existing balance is never proof that this particular code was used.
        if success and row is not None:
            receipt = cx.execute("""SELECT 1 FROM activation_codes WHERE id=? AND code_hash=?
                AND status='redeemed' AND redeemed_device_id=? AND redeemed_at IS NOT NULL
                AND deleted_at IS NULL AND (applied_until>? OR
                (plan_id='unlimited' AND created_by_reseller_id IS NULL))""",
                (row["id"], hashed, device_id, now)).fetchone()
            if not receipt:
                raise RuntimeError("Activation non confirmée")
    access = _read_access_state(device_id)
    if success and (not access["allowed"] or (int(access["remaining_seconds"]) <= 0 and not access.get("unlimited"))):
        return False, "Aucun temps actif. Actualisez votre accès ou contactez l’administration.", access
    return success, message, access


def create_payment_record(device_id: str, plan_id: str) -> str:
    ensure_device(device_id)
    plan = get_plan(plan_id)
    if not plan:
        raise ValueError("Plan inconnu")

    now = now_ts()
    reference = f"BT-{now}-{uuid.uuid4().hex[:10].upper()}"

    with transaction() as cx:
        cx.execute(
            """
            INSERT INTO payments(
                reference, device_id, plan_id, amount, currency,
                status, created_at, updated_at
            ) VALUES(?,?,?,?,?,'creating',?,?)
            """,
            (
                reference,
                device_id,
                plan_id,
                int(plan["amount"]),
                plan["currency"],
                now,
                now,
            ),
        )
    return reference


def recent_pending_payment(device_id: str, plan_id: str, max_age_seconds: int = 900):
    cutoff = now_ts() - max_age_seconds
    cx = connect()
    try:
        return cx.execute(
            """
            SELECT * FROM payments
            WHERE device_id=? AND plan_id=? AND status='pending'
              AND created_at>=? AND checkout_url IS NOT NULL
            ORDER BY created_at DESC LIMIT 1
            """,
            (device_id, plan_id, cutoff),
        ).fetchone()
    finally:
        cx.close()


def pending_payments_for_reconciliation(
    *,
    max_age_seconds: int = 24 * 60 * 60,
    limit: int = 50,
):
    cutoff = now_ts() - max_age_seconds
    cx = connect()
    try:
        return cx.execute(
            """
            SELECT * FROM payments
            WHERE status='pending' AND payment_provider='saspay'
              AND provider_payment_id IS NOT NULL
              AND created_at>=?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (cutoff, max(1, min(int(limit), 200))),
        ).fetchall()
    finally:
        cx.close()


def update_payment_created(
    reference: str,
    provider_payment_id: str,
    checkout_url: str,
) -> None:
    now = now_ts()
    with transaction() as cx:
        cx.execute(
            """
            UPDATE payments
            SET provider_payment_id=?, checkout_url=?,
                status='pending', updated_at=?
            WHERE reference=?
            """,
            (provider_payment_id, checkout_url, now, reference),
        )


def mark_payment_error(reference: str, message: str) -> None:
    now = now_ts()
    with transaction() as cx:
        cx.execute(
            """
            UPDATE payments
            SET status='error', provider_error=?, updated_at=?
            WHERE reference=?
            """,
            (message[:1000], now, reference),
        )


def get_payment_for_device(reference: str, device_id: str):
    cx = connect()
    try:
        return cx.execute(
            """
            SELECT * FROM payments WHERE reference=? AND device_id=?
            """,
            (reference, device_id),
        ).fetchone()
    finally:
        cx.close()


def get_payment_by_any_reference(
    *,
    local_reference: str | None = None,
    provider_payment_id: str | None = None,
):
    cx = connect()
    try:
        if local_reference:
            row = cx.execute(
                "SELECT * FROM payments WHERE reference=?",
                (local_reference,),
            ).fetchone()
            if row:
                return row
        if provider_payment_id:
            return cx.execute(
                "SELECT * FROM payments WHERE provider_payment_id=?",
                (provider_payment_id,),
            ).fetchone()
        return None
    finally:
        cx.close()


def mark_payment_paid(reference: str) -> str:
    now = now_ts()
    with transaction() as cx:
        payment = cx.execute(
            "SELECT * FROM payments WHERE reference=?",
            (reference,),
        ).fetchone()
        if not payment:
            raise ValueError("Paiement local introuvable")
        if payment["payment_provider"] == "alphapay" and not payment["alphapay_transaction_id"]:
            raise ValueError("Transaction AlphaPay non vérifiée")

        if str(payment["plan_id"]).startswith("reseller_"):
            from .reseller_purchases import fulfill
            fulfill(cx, payment)
            cx.execute("UPDATE payments SET status='paid', updated_at=? WHERE reference=?", (now, reference))
            return ""

        if payment["status"] != "paid":
            source_ref = payment["activation_source_ref"] or f"PAYMENT:{reference}"
            cx.execute(
                """
                UPDATE payments
                SET status='paid', activation_source_ref=?, updated_at=?
                WHERE reference=?
                """,
                (source_ref, now, reference),
            )
        else:
            source_ref = payment["activation_source_ref"] or f"PAYMENT:{reference}"

    code = issue_activation_code(source_ref, payment["plan_id"], reference)
    # La confirmation SasPay appartient déjà à cet appareil : l'abonnement
    # démarre aussitôt, même si l'application est momentanément fermée.
    redeem_activation_code(payment["device_id"], code)
    return code


async def expire_idle_checkout(payment, state: str, *, cancel=False) -> str:
    """Only request expiry on a fresh PENDING status. A local timer cannot prove failure."""
    if (state != "PENDING" or not payment["provider_payment_id"]
            or (not cancel and now_ts() - payment["created_at"] < 300)):
        return state
    from . import payment_gateway as gateway
    from .reseller_checkout import cancel_checkout
    result = (await gateway.cancel_payment(payment) if gateway.is_alpha(payment)
              else await cancel_checkout(payment["provider_payment_id"]))
    return str(result.get("status", "")).upper()


def mark_payment_failed(reference: str) -> None:
    with transaction() as cx:
        cx.execute(
            "UPDATE payments SET status='failed', updated_at=? WHERE reference=? AND status!='paid'",
            (now_ts(), reference),
        )


def activation_code_for_payment(reference: str) -> str | None:
    cx = connect()
    try:
        payment = cx.execute(
            "SELECT * FROM payments WHERE reference=?",
            (reference,),
        ).fetchone()
    finally:
        cx.close()
    if not payment or payment["status"] != "paid" or str(payment["plan_id"]).startswith("reseller_"):
        return None
    source_ref = payment["activation_source_ref"] or f"PAYMENT:{reference}"
    return activation_code_for_source(source_ref)


def register_webhook_event(event_id: str) -> bool:
    with transaction() as cx:
        existing = cx.execute(
            "SELECT event_id FROM webhook_events WHERE event_id=?",
            (event_id,),
        ).fetchone()
        if existing:
            return False
        cx.execute(
            "INSERT INTO webhook_events(event_id, received_at) VALUES(?,?)",
            (event_id, now_ts()),
        )
        return True
