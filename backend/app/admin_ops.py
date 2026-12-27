from __future__ import annotations

from contextlib import nullcontext

from .db import connect, transaction
from .security import activation_code_for_source, code_hash
from .services import iso, now_ts
from .reseller_audit import record_event
from .reseller_access import settle_device_pause, settle_reseller_pauses


def _settle_listing(connection, reseller_id, *, own_only=False, redeem=False):
    # Bulk actions already have a transaction and must keep the full check.
    now = now_ts()
    if connection is not None:
        settle_reseller_pauses(connection, reseller_id, now)
        return
    if reseller_id is None and not (own_only or redeem):
        with transaction() as cx:
            settle_reseller_pauses(cx, None, now)
        return
    # A read of the admin lists used to settle *all* expired resellers, even
    # on unrelated devices. Only a shared device can affect these dates.
    cx = connect()
    try:
        if reseller_id is not None:
            expired = cx.execute("""SELECT 1 FROM reseller_accounts
                WHERE id=? AND deleted_at IS NULL AND expires_at<=?""",
                (reseller_id, now)).fetchone()
            if not expired:
                return
        else:
            relevant = ("SELECT 1 FROM redeem_usages u WHERE u.device_id=a.redeemed_device_id"
                        if redeem else """SELECT 1 FROM activation_codes b
                        WHERE b.redeemed_device_id=a.redeemed_device_id
                          AND b.created_by_reseller_id IS NULL AND b.deleted_at IS NULL""")
            affected = cx.execute(f"""SELECT DISTINCT a.redeemed_device_id
                FROM reseller_accounts r CROSS JOIN activation_codes a ON a.created_by_reseller_id=r.id
                WHERE r.deleted_at IS NULL AND r.expires_at<=? AND a.status='redeemed'
                  AND a.deleted_at IS NULL AND a.redeemed_device_id IS NOT NULL
                  AND a.applied_until>MAX(COALESCE(a.applied_from,a.redeemed_at),r.expires_at)
                  AND EXISTS ({relevant})""", (now,)).fetchall()
            if not affected:
                return
    finally:
        cx.close()
    with transaction() as writer:
        at = now_ts()
        if reseller_id is not None:
            settle_reseller_pauses(writer, reseller_id, at)
        else:
            for device in affected:
                settle_device_pause(writer, device[0], at)


def list_activation_codes(limit: int | None = 100, reseller_id: int | None = None, *, connection=None, offset: int = 0, own_only: bool = False) -> list[dict]:
    _settle_listing(connection, reseller_id, own_only=own_only)
    safe_limit = -1 if limit is None else max(1, min(int(limit), 200))
    cx = connection if connection is not None else connect()
    try:
        where = "a.deleted_at IS NULL"
        params: list[int] = []
        if reseller_id is not None:
            where += " AND a.created_by_reseller_id=?"
            params.append(int(reseller_id))
        if own_only:
            where += " AND a.created_by_reseller_id IS NULL"
        params.extend((safe_limit, max(0, offset)))
        rows = cx.execute(
            f"""
            SELECT a.source_ref, a.plan_id, a.duration_seconds, a.status,
                   a.created_at, a.redeemed_at, a.redeemed_device_id,
                   a.applied_from, a.applied_until, a.created_by_reseller_id,
                   r.username AS reseller_username, r.expires_at AS reseller_expires_at
            FROM activation_codes a
            LEFT JOIN reseller_accounts r ON r.id=a.created_by_reseller_id
            WHERE {where}
            ORDER BY a.id DESC
            LIMIT ? OFFSET ?
            """,
            tuple(params),
        ).fetchall()
    finally:
        if connection is None:
            cx.close()

    now = now_ts()
    result: list[dict] = []
    for row in rows:
        source_ref = str(row["source_ref"])
        applied_until = row["applied_until"]
        stored_status = str(row["status"])
        display_status = (
            "expired"
            if stored_status == "redeemed"
            and not (row["plan_id"] == "unlimited" and row["created_by_reseller_id"] is None)
            and applied_until is not None
            and int(applied_until) <= now
            else stored_status
        )
        if (display_status in ("issued", "redeemed") and
                row["created_by_reseller_id"] is not None and
                row["reseller_expires_at"] is not None and int(row["reseller_expires_at"]) <= now):
            display_status = "frozen"
        reseller_username = row["reseller_username"]
        source_type = (
            "PAIEMENT"
            if source_ref.startswith("PAYMENT:")
            else "REVENDEUR"
            if row["created_by_reseller_id"] is not None
            else "ABONNEMENT"
        )
        result.append(
            {
                "code": activation_code_for_source(source_ref),
                "plan_id": row["plan_id"],
                "status": display_status,
                "created_at": iso(int(row["created_at"])),
                "redeemed_at": iso(row["redeemed_at"]),
                "expires_at": iso(applied_until),
                "redeemed_device_id": row["redeemed_device_id"],
                "source_type": source_type,
                "reseller_username": reseller_username,
                "code_type": "test" if str(row["plan_id"]) in {"test_2h", "test_3h", "test_6h"} else "subscription",
                "remaining_seconds": (
                    max(0, int(applied_until) - max(now, int(row["applied_from"] or now)))
                    if applied_until is not None
                    else int(row["duration_seconds"])
                ),
            }
        )
    return result


