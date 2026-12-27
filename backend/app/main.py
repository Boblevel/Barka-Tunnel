from __future__ import annotations

import asyncio
import base64
import hashlib
import struct
import zlib
import json
import os
import uuid
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, HTMLResponse

from .admin_ops import (
    admin_stats_extended,
    delete_activation_code,
    delete_redeem_code,
    list_activation_codes,
    list_redeem_codes,
    reactivate_activation_code,
    reactivate_redeem_code,
    reset_admin_stats,
    revoke_activation_code,
    revoke_redeem_code,
)
from .panel_management import FilterRequest, filtered_codes, reseller_details, ResellerFilterRequest, filtered_resellers
from .custom_subscriptions import CustomSubscriptionRequest, issue_custom_subscription
from .admin_panel import ADMIN_PANEL_HTML
from .reseller_panel import RESELLER_PANEL_HTML
from .app_updates import (
    get_app_update_admin,
    get_app_update_for_client,
    remove_app_update,
    release_apk_path,
    release_apk_url,
    upsert_app_update,
    set_orange_ip_indicator,
)

from .request_protection import panel_admin, panel_login, panel_read, protect_request
from .config import settings
from .db import connect, init_db, transaction
from .saspay import SasPayError, create_payment, get_payment
from . import payment_gateway as gateway
from .models import (
    AccessResponse,
    ActivationRequest,
    ActivationResponse,
    AdminCodeRequest,
    AdminCodeResponse,
    AdminRedeemCodeListItem,
    AdminRedeemCodeRequest,
    AdminRedeemCodeResponse,
    DeviceRequest,
    VpnPresenceRequest,
    PaymentStartRequest,
    PaymentStartResponse,
    PaymentStatusRequest,
    PaymentStatusResponse,
    PlanResponse,
    TrialStartResponse,
    AdminCodeListItem,
    AdminCodeRevokeRequest,
    AdminCodeRevokeResponse,
    AdminResellerCreateRequest,
    AdminResellerExpiryRequest,
    AdminResellerRenewRequest,
    AdminResellerQuotaRequest,
    AdminStatsResetRequest,
    AppUpdateAdminResponse,
    AppUpdateAdminUpsert,
    AppUpdateResponse,
    OrangeIpIndicatorSettings,
    ResellerGenerateSubscriptionRequest,
    ResellerGenerateTestRequest,
    ResellerLoginRequest,
    AdminVpnProfileResponse,
    AdminVpnProfileUpsert,
    VpnProfileCatalogItem,
    VpnProfileRequest,
    VpnProfileResponse,
)
from .plans import PLANS, get_plan
from .pricing import router as pricing_router, public_plans, create_subscription_quote
from .security import require_admin, verify_saspay_signature
from .resellers import (
    create_reseller,
    adjust_reseller_quota,
    reseller_credentials,
    reset_reseller_password,
    renew_reseller_month,
    delete_reseller,
    delete_reseller_code,
    freeze_reseller,
    generate_reseller_subscription,
    generate_reseller_test,
    list_reseller_codes,
    list_resellers,
    login_reseller,
    logout_reseller,
    public_reseller_account,
    reactivate_reseller,
    reseller_dashboard_stats,
    reseller_quota,
    reset_reseller_stats,
    require_reseller,
    update_reseller_expiry,
)
from .services import (
    access_state,
    activation_code_for_payment,
    create_payment_record,
    get_payment_by_any_reference,
    get_payment_for_device,
    issue_activation_code,
    issue_redeem_code,
    mark_payment_error,
    mark_payment_failed,
    mark_payment_paid,
    mark_connection_attempt,
    now_ts,
    pending_payments_for_reconciliation,
    recent_pending_payment,
    redeem_activation_code,
    register_webhook_event,
    start_trial,
    update_payment_created,
)
from .vpn_profiles import (
    get_profile_for_device,
    list_admin_profiles,
    list_catalog,
    upsert_admin_profile,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_runtime()
    init_db()
    with transaction() as cx:
        cx.execute("""CREATE TABLE IF NOT EXISTS custom_shares(
            lookup TEXT PRIMARY KEY, blob TEXT NOT NULL, deadline INTEGER NOT NULL)""")
        cx.execute("CREATE INDEX IF NOT EXISTS custom_deadline ON custom_shares(deadline)")
        cx.execute("""CREATE TABLE IF NOT EXISTS app_announcements(
            id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL, message TEXT NOT NULL, created INTEGER NOT NULL)""")
        if not any(r[1] == "show_home" for r in cx.execute("PRAGMA table_info(app_announcements)")):
            cx.execute("ALTER TABLE app_announcements ADD COLUMN show_home INTEGER NOT NULL DEFAULT 0")
        columns = {r[1] for r in cx.execute("PRAGMA table_info(app_announcements)")}
        if "poster" not in columns:
            cx.execute("ALTER TABLE app_announcements ADD COLUMN poster BLOB")
        if "poster_sha" not in columns:
            cx.execute("ALTER TABLE app_announcements ADD COLUMN poster_sha TEXT")
        cx.execute("DELETE FROM app_announcements WHERE abs(created) <= strftime('%s','now') - 604800")
    # Avoid closing the last WAL connection between requests. Never hold a
    # transaction or a statement here. Requests keep their own connections.
    keeper = connect()
    try:
        keeper.execute("PRAGMA query_only = ON").close()
        keeper.execute("SELECT 1 FROM sqlite_master LIMIT 1").close()
        task = asyncio.create_task(gateway.reconcile_worker())
        try:
            yield
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    finally:
        keeper.close()


app = FastAPI(
    title="Barka Tunnel Backend",
    version="1.1.0",
    lifespan=lifespan,
    dependencies=[Depends(protect_request)],
)


class PanelListCompression:
    paths = frozenset({
        "/v1/admin/codes", "/v1/admin/redeem-codes", "/v1/admin/resellers",
        "/v1/admin/suggestions", "/v1/admin/moderation",
        "/v1/reseller/overview", "/v1/reseller/codes",
    })

    def __init__(self, app):
        from starlette.middleware.gzip import GZipMiddleware
        self.app = app
        self.compressed = GZipMiddleware(app, minimum_size=2048, compresslevel=2)

    async def __call__(self, scope, receive, send):
        if scope.get("method") == "GET" and scope.get("path") in self.paths:
            encodings = dict(scope["headers"]).get(b"accept-encoding", b"").split(b",")
            if any(item.strip() == b"gzip" for item in encodings):
                return await self.compressed(scope, receive, send)
        return await self.app(scope, receive, send)


app.add_middleware(PanelListCompression)


@app.middleware("http")
async def response_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith(("/v1/admin/", "/v1/reseller", "/v1/payments/", "/v1/vpn/profile", "/v1/access/", "/v1/activation/")):
        response.headers["Cache-Control"] = "no-store"
    return response


from .reseller_purchases import router as reseller_purchase_router
app.include_router(reseller_purchase_router)
app.include_router(pricing_router)
app.include_router(gateway.router)
from .vpn_drafts import router as vpn_drafts_router
app.include_router(vpn_drafts_router)
from .apk_release import router as apk_release_router
app.include_router(apk_release_router)
from .suggestions import router as suggestions_router
app.include_router(suggestions_router)
from .legal import router as legal_router
app.include_router(legal_router)
from .support_config import router as support_router
from .admin_reseller_session import router as admin_reseller_session_router
app.include_router(support_router)
app.include_router(admin_reseller_session_router)


@app.get("/health")
async def health():
    return {
        "ok": True,
        "service": "barka-tunnel-backend",
        "version": "1.1.0",
        "payment_configured": settings.payment_ready,
    }


@app.get("/v1/plans", response_model=list[PlanResponse])
def plans(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return public_plans()

@app.get("/v1/app/update", response_model=AppUpdateResponse)
def app_update(response: Response, version_code: int = 1):
    response.headers["Cache-Control"] = "no-store, max-age=0"
    if version_code < 1:
        raise HTTPException(status_code=400, detail="Version Android invalide")
    return get_app_update_for_client(version_code)



@app.post("/v1/access/check", response_model=AccessResponse)
async def check_access(body: DeviceRequest):
    # Leave FastAPI workers free to serve admin and catalogue requests.
    return await asyncio.to_thread(access_state, body.device_id)


@app.post("/v1/device/connection-attempt")
async def device_connection_attempt(body: DeviceRequest):
    await asyncio.to_thread(mark_connection_attempt, body.device_id)
    return {"ok": True}


def mark_vpn_presence(device_id: str, session_id: str, connected: bool) -> None:
    # The latest session wins; older disconnects cannot terminate a newer session.
    from .db import device_write
    def write(cx):
        now = now_ts()
        if connected:
            cx.execute(
                """UPDATE devices SET vpn_session_id=?, vpn_online_until=?
                   WHERE device_id=?""",
                (session_id, now + 90, device_id),
            )
        else:
            cx.execute(
                "UPDATE devices SET vpn_online_until=0 WHERE device_id=? AND vpn_session_id=?",
                (device_id, session_id),
            )
    device_write(write)


@app.post("/v1/device/vpn-presence")
async def device_vpn_presence(body: VpnPresenceRequest):
    await asyncio.to_thread(mark_vpn_presence, body.device_id, body.session_id, body.connected)
    return {"ok": True}


@app.post("/v1/trial/start", response_model=TrialStartResponse)
def trial_start(body: DeviceRequest):
    access, started_now, message = start_trial(body.device_id)
    return TrialStartResponse(
        **access,
        started_now=started_now,
        message=message,
    )


@app.post("/v1/payments/start", response_model=PaymentStartResponse)
async def payment_start(body: PaymentStartRequest):
    gateway.require_enabled()
    from .pricing import require_payments_enabled
    require_payments_enabled("subscription")
    plan = get_plan(body.plan_id)
    if not plan:
        raise HTTPException(status_code=400, detail="Offre inconnue")

    existing = recent_pending_payment(body.device_id, body.plan_id)
    if existing and (body.expected_amount is None or existing["amount"] == body.expected_amount):
        return PaymentStartResponse(
            success=True,
            checkout_url=existing["checkout_url"],
            payment_reference=existing["reference"],
            status="pending",
            amount=existing["amount"],
            currency=existing["currency"],
        )

    reference, quoted_amount = create_subscription_quote(body.device_id, body.plan_id, body.expected_amount)

    try:
        payment = gateway.by_reference(reference)
        creator = gateway.create_payment if gateway.is_alpha(payment) else create_payment
        provider = await creator(
            amount=quoted_amount,
            currency=plan["currency"],
            description=f"Barka Tunnel — {plan['label']}",
            external_reference=reference,
            customer_name=body.customer_name,
            customer_email=body.customer_email,
        )
    except SasPayError as exc:
        mark_payment_error(reference, str(exc))
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    update_payment_created(
        reference,
        str(provider["id"]),
        str(provider["checkout_url"]),
    )

    return PaymentStartResponse(
        success=True,
        checkout_url=str(provider["checkout_url"]),
        payment_reference=reference,
        status="pending",
        amount=quoted_amount,
        currency=plan["currency"],
    )


@app.post("/v1/payments/status", response_model=PaymentStatusResponse)
async def payment_status(body: PaymentStatusRequest):
    payment = get_payment_for_device(body.payment_reference, body.device_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Paiement introuvable")

    current_status = payment["status"]

    if current_status == "pending" and body.sync_provider and (settings.payment_ready or gateway.is_alpha(payment)):
        provider_lookup = payment["provider_payment_id"] or payment["reference"]
        try:
            remote = await gateway.get_payment(payment) if gateway.is_alpha(payment) else await get_payment(str(provider_lookup))
            remote_status = str(remote.get("status", "")).upper()
            if body.expire_pending or body.cancel_pending:
                from .services import expire_idle_checkout
                remote_status = await expire_idle_checkout(payment, remote_status, cancel=body.cancel_pending)
            if remote_status == "PAID":
                mark_payment_paid(payment["reference"])
                current_status = "paid"
            elif remote_status in {"CANCELLED", "EXPIRED"}:
                mark_payment_failed(payment["reference"])
                current_status = get_payment_for_device(body.payment_reference, body.device_id)["status"]
        except SasPayError:
            # Le webhook reste la source principale. Une erreur de synchronisation
            # ne doit pas transformer un paiement en échec.
            pass

    code = (
        mark_payment_paid(body.payment_reference)
        if current_status == "paid"
        else None
    )

    messages = {
        "creating": "Création du paiement en cours.",
        "pending": "Paiement en attente de confirmation.",
        "paid": "Paiement confirmé. Votre code est prêt.",
        "failed": "Paiement refusé, annulé ou expiré.",
        "error": "Le paiement n'a pas pu être créé.",
    }

    return PaymentStatusResponse(
        payment_reference=body.payment_reference,
        status=current_status,
        activation_code=code,
        message=messages.get(current_status, "Statut inconnu."),
    )


@app.post("/v1/activation/redeem", response_model=ActivationResponse)
def activation_redeem(body: ActivationRequest):
    success, message, access = redeem_activation_code(body.device_id, body.code)
    return ActivationResponse(success=success, message=message, access=access)


@app.get("/v1/vpn/catalog", response_model=list[VpnProfileCatalogItem])
def vpn_catalog():
    # Ce catalogue n'expose aucune configuration sensible.
    return list_catalog()


@app.post("/v1/vpn/profile", response_model=VpnProfileResponse)
async def vpn_profile(body: VpnProfileRequest):
    try:
        return await asyncio.to_thread(get_profile_for_device, body.device_id, body.network_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get(
    "/v1/admin/vpn/profiles",
    response_model=list[AdminVpnProfileResponse],
    dependencies=[Depends(require_admin)],
)
def admin_vpn_profiles():
    return list_admin_profiles()


@app.post(
    "/v1/admin/vpn/profiles",
    response_model=AdminVpnProfileResponse,
    dependencies=[Depends(require_admin)],
)
def admin_vpn_profile_upsert(body: AdminVpnProfileUpsert):
    try:
        return upsert_admin_profile(body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


async def _reconcile_saspay_pending() -> dict[str, int]:
    checked = paid = failed = 0
    for payment in pending_payments_for_reconciliation(limit=50):
        if gateway.is_alpha(payment):
            continue
        provider_id = payment["provider_payment_id"]
        if not provider_id:
            continue
        try:
            remote = await get_payment(str(provider_id))
        except SasPayError:
            continue
        checked += 1
        remote_status = str(remote.get("status", "")).upper()
        if remote_status == "PAID":
            mark_payment_paid(payment["reference"])
            paid += 1
        elif remote_status in {"CANCELLED", "EXPIRED"}:
            mark_payment_failed(payment["reference"])
            failed += 1
    return {"checked": checked, "paid": paid, "failed": failed}


@app.post("/v1/webhooks/saspay")
async def saspay_webhook(
    request: Request,
    x_webhook_signature: str | None = Header(default=None),
    x_webhook_timestamp: str | None = Header(default=None),
    x_webhook_event: str | None = Header(default=None),
):
    raw = await request.body()
    if not verify_saspay_signature(raw, x_webhook_signature, x_webhook_timestamp):
        raise HTTPException(status_code=401, detail="Signature webhook SasPay invalide")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="JSON webhook invalide") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("data", {}), dict):
        raise HTTPException(400, "Structure webhook invalide")
    event_type = str(payload.get("event") or "").strip()
    if x_webhook_event and event_type and x_webhook_event.strip() != event_type:
        raise HTTPException(status_code=400, detail="Type d'événement webhook incohérent")
    data = payload.get("data") or {}
    provider_event_id = str(data.get("id") or data.get("reference") or "")
    event_id = (
        f"saspay:{event_type}:{provider_event_id}"
        if event_type or provider_event_id
        else f"saspay:sha256:{hashlib.sha256(raw).hexdigest()}"
    )
    if not register_webhook_event(event_id):
        return {"ok": True, "duplicate": True}
    reconciliation = {"checked": 0, "paid": 0, "failed": 0}
    if event_type.startswith("transaction."):
        reconciliation = await _reconcile_saspay_pending()
    return {"ok": True, "event": event_type, "reconciliation": reconciliation}


@app.post(
    "/v1/admin/codes",
    response_model=AdminCodeResponse,
    dependencies=[Depends(require_admin)],
)
def admin_codes(body: AdminCodeRequest):
    codes: list[str] = []
    for _ in range(body.count):
        source_ref = f"MANUAL:{uuid.uuid4().hex}"
        codes.append(issue_activation_code(source_ref, body.plan_id))
    return AdminCodeResponse(plan_id=body.plan_id, codes=codes)


@app.post("/v1/admin/codes/custom", response_model=AdminCodeResponse, dependencies=[Depends(require_admin)])
def admin_custom_subscription(body: CustomSubscriptionRequest):
    plan_id, code = issue_custom_subscription(body.days)
    return AdminCodeResponse(plan_id=plan_id, codes=[code])


@app.post(
    "/v1/admin/redeem-codes",
    response_model=AdminRedeemCodeResponse,
    dependencies=[Depends(require_admin)],
)
def admin_redeem_codes(body: AdminRedeemCodeRequest):
    duration_seconds = max(1, int(round(body.duration_hours * 60 * 60)))
    codes: list[str] = []
    for _ in range(body.count):
        source_ref = f"REDEEM:{uuid.uuid4().hex}"
        codes.append(issue_redeem_code(source_ref, duration_seconds, body.max_users))
    return AdminRedeemCodeResponse(
        duration_seconds=duration_seconds,
        max_users=body.max_users,
        codes=codes,
    )


@app.get(
    "/v1/admin/redeem-codes",
    response_model=list[AdminRedeemCodeListItem],
    dependencies=[Depends(panel_admin)],
)
async def admin_redeem_codes_list(limit: int = 100, offset: int = 0):
    return await panel_read(list_redeem_codes, limit, offset=offset)


@app.post(
    "/v1/admin/redeem-codes/revoke",
    response_model=AdminCodeRevokeResponse,
    dependencies=[Depends(require_admin)],
)
def admin_redeem_code_revoke(body: AdminCodeRevokeRequest):
    success, message = revoke_redeem_code(body.code)
    return AdminCodeRevokeResponse(success=success, message=message)


@app.post(
    "/v1/admin/redeem-codes/reactivate",
    response_model=AdminCodeRevokeResponse,
    dependencies=[Depends(require_admin)],
)
def admin_redeem_code_reactivate(body: AdminCodeRevokeRequest):
    success, message = reactivate_redeem_code(body.code)
    return AdminCodeRevokeResponse(success=success, message=message)


@app.post(
    "/v1/admin/redeem-codes/delete",
    response_model=AdminCodeRevokeResponse,
    dependencies=[Depends(require_admin)],
)
def admin_redeem_code_delete(body: AdminCodeRevokeRequest):
    success, message = delete_redeem_code(body.code)
    return AdminCodeRevokeResponse(success=success, message=message)


@app.get("/v1/admin/session", dependencies=[Depends(panel_admin)])
async def admin_session():
    return {"authenticated": True}


@app.get("/v1/admin/stats", dependencies=[Depends(panel_admin)])
async def admin_stats():
    return await panel_read(admin_stats_extended)


@app.post("/v1/admin/stats/reset", dependencies=[Depends(require_admin)])
def admin_stats_reset(body: AdminStatsResetRequest):
    reset_at = reset_admin_stats()
    return {
        "success": True,
        "message": "Les statistiques du tableau de bord ont été réinitialisées sans supprimer les données métier.",
        "reset_at": reset_at,
        "stats": admin_stats_extended(),
    }


@app.get(
    "/v1/admin/codes",
    response_model=list[AdminCodeListItem],
    dependencies=[Depends(panel_admin)],
)
async def admin_codes_list(limit: int = 100, offset: int = 0):
    return await panel_read(list_activation_codes, limit, offset=offset, own_only=True)


@app.post(
    "/v1/admin/codes/revoke",
    response_model=AdminCodeRevokeResponse,
    dependencies=[Depends(require_admin)],
)
def admin_code_revoke(body: AdminCodeRevokeRequest):
    success, message = revoke_activation_code(body.code)
    return AdminCodeRevokeResponse(success=success, message=message)


@app.post(
    "/v1/admin/codes/reactivate",
    response_model=AdminCodeRevokeResponse,
    dependencies=[Depends(require_admin)],
)
def admin_code_reactivate(body: AdminCodeRevokeRequest):
    success, message = reactivate_activation_code(body.code)
    return AdminCodeRevokeResponse(success=success, message=message)


@app.post(
    "/v1/admin/codes/delete",
    response_model=AdminCodeRevokeResponse,
    dependencies=[Depends(require_admin)],
)
def admin_code_delete(body: AdminCodeRevokeRequest):
    success, message = delete_activation_code(body.code)
    return AdminCodeRevokeResponse(success=success, message=message)


@app.get(
    "/v1/admin/resellers",
    dependencies=[Depends(panel_admin)],
)
async def admin_resellers_list():
    return await panel_read(list_resellers)


@app.post(
    "/v1/admin/resellers",
    dependencies=[Depends(require_admin)],
)
def admin_reseller_create(body: AdminResellerCreateRequest):
    try:
        return create_reseller(body.username, body.expires_at, body.quota_limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post(
    "/v1/admin/resellers/{reseller_id}/freeze",
    dependencies=[Depends(require_admin)],
)
def admin_reseller_freeze(reseller_id: int):
    try:
        return freeze_reseller(reseller_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post(
    "/v1/admin/resellers/{reseller_id}/reactivate",
    dependencies=[Depends(require_admin)],
)
def admin_reseller_reactivate(reseller_id: int):
    try:
        return reactivate_reseller(reseller_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post(
    "/v1/admin/resellers/{reseller_id}/expiry",
    dependencies=[Depends(require_admin)],
)
def admin_reseller_expiry(reseller_id: int, body: AdminResellerExpiryRequest):
    try:
        return update_reseller_expiry(reseller_id, body.expires_at)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete(
    "/v1/admin/resellers/{reseller_id}",
    dependencies=[Depends(require_admin)],
)
def admin_reseller_delete(reseller_id: int, body: AdminStatsResetRequest):
    try:
        delete_reseller(reseller_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"success": True, "message": "Sous-panel et codes supprimés. Les accès associés sont révoqués."}


@app.get("/v1/admin/resellers/{reseller_id}/credentials", dependencies=[Depends(panel_admin)])
async def admin_reseller_credentials(reseller_id: int, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return await panel_read(reseller_credentials, reseller_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/v1/admin/resellers/{reseller_id}/quota", dependencies=[Depends(require_admin)])
def admin_reseller_quota(reseller_id: int):
    try:
        return reseller_quota(reseller_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/v1/admin/resellers/{reseller_id}/quota", dependencies=[Depends(require_admin)])
def admin_reseller_quota_update(reseller_id: int, body: AdminResellerQuotaRequest):
    try:
        return adjust_reseller_quota(reseller_id, limit=body.limit)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/v1/admin/resellers/{reseller_id}/quota/reset", dependencies=[Depends(require_admin)])
def admin_reseller_quota_reset(reseller_id: int, body: AdminStatsResetRequest):
    try:
        return adjust_reseller_quota(reseller_id, reset=True)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/v1/admin/resellers/{reseller_id}/password", dependencies=[Depends(require_admin)])
def admin_reseller_password(reseller_id: int, body: AdminStatsResetRequest, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return reset_reseller_password(reseller_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/v1/admin/resellers/{reseller_id}/renew", dependencies=[Depends(require_admin)])
def admin_reseller_renew(reseller_id: int, body: AdminResellerRenewRequest):
    try:
        return renew_reseller_month(reseller_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/v1/admin/resellers/{reseller_id}/codes", dependencies=[Depends(panel_admin)], response_model=list[AdminCodeListItem])
async def admin_reseller_codes(reseller_id: int, limit: int = 100, offset: int = 0):
    return await panel_read(list_reseller_codes, reseller_id, limit, offset)


@app.post("/v1/reseller/login")
async def reseller_login(body: ResellerLoginRequest, request: Request):
    try:
        return await panel_login(login_reseller, body.username, body.password, request.client.host if request.client else None)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


async def panel_reseller(authorization: str | None = Header(default=None)):
    return await panel_read(require_reseller, authorization)


@app.post("/v1/reseller/logout")
def reseller_logout(
    authorization: str | None = Header(default=None),
    _: dict = Depends(require_reseller),
):
    logout_reseller(authorization)
    return {"success": True}


@app.get("/v1/reseller/account")
def reseller_account(account: dict = Depends(require_reseller)):
    return public_reseller_account(account)


@app.get("/v1/reseller/overview")
async def reseller_overview(account: dict = Depends(panel_reseller), limit: int = 200):
    return await panel_read(_reseller_overview, account, limit)


def _reseller_overview(account, limit):
    # Same role checks and public fields as the individual endpoints.
    owner = int(account["id"])
    codes = list_reseller_codes(owner, max(1, min(limit, 200)), 0)
    return {
        "account": public_reseller_account(account),
        "stats": reseller_dashboard_stats(owner),
        "quota": reseller_quota(owner),
        "codes": [AdminCodeListItem.model_validate(row).model_dump(mode="json") for row in codes],
    }


@app.get("/v1/reseller/stats")
def reseller_stats(account: dict = Depends(require_reseller)):
    return reseller_dashboard_stats(int(account["id"]))


@app.post("/v1/reseller/stats/reset")
def reseller_stats_reset(body: AdminStatsResetRequest, account: dict = Depends(require_reseller)):
    reset_at = reset_reseller_stats(int(account["id"]))
    return {"success": True, "reset_at": reset_at, "message": "Vos compteurs ont été réinitialisés. Vos codes et leur historique sont conservés."}


@app.get(
    "/v1/reseller/codes",
    response_model=list[AdminCodeListItem],
)
async def reseller_codes_list(
    limit: int = 200,
    offset: int = 0,
    account: dict = Depends(panel_reseller),
):
    return await panel_read(list_reseller_codes, int(account["id"]), limit, offset)


@app.get("/v1/reseller/quota")
async def reseller_remaining_quota(response: Response, account: dict = Depends(panel_reseller)):
    response.headers["Cache-Control"] = "no-store"
    return await panel_read(reseller_quota, int(account["id"]))


@app.post("/v1/reseller/codes/subscription")
def reseller_subscription_code(
    body: ResellerGenerateSubscriptionRequest,
    account: dict = Depends(require_reseller),
):
    try:
        code = generate_reseller_subscription(int(account["id"]), body.plan_id, body.request_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"plan_id": body.plan_id, "code": code, "quota": reseller_quota(int(account["id"]))}


@app.post("/v1/reseller/codes/test")
def reseller_test_code(
    body: ResellerGenerateTestRequest | None = None,
    account: dict = Depends(require_reseller),
):
    hours = body.duration_hours if body is not None else 2
    try:
        code = generate_reseller_test(int(account["id"]), hours, body.request_id if body else None)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"plan_id": f"test_{hours}h", "duration_seconds": hours * 3600, "code": code, "quota": reseller_quota(int(account["id"]))}


@app.post(
    "/v1/reseller/codes/delete",
    response_model=AdminCodeRevokeResponse,
)
def reseller_code_delete(
    body: AdminCodeRevokeRequest,
    account: dict = Depends(require_reseller),
):
    success, message = delete_reseller_code(int(account["id"]), body.code)
    return AdminCodeRevokeResponse(success=success, message=message)


@app.post("/v1/reseller/codes/revoke", response_model=AdminCodeRevokeResponse)
def reseller_code_revoke(body: AdminCodeRevokeRequest, account: dict = Depends(require_reseller)):
    success, message = revoke_activation_code(body.code, reseller_id=int(account["id"]))
    return AdminCodeRevokeResponse(success=success, message=message)


@app.post("/v1/reseller/codes/reactivate", response_model=AdminCodeRevokeResponse)
def reseller_code_reactivate(body: AdminCodeRevokeRequest, account: dict = Depends(require_reseller)):
    success, message = reactivate_activation_code(body.code, reseller_id=int(account["id"]))
    return AdminCodeRevokeResponse(success=success, message=message)


@app.post("/v1/admin/codes/filter-preview", dependencies=[Depends(require_admin)])
def admin_filter_preview(body: FilterRequest):
    return filtered_codes(body)


@app.post("/v1/admin/resellers/filter-preview", dependencies=[Depends(require_admin)])
def admin_reseller_filter_preview(body: ResellerFilterRequest):
    return filtered_resellers(body)


@app.post("/v1/admin/resellers/delete-filtered", dependencies=[Depends(require_admin)])
def admin_reseller_filter_delete(body: ResellerFilterRequest):
    return filtered_resellers(body, delete=True)


@app.post("/v1/admin/codes/delete-filtered", dependencies=[Depends(require_admin)])
def admin_filter_delete(body: FilterRequest):
    return filtered_codes(body, delete=True)


@app.post("/v1/reseller/codes/filter-preview")
def reseller_filter_preview(body: FilterRequest, account: dict = Depends(require_reseller)):
    return filtered_codes(body, int(account["id"]))


@app.post("/v1/reseller/codes/delete-filtered")
def reseller_filter_delete(body: FilterRequest, account: dict = Depends(require_reseller)):
    return filtered_codes(body, int(account["id"]), delete=True)


@app.get("/v1/admin/resellers/{reseller_id}/details", dependencies=[Depends(panel_admin)])
async def admin_reseller_details(reseller_id: int):
    return await panel_read(reseller_details, reseller_id)


from pydantic import BaseModel as AnnouncementModel, Field as AnnouncementField


class AnnouncementRequest(AnnouncementModel):
    request_id: uuid.UUID
    title: str = AnnouncementField(min_length=1, max_length=80)
    message: str = AnnouncementField(default="", max_length=500)
    show_home: bool = False
    poster: str | None = AnnouncementField(default=None, min_length=1, max_length=800000)


def _poster_bytes(encoded: str) -> bytes:
    """Accept only bounded, non-interlaced canvas PNGs. Discard metadata."""
    error = HTTPException(422, "Affiche PNG invalide ou trop grande")
    try:
        data = base64.b64decode(encoded, validate=True)
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            raise error
        result = bytearray(data[:8])
        offset, row, height = 8, 0, 0
        compressed = bytearray()
        for _ in range(256):
            size, kind = struct.unpack_from(">I4s", data, offset)
            end = offset + size + 12
            chunk = data[offset+8:end-4]
            if end > len(data) or zlib.crc32(kind + chunk) != struct.unpack_from(">I", data, end-4)[0]:
                raise error
            if offset == 8:
                if kind != b"IHDR":
                    raise error
                width, height, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", chunk)
                if not (0 < width <= 1600 and 0 < height <= 1600 and depth == 8
                        and color in (2, 6) and comp == filt == interlace == 0):
                    raise error
                row = 1 + width * (4 if color == 6 else 3)
            elif kind == b"IDAT":
                compressed.extend(chunk)
            elif kind == b"IEND":
                if size or end != len(data) or not compressed:
                    raise error
                decoder = zlib.decompressobj()
                pixels = decoder.decompress(compressed, row * height + 1)
                if not decoder.eof or decoder.unused_data or len(pixels) != row * height or max(pixels[::row]) > 4:
                    raise error
                result.extend(data[offset:end])
                return bytes(result)
            elif not (kind[0] & 32) or kind in (b"acTL", b"fcTL", b"fdAT"):
                raise error
            if kind in (b"IHDR", b"IDAT"):
                result.extend(data[offset:end])
            offset = end
    except (ValueError, struct.error, zlib.error):
        raise error from None
    raise error


@app.post("/v1/admin/announcements/poster", dependencies=[Depends(require_admin)])
async def publish_panel_poster(request: Request):
    from starlette.concurrency import run_in_threadpool
    if request.headers.get("content-type") != "image/png":
        raise HTTPException(415, "Format d’affiche incorrect")
    metadata = request.headers.get("x-notice-meta", "")
    try:
        if not metadata or len(metadata) > 4096:
            raise ValueError
        data = json.loads(base64.b64decode(metadata, validate=True).decode("utf-8"))
        if not isinstance(data, dict) or set(data) != {"title", "message", "request_id"}:
            raise ValueError
        body = AnnouncementRequest(**data, show_home=True)
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(422, "Titre ou message invalide") from None
    image = bytearray()
    async for chunk in request.stream():
        if len(image) + len(chunk) > 600000:
            raise HTTPException(413, "Affiche trop grande")
        image.extend(chunk)
    if not image:
        raise HTTPException(422, "Affiche vide")
    body.poster = base64.b64encode(image).decode("ascii")
    return await run_in_threadpool(publish_announcement, body)


@app.get("/v1/admin/announcements/receipt/{request_id}", dependencies=[Depends(require_admin)])
def announcement_receipt(request_id: uuid.UUID):
    cx = connect()
    try:
        row = cx.execute("SELECT id FROM app_announcements WHERE request_id=? AND created > strftime('%s','now') - 604800",
                         (str(request_id),)).fetchone()
        return {"id": row["id"] if row else None}
    finally:
        cx.close()


@app.post("/v1/admin/announcements", dependencies=[Depends(require_admin)])
def publish_announcement(body: AnnouncementRequest):
    title, message = body.title.strip(), body.message.strip()
    if not title or not (message or body.poster):
        raise HTTPException(422, "Titre et message ou affiche obligatoires")
    poster = _poster_bytes(body.poster) if body.poster else None
    digest = hashlib.sha256(poster).hexdigest() if poster else None
    home = body.show_home or poster is not None
    key = str(body.request_id)
    with transaction() as cx:
        now = cx.execute("SELECT CAST(strftime('%s','now') AS INTEGER)").fetchone()[0]
        old = cx.execute("SELECT id,title,message,show_home,poster_sha,created FROM app_announcements WHERE request_id=?", (key,)).fetchone()
        if old:
            if (old["title"], old["message"], bool(old["show_home"]), old["poster_sha"]) != (title, message, home, digest):
                raise HTTPException(409, "Identifiant déjà utilisé")
            if poster and old["created"] <= now - 604800:
                return {"id": old["id"], "withdrawn": True}
            return {"id": old["id"]}
        cx.execute("DELETE FROM app_announcements WHERE abs(created) <= ?", (now - 604800,))
        if poster:
            # A deliberate new send supersedes only copies of this validated PNG.
            # Keep request IDs as tombstones. If INSERT fails the change rolls back.
            cx.execute("""UPDATE app_announcements SET created=?, poster=NULL
                          WHERE poster_sha=? AND poster IS NOT NULL AND created>0""", (-now, digest))
        result = cx.execute("""INSERT INTO app_announcements
            (request_id,title,message,created,show_home,poster,poster_sha) VALUES(?,?,?,?,?,?,?)""",
            (key, title, message, now, int(home), poster, digest))
        return {"id": result.lastrowid}


@app.post("/v1/admin/announcements/{notice_id}/republish", dependencies=[Depends(require_admin)])
def republish_announcement(notice_id: int):
    if not 0 < notice_id < 2**63:
        raise HTTPException(422, "Annonce invalide")
    with transaction() as cx:
        # A new monotonically increasing id resets both client cursors. Consume
        # the previous publication atomically so concurrent clicks cannot fork it.
        now = cx.execute("SELECT CAST(strftime('%s','now') AS INTEGER)").fetchone()[0]
        result = cx.execute("""INSERT INTO app_announcements
            (request_id,title,message,created,show_home,poster,poster_sha)
            SELECT ?,title,message,?,show_home,poster,poster_sha FROM app_announcements
            WHERE id=? AND created > ?""", (str(uuid.uuid4()), now, notice_id, now-604800))
        if not result.rowcount:
            raise HTTPException(404, "Annonce retirée, expirée ou déjà republiée")
        cx.execute("""UPDATE app_announcements SET created=?, poster=NULL
                      WHERE id=? OR (id<>? AND created>0 AND poster IS NOT NULL AND
                        poster_sha=(SELECT poster_sha FROM app_announcements WHERE id=?))""",
                   (-now, notice_id, result.lastrowid, result.lastrowid))
        return {"id": result.lastrowid}


@app.get("/v1/announcements/{notice_id}/poster")
def read_poster(notice_id: int, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if not 0 < notice_id < 2**63:
        raise HTTPException(404, "Affiche indisponible")
    cx = connect()
    try:
        row = cx.execute("""SELECT poster FROM app_announcements
            WHERE id=? AND created > strftime('%s','now') - 604800 AND poster IS NOT NULL""",
            (notice_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Affiche indisponible")
        return {"poster": base64.b64encode(row[0]).decode("ascii")}
    finally:
        cx.close()


@app.get("/v1/announcements")
def read_announcements(response: Response, include_home: bool = False):
    response.headers["Cache-Control"] = "no-store"
    cx = connect()
    try:
        # Legacy APKs notify for every returned row. Only updated clients opt in.
        rows = cx.execute("""SELECT id,title,message,show_home,poster IS NOT NULL AS has_poster
            FROM app_announcements WHERE created > strftime('%s','now') - 604800
            AND (? OR show_home=0) ORDER BY id""", (int(include_home),))
        return {"messages": [{"id": row["id"], "title": row["title"], "message": row["message"],
                              **({"show_home": True} if row["show_home"] else {}),
                              **({"has_poster": True} if row["has_poster"] else {})} for row in rows]}
    finally:
        cx.close()


@app.get(
    "/v1/admin/app-update",
    response_model=AppUpdateAdminResponse,
    dependencies=[Depends(require_admin)],
)
def admin_app_update_get():
    return get_app_update_admin()


@app.get("/v1/admin/app-update/overview", dependencies=[Depends(panel_admin)])
async def admin_update_overview(response: Response):
    return await panel_read(_admin_update_overview, response)


def _admin_update_overview(response):
    # Serve metadata only. Avoid taking the writer lock to read the sharing URL.
    response.headers["Cache-Control"] = "no-store"
    cx = connect()
    try:
        row = cx.execute("SELECT value FROM admin_state WHERE key='app_share_url'").fetchone()
    finally:
        cx.close()
    return {
        "update": AppUpdateAdminResponse.model_validate(get_app_update_admin()),
        "share_url": row["value"] if row else None,
        "messages": read_announcements(response, include_home=True)["messages"],
    }


@app.post(
    "/v1/admin/app-update/orange-ip-indicator",
    response_model=OrangeIpIndicatorSettings,
    dependencies=[Depends(require_admin)],
)
def admin_orange_ip_indicator_set(body: OrangeIpIndicatorSettings):
    return set_orange_ip_indicator(body.enabled)


@app.post(
    "/v1/admin/app-update",
    response_model=AppUpdateAdminResponse,
    dependencies=[Depends(require_admin)],
)
def admin_app_update_set(body: AppUpdateAdminUpsert):
    try:
        return upsert_app_update(body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete(
    "/v1/admin/app-update",
    response_model=AppUpdateAdminResponse,
    dependencies=[Depends(require_admin)],
)
def admin_app_update_remove():
    return remove_app_update()


@app.api_route("/downloads/barka-guide-2e66858b2a9fa9c2.mp4", methods=["GET", "HEAD"], include_in_schema=False)
@app.api_route("/media/barka-guide-2e66858b2a9fa9c2.mp4", methods=["GET", "HEAD"], include_in_schema=False)
def download_guide_video():
    video = Path(__file__).parent / "media" / "barka-guide-2e66858b2a9fa9c2.mp4"
    return FileResponse(video, media_type="video/mp4", headers={"Cache-Control": "public, max-age=31536000, immutable"})


class _PublicApk(Response):
    """Stream exactly one open file, even if publication replaces its path."""
    def __init__(self, path):
        super().__init__()
        self.path = path

    async def __call__(self, scope, receive, send):
        from fastapi.responses import StreamingResponse
        import anyio
        import re
        from starlette.datastructures import Headers

        try:
            stream = await anyio.open_file(self.path, "rb")
        except FileNotFoundError:
            return await Response(status_code=404)(scope, receive, send)
        async with stream:
            info = os.fstat(stream.fileno())
            # Releases are atomically replaced. Identify the actual open inode.
            identity = f"{info.st_dev}:{info.st_ino}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"
            tag = '"' + hashlib.sha256(identity.encode("ascii")).hexdigest() + '"'
            request = Headers(scope=scope)
            headers = {
                "ETag": tag,
                "Content-Length": str(info.st_size),
                "Content-Disposition": f'attachment; filename="BarkaTunnel-{info.st_mtime_ns:x}.apk"',
                "Content-Type": "application/vnd.android.package-archive",
                "Accept-Ranges": "none",
                "Cache-Control": "no-store, no-cache, max-age=0, must-revalidate, no-transform",
                "CDN-Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Accel-Buffering": "no",
            }
            # Browsers still get one complete file. Resume only when explicitly
            # pinned to this release, never on a bare Range or a stale validator.
            match = request.get("if-match")
            if match is not None and match not in (tag, "*"):
                return await Response(status_code=412, headers={"Cache-Control": "no-store"})(scope, receive, send)
            if scope["method"] == "HEAD":
                return await Response(headers=headers)(scope, receive, send)

            status = 200
            if match == tag and "range" in request:
                segment = re.fullmatch(r"bytes=([0-9]{1,16})-", request["range"])
                if not segment or int(segment[1]) >= info.st_size:
                    return await Response(status_code=416, headers={
                        "Content-Range": f"bytes */{info.st_size}", "Cache-Control": "no-store"
                    })(scope, receive, send)
                offset = int(segment[1])
                await stream.seek(offset)
                headers.update({
                    "Accept-Ranges": "bytes",
                    "Content-Length": str(info.st_size - offset),
                    "Content-Range": f"bytes {offset}-{info.st_size - 1}/{info.st_size}",
                })
                status = 206

            async def chunks():
                while block := await stream.read(512 * 1024):
                    yield block

            await StreamingResponse(chunks(), status_code=status, headers=headers)(scope, receive, send)


@app.api_route("/downloads/BarkaTunnel.apk", methods=["GET", "HEAD"], include_in_schema=False)
def download_barka_apk():
    target = release_apk_path()
    if not target.is_file():
        raise HTTPException(status_code=404, detail="APK non publié")
    return _PublicApk(target)


def _panel_page(html, request):
    # Compress only static markup. No user data is stored here.
    encoding = request.headers.get("accept-encoding", "") if request else ""
    if any(token.strip().lower() == "gzip" for token in encoding.split(",")):
        return _panel_gzip[html], {"Vary": "Accept-Encoding", "Content-Encoding": "gzip"}
    return html, {"Vary": "Accept-Encoding"}


import gzip
_panel_gzip = {html: gzip.compress(html.encode("utf-8"), compresslevel=5, mtime=0)
               for html in (ADMIN_PANEL_HTML, RESELLER_PANEL_HTML)}


@app.get("/admin", response_class=HTMLResponse, include_in_schema=False)
async def serve_admin_panel(request: Request):
    return admin_panel(request)


def admin_panel(request: Request = None):
    content, encoding = _panel_page(ADMIN_PANEL_HTML, request)
    return HTMLResponse(
        content,
        headers={
            **encoding,
            "Cache-Control": "no-store, max-age=0",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": (
                "default-src 'self'; "
                "style-src 'unsafe-inline'; "
                "script-src 'unsafe-inline'; worker-src 'self'; manifest-src 'self'; "
                "img-src 'self' data:; "
                "connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'"
            ),
        },
    )


class CustomLookup(AnnouncementModel):
    lookup: str = AnnouncementField(min_length=64, max_length=64, pattern=r"^[a-f0-9]{64}$")


class CustomUpload(CustomLookup):
    blob: str = AnnouncementField(min_length=40, max_length=65536, pattern=r"^[a-zA-Z0-9_-]+$")
    minutes: int = AnnouncementField(strict=True, ge=1, le=525600)


@app.post("/v1/custom/share", status_code=201)
def create_custom_share(body: CustomUpload, request: Request, response: Response):
    # Only opaque encrypted packages. The capability itself never reaches the API.
    from .request_protection import consume_limits
    consume_limits([("custom-create", request.client.host if request.client else "unknown", 60, 60)])
    response.headers["Cache-Control"] = "no-store"
    with transaction() as cx:
        now = now_ts()
        cx.execute("DELETE FROM custom_shares WHERE deadline<=?", (now,))
        if cx.execute("SELECT count(*) FROM custom_shares").fetchone()[0] >= 20000:
            raise HTTPException(503, "Espace de partage temporairement indisponible")
        deadline = now + body.minutes * 60
        if not cx.execute("INSERT OR IGNORE INTO custom_shares VALUES(?,?,?)",
                          (body.lookup, body.blob, deadline)).rowcount:
            raise HTTPException(409, "Code indisponible")
    return {"deadline": deadline}


@app.post("/v1/custom/import")
def import_custom_share(body: CustomLookup, response: Response):
    response.headers["Cache-Control"] = "no-store"
    cx = connect()
    try:
        row = cx.execute("SELECT blob,deadline FROM custom_shares WHERE lookup=?", (body.lookup,)).fetchone()
        now = now_ts()
        if not row or row["deadline"] <= now:
            raise HTTPException(410, "Code incorrect ou expiré", headers={"Cache-Control":"no-store"})
        return {"blob": row["blob"], "now": now}
    finally:
        cx.close()


@app.get("/reseller", response_class=HTMLResponse, include_in_schema=False)
async def serve_reseller_panel(request: Request):
    return reseller_panel(request)


def reseller_panel(request: Request = None):
    content, encoding = _panel_page(RESELLER_PANEL_HTML, request)
    return HTMLResponse(
        content,
        headers={
            **encoding,
            "Cache-Control": "no-store, max-age=0",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": (
                "default-src 'self'; "
                "style-src 'unsafe-inline'; "
                "script-src 'unsafe-inline'; worker-src 'self'; manifest-src 'self'; "
                "img-src 'self' data:; "
                "connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'"
            ),
        },
    )



_PANEL_ICONS = {
    "admin-192": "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",
    "admin-512": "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",
    "reseller-192": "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",
    "reseller-512": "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"
}
_PANEL_SW = """self.addEventListener('fetch',event=>{
 const url=new URL(event.request.url);
 if(event.request.mode!=='navigate'||url.origin!==self.location.origin||
    url.pathname!==new URL(self.registration.scope).pathname)return;
 event.respondWith(fetch(event.request,{cache:'no-store'}).catch(()=>new Response(
  '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Barka Tunnel</title><h1>Connexion indisponible</h1><p>Reconnectez-vous pour consulter votre panel.</p><a href="">Réessayer</a></html>',
  {status:503,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}})));
});"""


@app.get("/admin/manifest.webmanifest", include_in_schema=False)
@app.get("/reseller/manifest.webmanifest", include_in_schema=False)
def panel_manifest(request: Request):
    path = request.url.path.rsplit("/", 1)[0]
    role = "Admin" if path == "/admin" else "Revendeur"
    manifest = {
        "id": path, "start_url": path, "scope": path, "lang": "fr",
        "name": "Barka Tunnel " + role, "short_name": "Barka " + role,
        "display": "standalone", "background_color": "#f4f7fb", "theme_color": "#0f172a",
        "icons": [{"src": f"{path}/icon-{n}.png", "sizes": f"{n}x{n}", "type": "image/png"}
                  for n in (192, 512)],
    }
    return Response(json.dumps(manifest), media_type="application/manifest+json",
                    headers={"Cache-Control": "no-cache"})


@app.get("/admin/icon-{size}.png", include_in_schema=False)
@app.get("/reseller/icon-{size}.png", include_in_schema=False)
def panel_icon(size: int, request: Request):
    key = request.url.path.split("/")[1] + "-" + str(size)
    if key not in _PANEL_ICONS:
        raise HTTPException(404)
    return Response(base64.b64decode(_PANEL_ICONS[key]), media_type="image/png",
                    headers={"Cache-Control": "public, max-age=86400"})


@app.get("/admin/sw.js", include_in_schema=False)
@app.get("/reseller/sw.js", include_in_schema=False)
def panel_worker(request: Request):
    path = request.url.path.rsplit("/", 1)[0]
    return Response(_PANEL_SW, media_type="application/javascript",
                    headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": path})


@app.get("/payment-return", response_class=HTMLResponse)
async def payment_return(reference: str = ""):
    from .payment_return import payment_return_response
    return await payment_return_response(reference)
