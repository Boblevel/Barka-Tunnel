from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, StrictBool, field_validator


class DeviceRequest(BaseModel):
    device_id: str = Field(min_length=12, max_length=200)

    @field_validator("device_id", mode="before")
    @classmethod
    def clean_device_id(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class VpnPresenceRequest(DeviceRequest):
    session_id: str = Field(min_length=36, max_length=36, pattern=r"^[0-9a-fA-F-]{36}$")
    connected: bool


class AccessResponse(BaseModel):
    allowed: bool
    app_blocked: bool = False
    unlimited: bool = False
    access_revision: int = 0
    trial_used: bool = False
    trial_week_start: int | None = None
    trial_week_used: bool | None = None
    server_timestamp: int | None = None
    access_type: Literal["NONE", "TRIAL", "SUBSCRIPTION"]
    server_time: str
    started_at: str | None = None
    expires_at: str | None = None
    remaining_seconds: int = 0


class TrialStartResponse(AccessResponse):
    started_now: bool
    message: str


class PaymentStartRequest(DeviceRequest):
    expected_amount: int | None = Field(default=None, strict=True, ge=1, le=10_000_000)
    plan_id: Literal["24h", "1w", "2w", "1m", "3m"]
    customer_name: str | None = Field(default=None, max_length=100)
    customer_email: str | None = Field(default=None, max_length=200)


class PaymentStartResponse(BaseModel):
    success: bool
    checkout_url: str
    payment_reference: str
    status: Literal["pending"]
    amount: int
    currency: str = "XOF"


class PaymentStatusRequest(DeviceRequest):
    payment_reference: str = Field(min_length=8, max_length=100)
    sync_provider: bool = True
    expire_pending: bool = False
    cancel_pending: bool = False


class PaymentStatusResponse(BaseModel):
    payment_reference: str
    status: Literal["creating", "pending", "paid", "failed", "error"]
    activation_code: str | None = None
    message: str


class ActivationRequest(DeviceRequest):
    code: str = Field(min_length=8, max_length=80)


class ActivationResponse(BaseModel):
    success: bool
    message: str
    access: AccessResponse


class AdminCodeRequest(BaseModel):
    plan_id: Literal["24h", "1w", "2w", "1m", "3m", "unlimited"]
    count: int = Field(default=1, ge=1, le=100)


class AdminCodeResponse(BaseModel):
    plan_id: str
    codes: list[str]


class AdminRedeemCodeRequest(BaseModel):
    duration_hours: float = Field(gt=0, le=8760)
    max_users: int = Field(ge=1, le=100000)
    count: int = Field(default=1, ge=1, le=100)


class AdminRedeemCodeResponse(BaseModel):
    duration_seconds: int
    max_users: int
    codes: list[str]


class AdminRedeemCodeListItem(BaseModel):
    code: str
    status: Literal["active", "revoked", "expired"]
    duration_seconds: int
    max_users: int
    all_users_finished: bool = False
    unfinished_usage_count: int = 0
    waiting_usage_count: int = 0
    usage_count: int
    created_at: str
    activation_dates: list[str] = Field(default_factory=list)
    last_redeemed_at: str | None = None
    last_expires_at: str | None = None


class PlanResponse(BaseModel):
    id: str
    label: str
    amount: int
    currency: str
    duration_seconds: int


VpnNetworkId = Literal["moov_bf", "moov_bf_v2", "moov_bf_v3", "moov_tiktok", "orange_bf", "orange_bf_v2", "orange_bf_v3", "telecel_bf", "global_world"]
VpnProtocol = Literal["SLOWDNS", "VLESS", "UDP", "SSH_TLS"]


class VpnProfileRequest(DeviceRequest):
    network_id: VpnNetworkId


class VpnProfileCatalogItem(BaseModel):
    network_id: VpnNetworkId
    display_name: str
    protocol: VpnProtocol
    enabled: bool
    maintenance: bool = False
    priority: int
    version: int
    updated_at: str


class VpnProfileResponse(VpnProfileCatalogItem):
    config: dict[str, Any]


class AdminVpnProfileUpsert(BaseModel):
    network_id: VpnNetworkId
    display_name: str = Field(min_length=2, max_length=80)
    protocol: VpnProtocol
    enabled: bool = False
    maintenance: bool = False
    priority: int = Field(default=1, ge=1, le=1000)
    config: dict[str, Any] = Field(default_factory=dict)


class AdminVpnProfileResponse(VpnProfileResponse):
    pass


class AdminCodeListItem(BaseModel):
    code: str
    plan_id: str
    status: Literal["issued", "redeemed", "revoked", "expired", "frozen"]
    created_at: str
    redeemed_at: str | None = None
    expires_at: str | None = None
    redeemed_device_id: str | None = None
    source_type: str
    reseller_username: str | None = None
    code_type: Literal["subscription", "test"] = "subscription"
    remaining_seconds: int = 0


class AdminResellerCreateRequest(BaseModel):
    quota_limit: Literal[30, 70] = 30
    username: str = Field(min_length=1, max_length=200)
    expires_at: datetime

    @field_validator("username", mode="before")
    @classmethod
    def clean_reseller_username(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Le nom doit être du texte.")
        value = value.strip()
        if not value or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Indiquez un nom non vide, sur une seule ligne.")
        return value


class AdminResellerQuotaRequest(BaseModel):
    limit: int = Field(strict=True, ge=0, le=100000)


class AdminResellerExpiryRequest(BaseModel):
    expires_at: datetime


class AdminResellerRenewRequest(BaseModel):
    confirmation: Literal["oui"]
    months: int = Field(default=1, strict=True, ge=1, le=120)
    expected_expires_at: datetime | None = None


class ResellerLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=200)

    @field_validator("username", mode="before")
    @classmethod
    def clean_login_username(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Le nom doit être du texte.")
        value = value.strip().lower()
        if not value or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Indiquez un nom non vide, sur une seule ligne.")
        return value


class ResellerGenerateSubscriptionRequest(BaseModel):
    request_id: str | None = Field(default=None, min_length=16, max_length=64, pattern=r"^[a-zA-Z0-9-]+$")
    plan_id: Literal["1w", "2w", "1m"]


class ResellerGenerateTestRequest(BaseModel):
    request_id: str | None = Field(default=None, min_length=16, max_length=64, pattern=r"^[a-zA-Z0-9-]+$")
    model_config = {"extra": "forbid"}
    duration_hours: int = Field(default=2, strict=True)

    @field_validator("duration_hours")
    @classmethod
    def allowed_test_duration(cls, value: int) -> int:
        if value not in (2, 3, 6):
            raise ValueError("Durée de test autorisée : 2, 3 ou 6 heures.")
        return value


class AdminCodeRevokeRequest(BaseModel):
    code: str = Field(min_length=8, max_length=80)


class AdminCodeRevokeResponse(BaseModel):
    success: bool
    message: str


class AdminStatsResetRequest(BaseModel):
    confirmation: Literal["oui"]


class AppUpdateAdminUpsert(BaseModel):
    download_in_app: bool = False
    enabled: bool = False
    latest_version_code: int = Field(default=1, ge=1, le=2_000_000_000)
    latest_version_name: str = Field(default="1.0.0", min_length=1, max_length=50)
    apk_url: str = Field(default="", max_length=1000)
    message: str = Field(default="Une nouvelle version de Barka Tunnel est disponible.", max_length=500)
    mandatory: bool = False


class AppUpdateAdminResponse(AppUpdateAdminUpsert):
    updated_at: str
    orange_ip_indicator_enabled: bool = True


class OrangeIpIndicatorSettings(BaseModel):
    enabled: StrictBool


class AppUpdateResponse(BaseModel):
    orange_ip_indicator_enabled: bool = True
    download_in_app: bool = False
    enabled: bool
    update_available: bool
    force_update: bool
    latest_version_code: int
    latest_version_name: str
    apk_url: str
    message: str
    updated_at: str