def revoke_activation_code(code: str, reseller_id: int | None = None) -> tuple[bool, str]:
    hashed = code_hash(code)
    with transaction() as cx:
        row = cx.execute(
            "SELECT id, status, redeemed_device_id FROM activation_codes WHERE code_hash=? AND deleted_at IS NULL"
            + (" AND created_by_reseller_id=?" if reseller_id is not None else ""),
            (hashed, reseller_id) if reseller_id is not None else (hashed,),
        ).fetchone()
        if not row:
            return False, "Code introuvable."
        if row["status"] == "revoked":
            return True, "Ce code est déjà désactivé."
        cx.execute(
            "UPDATE activation_codes SET status='revoked' WHERE id=?",
            (row["id"],),
        )
        if row["redeemed_device_id"]:
            cx.execute(
                "UPDATE devices SET access_disabled=1 WHERE device_id=?",
                (row["redeemed_device_id"],),
            )
    return True, "Accès désactivé. Les profils opérateurs de cet appareil sont gelés."


def reactivate_activation_code(code: str, reseller_id: int | None = None) -> tuple[bool, str]:
    hashed = code_hash(code)
    with transaction() as cx:
        row = cx.execute(
            "SELECT id, status, redeemed_device_id FROM activation_codes WHERE code_hash=? AND deleted_at IS NULL"
            + (" AND created_by_reseller_id=?" if reseller_id is not None else ""),
            (hashed, reseller_id) if reseller_id is not None else (hashed,),
        ).fetchone()
        if not row:
            return False, "Code introuvable."
        if row["status"] != "revoked":
            return True, "Ce code est déjà actif."

        restored_status = "redeemed" if row["redeemed_device_id"] else "issued"
        cx.execute(
            "UPDATE activation_codes SET status=? WHERE id=?",
            (restored_status, row["id"]),
        )
        if row["redeemed_device_id"]:
            other_revoked = cx.execute(
                """
                SELECT COUNT(*) AS n FROM activation_codes
                WHERE redeemed_device_id=? AND status='revoked' AND deleted_at IS NULL
                """,
                (row["redeemed_device_id"],),
            ).fetchone()["n"]
            if int(other_revoked) == 0:
                cx.execute(
                    "UPDATE devices SET access_disabled=0 WHERE device_id=?",
                    (row["redeemed_device_id"],),
                )
    return True, "Accès réactivé."


def delete_activation_code(
    code: str,
    reseller_id: int | None = None,
    *, connection=None,
) -> tuple[bool, str]:
    hashed = code_hash(code)
    now = now_ts()
    with (nullcontext(connection) if connection is not None else transaction()) as cx:
        row = cx.execute(
            """
            SELECT id, status, redeemed_device_id, duration_seconds,
                   applied_from, applied_until, created_by_reseller_id
            FROM activation_codes
            WHERE code_hash=? AND deleted_at IS NULL
              AND (? IS NULL OR created_by_reseller_id=?)
            """,
            (hashed, reseller_id, reseller_id),
        ).fetchone()
        if not row:
            return False, "Code introuvable."

        if row["redeemed_device_id"]:
            settle_device_pause(cx, row["redeemed_device_id"], now)
            row = cx.execute("SELECT * FROM activation_codes WHERE id=?", (row["id"],)).fetchone()
        if row["created_by_reseller_id"] is not None:
            record_event(cx, int(row["created_by_reseller_id"]), "code_deleted",
                         detail="revendeur" if reseller_id is not None else "administrateur")
        # Keep the quota reservation even after deletion; the subscription's
        # original expiration is saved before device grants are compacted.
        if row["created_by_reseller_id"] is not None:
            cx.execute("""INSERT OR IGNORE INTO admin_state(key,value,updated_at)
                SELECT ?, ?, ? WHERE (SELECT plan_id FROM activation_codes WHERE id=?) NOT IN ('test_2h','test_3h','test_6h')""",
                (f"quota_deleted_{row['id']}", str(row['applied_until'] or 0), now, row['id']))
        device_id = row["redeemed_device_id"]
        if device_id:
            device = cx.execute(
                "SELECT subscription_expires_at FROM devices WHERE device_id=?",
                (device_id,),
            ).fetchone()
            current_exp = int(device["subscription_expires_at"] or 0) if device else 0
            applied_from = int(row["applied_from"] or row["applied_until"] or now)
            applied_until = int(row["applied_until"] or (applied_from + int(row["duration_seconds"])))
            remaining_from_code = max(0, applied_until - max(now, applied_from))
            if current_exp > now and remaining_from_code > 0:
                gap_start = max(now, applied_from)
                def compact(value):
                    return None if value is None else value - max(0, min(value, applied_until) - gap_start)
                for table, owner in (("activation_codes", "redeemed_device_id"), ("redeem_usages", "device_id")):
                    grants = cx.execute(f"SELECT id,applied_from,applied_until FROM {table} WHERE {owner}=? AND applied_until>?", (device_id, now)).fetchall()
                    for grant in grants:
                        cx.execute(f"UPDATE {table} SET applied_from=?,applied_until=? WHERE id=?", (compact(grant["applied_from"]), compact(grant["applied_until"]), grant["id"]))
                for claim in cx.execute("SELECT week_start,applied_until FROM weekly_trial_claims WHERE device_id=? AND applied_until>?", (device_id, now)).fetchall():
                    cx.execute("UPDATE weekly_trial_claims SET applied_until=? WHERE device_id=? AND week_start=?", (compact(claim["applied_until"]), device_id, claim["week_start"]))
                new_exp = max(now, current_exp - remaining_from_code)
                cx.execute(
                    """
                    UPDATE devices
                    SET subscription_expires_at=?,
                        subscription_started_at=CASE WHEN ?>? THEN subscription_started_at ELSE NULL END
                    WHERE device_id=?
                    """,
                    (new_exp, new_exp, now, device_id),
                )

        cx.execute(
            "UPDATE activation_codes SET status='revoked', deleted_at=? WHERE id=?",
            (now, row["id"]),
        )

        if device_id:
            remaining_revoked_codes = cx.execute(
                """
                SELECT COUNT(*) AS n FROM activation_codes
                WHERE redeemed_device_id=? AND deleted_at IS NULL AND status='revoked'
                """,
                (device_id,),
            ).fetchone()["n"]
            if int(remaining_revoked_codes) == 0:
                cx.execute(
                    "UPDATE devices SET access_disabled=0 WHERE device_id=?",
                    (device_id,),
                )

    return True, "Code supprimé et temps restant associé retiré."


def list_redeem_codes(limit: int | None = 100, *, connection=None, offset: int = 0) -> list[dict]:
    _settle_listing(connection, None, redeem=True)
    safe_limit = -1 if limit is None else max(1, min(int(limit), 200))
    now = now_ts()
    cx = connection if connection is not None else connect()
    try:
        rows = cx.execute(
            """
            SELECT r.id, r.source_ref, r.duration_seconds, r.max_users, r.status,
                   r.created_at, COUNT(u.id) AS usage_count,
                   SUM(CASE WHEN MIN(u.applied_until, COALESCE(d.subscription_expires_at,u.applied_until))>? THEN 1 ELSE 0 END) AS active_usage_count,
                   SUM(CASE WHEN u.applied_from>? AND MIN(u.applied_until, COALESCE(d.subscription_expires_at,u.applied_until))>u.applied_from THEN 1 ELSE 0 END) AS waiting_usage_count,
                   MAX(u.redeemed_at) AS last_redeemed_at,
                   MAX(MIN(u.applied_until, COALESCE(d.subscription_expires_at,u.applied_until))) AS last_expires_at
            FROM redeem_codes r
            LEFT JOIN redeem_usages u ON u.redeem_code_id=r.id
            LEFT JOIN devices d ON d.device_id=u.device_id
            WHERE r.deleted_at IS NULL
            GROUP BY r.id
            ORDER BY r.id DESC
            LIMIT ? OFFSET ?
            """,
            (now, now, safe_limit, max(0, offset)),
        ).fetchall()
        activations = {int(row["id"]): [] for row in rows}
        ids = list(activations)
        for start in range(0, len(ids), 200):
            batch = ids[start:start + 200]
            marks = ",".join("?" for _ in batch)
            for usage in cx.execute(
                f"SELECT redeem_code_id,redeemed_at FROM redeem_usages WHERE redeem_code_id IN ({marks}) ORDER BY redeemed_at,id",
                batch,
            ):
                activations[int(usage["redeem_code_id"])].append(iso(usage["redeemed_at"]))
    finally:
        if connection is None:
            cx.close()

    result: list[dict] = []
    for row in rows:
        usage_count = int(row["usage_count"])
        active_usage_count = int(row["active_usage_count"] or 0)
        stored_status = str(row["status"])
        display_status = (
            "expired"
            if stored_status == "active"
            and usage_count >= int(row["max_users"])
            and active_usage_count == 0
            else stored_status
        )
        result.append(
            {
                "code": activation_code_for_source(str(row["source_ref"])),
                "status": display_status,
                "duration_seconds": int(row["duration_seconds"]),
                "max_users": int(row["max_users"]),
                "usage_count": usage_count,
                "all_users_finished": usage_count >= int(row["max_users"]) and active_usage_count == 0,
                "unfinished_usage_count": active_usage_count,
                "waiting_usage_count": int(row["waiting_usage_count"] or 0),
                "created_at": iso(int(row["created_at"])),
                "last_redeemed_at": iso(row["last_redeemed_at"]),
                "activation_dates": activations[int(row["id"])],
                "last_expires_at": iso(row["last_expires_at"]),
            }
        )
    return result


def revoke_redeem_code(code: str) -> tuple[bool, str]:
    hashed = code_hash(code)
    with transaction() as cx:
        row = cx.execute(
            "SELECT id, status FROM redeem_codes WHERE code_hash=? AND deleted_at IS NULL",
            (hashed,),
        ).fetchone()
        if not row:
            return False, "Code Redeem introuvable."
        if row["status"] == "revoked":
            return True, "Ce code Redeem est déjà désactivé."
        cx.execute(
            "UPDATE redeem_codes SET status='revoked' WHERE id=?",
            (row["id"],),
        )
    return True, "Code Redeem désactivé. Les nouvelles activations sont bloquées."


def reactivate_redeem_code(code: str) -> tuple[bool, str]:
    hashed = code_hash(code)
    with transaction() as cx:
        row = cx.execute(
            "SELECT id, status FROM redeem_codes WHERE code_hash=? AND deleted_at IS NULL",
            (hashed,),
        ).fetchone()
        if not row:
            return False, "Code Redeem introuvable."
        if row["status"] == "active":
            return True, "Ce code Redeem est déjà actif."
        cx.execute(
            "UPDATE redeem_codes SET status='active' WHERE id=?",
            (row["id"],),
        )
    return True, "Code Redeem réactivé."


def delete_redeem_code(code: str, *, connection=None) -> tuple[bool, str]:
    hashed = code_hash(code)
    now = now_ts()
    with (nullcontext(connection) if connection is not None else transaction()) as cx:
        row = cx.execute(
            "SELECT id FROM redeem_codes WHERE code_hash=? AND deleted_at IS NULL",
            (hashed,),
        ).fetchone()
        if not row:
            return False, "Code Redeem introuvable."

        usages = cx.execute(
            """
            SELECT device_id, applied_from, applied_until
            FROM redeem_usages
            WHERE redeem_code_id=?
            """,
            (row["id"],),
        ).fetchall()
        for usage in usages:
            device = cx.execute(
                "SELECT subscription_expires_at FROM devices WHERE device_id=?",
                (usage["device_id"],),
            ).fetchone()
            current_exp = int(device["subscription_expires_at"] or 0) if device else 0
            applied_from = int(usage["applied_from"] or now)
            applied_until = int(usage["applied_until"] or applied_from)
            remaining_from_code = max(0, applied_until - max(now, applied_from))
            if current_exp > now and remaining_from_code > 0:
                new_exp = max(now, current_exp - remaining_from_code)
                cx.execute(
                    """
                    UPDATE devices
                    SET subscription_expires_at=?,
                        subscription_started_at=CASE WHEN ?>? THEN subscription_started_at ELSE NULL END
                    WHERE device_id=?
                    """,
                    (new_exp, new_exp, now, usage["device_id"]),
                )

        cx.execute(
            "UPDATE redeem_codes SET status='revoked', deleted_at=? WHERE id=?",
            (now, row["id"]),
        )
    return True, "Code Redeem supprimé et temps restant associé retiré aux utilisateurs concernés."


def _admin_state_int(cx, key: str) -> int:
    row = cx.execute(
        "SELECT value FROM admin_state WHERE key=?",
        (key,),
    ).fetchone()
    if not row:
        return 0
    try:
        return max(0, int(row["value"]))
    except (TypeError, ValueError):
        return 0


def reset_admin_stats() -> str:
    now = now_ts()
    with transaction() as cx:
        snapshots = {
            "stats_reset_at": now,
            "stats_devices_rowid": int(
                cx.execute("SELECT COALESCE(MAX(rowid),0) AS n FROM devices").fetchone()["n"]
            ),
            "stats_payments_rowid": int(
                cx.execute("SELECT COALESCE(MAX(rowid),0) AS n FROM payments").fetchone()["n"]
            ),
            "stats_activation_codes_id": int(
                cx.execute("SELECT COALESCE(MAX(id),0) AS n FROM activation_codes").fetchone()["n"]
            ),
            "stats_redeem_codes_id": int(
                cx.execute("SELECT COALESCE(MAX(id),0) AS n FROM redeem_codes").fetchone()["n"]
            ),
            "stats_redeem_usages_id": int(
                cx.execute("SELECT COALESCE(MAX(id),0) AS n FROM redeem_usages").fetchone()["n"]
            ),
        }
        cx.executemany(
            """
            INSERT INTO admin_state(key, value, updated_at)
            VALUES(?,?,?)
            ON CONFLICT(key) DO UPDATE SET
                value=excluded.value,
                updated_at=excluded.updated_at
            """,
            [(key, str(value), now) for key, value in snapshots.items()],
        )
    return iso(now) or ""


def admin_stats_extended() -> dict:
    now = now_ts()
    cx = connect()
    try:
        cx.execute("BEGIN")  # one consistent snapshot across counters
        reset_at = _admin_state_int(cx, "stats_reset_at")
        devices_rowid = _admin_state_int(cx, "stats_devices_rowid")
        payments_rowid = _admin_state_int(cx, "stats_payments_rowid")
        activation_codes_id = _admin_state_int(cx, "stats_activation_codes_id")
        redeem_codes_id = _admin_state_int(cx, "stats_redeem_codes_id")
        redeem_usages_id = _admin_state_int(cx, "stats_redeem_usages_id")

        devices = cx.execute(
            "SELECT COUNT(*) AS n FROM devices WHERE rowid>?",
            (devices_rowid,),
        ).fetchone()["n"]
        users = cx.execute(
            """SELECT COUNT(*) AS n FROM devices
               WHERE last_connect_attempt_at IS NOT NULL
                 AND (rowid>? OR last_connect_attempt_at>?)""",
            (devices_rowid, reset_at),
        ).fetchone()["n"]
        paid = cx.execute(
            """SELECT COUNT(*) AS n FROM payments
               WHERE status='paid' AND (rowid>? OR updated_at>?)""",
            (payments_rowid, reset_at),
        ).fetchone()["n"]
        pending = cx.execute(
            """SELECT COUNT(*) AS n FROM payments
               WHERE status='pending' AND (rowid>? OR updated_at>?)""",
            (payments_rowid, reset_at),
        ).fetchone()["n"]
        issued = cx.execute(
            """SELECT COUNT(*) AS n FROM activation_codes
               WHERE status='issued' AND deleted_at IS NULL AND id>?""",
            (activation_codes_id,),
        ).fetchone()["n"]
        redeemed = cx.execute(
            """SELECT COUNT(*) AS n FROM activation_codes
               WHERE status='redeemed' AND deleted_at IS NULL
                 AND (id>? OR redeemed_at>?)""",
            (activation_codes_id, reset_at),
        ).fetchone()["n"]
        active_subscriptions = cx.execute(
            """SELECT COUNT(d.device_id) AS n
               FROM devices d
               WHERE (d.subscription_expires_at>? OR d.device_id IN (
                   SELECT u.redeemed_device_id FROM activation_codes u WHERE u.redeemed_device_id IS NOT NULL
                     AND u.plan_id='unlimited' AND u.created_by_reseller_id IS NULL
                     AND u.status='redeemed' AND u.deleted_at IS NULL))
                 AND d.access_disabled=0
                 AND (
                     d.rowid>?
                     OR EXISTS(
                         SELECT 1 FROM activation_codes a
                         WHERE a.redeemed_device_id=d.device_id
                           AND a.status='redeemed'
                           AND a.deleted_at IS NULL
                           AND (a.id>? OR a.redeemed_at>?)
                     )
                     OR EXISTS(
                         SELECT 1 FROM redeem_usages u
                         WHERE u.device_id=d.device_id AND u.id>?
                     )
                 )""",
            (now, devices_rowid, activation_codes_id, reset_at, redeem_usages_id),
        ).fetchone()["n"]
        active_trials = cx.execute(
            """SELECT COUNT(*) AS n FROM devices
               WHERE trial_expires_at>?
                 AND (subscription_expires_at IS NULL OR subscription_expires_at<=?)
                 AND NOT EXISTS(SELECT 1 FROM activation_codes u
                     WHERE u.redeemed_device_id=devices.device_id AND u.plan_id='unlimited'
                       AND u.created_by_reseller_id IS NULL AND u.status='redeemed' AND u.deleted_at IS NULL)
                 AND (rowid>? OR trial_started_at>?)""",
            (now, now, devices_rowid, reset_at),
        ).fetchone()["n"]
        enabled_profiles = cx.execute("SELECT COUNT(*) AS n FROM vpn_profiles WHERE enabled=1").fetchone()["n"]
        vpn_online = cx.execute(
            "SELECT COUNT(*) AS n FROM devices WHERE vpn_online_until>?",
            (now,),
        ).fetchone()["n"]
        redeem_active = cx.execute(
            """SELECT COUNT(*) AS n FROM redeem_codes
               WHERE status='active' AND deleted_at IS NULL AND id>?""",
            (redeem_codes_id,),
        ).fetchone()["n"]
        redeem_usages = cx.execute(
            "SELECT COUNT(*) AS n FROM redeem_usages WHERE id>?",
            (redeem_usages_id,),
        ).fetchone()["n"]
    finally:
        cx.close()
    return {
        "devices": int(devices),
        "users": int(users),
        "vpn_online": int(vpn_online),
        "payments_paid": int(paid),
        "payments_pending": int(pending),
        "codes_issued": int(issued),
        "codes_redeemed": int(redeemed),
        "active_subscriptions": int(active_subscriptions),
        "active_trials": int(active_trials),
        "vpn_services_enabled": int(enabled_profiles),
        "redeem_codes_active": int(redeem_active),
        "redeem_usages": int(redeem_usages),
        "stats_reset_at": iso(reset_at) if reset_at > 0 else None,
    }
