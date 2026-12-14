"""Admin-only persistent VPN drafts; publishing is one SQLite transaction."""
from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from .db import transaction
from .models import AdminVpnProfileUpsert
from .security import require_admin
from .services import iso, now_ts
from .vpn_profiles import EXPECTED_PROTOCOL, _decode_config, _row_to_public, validate_tls_config, validate_vless_proxy

router = APIRouter(prefix="/v1/admin/vpn", dependencies=[Depends(require_admin)])
KEY = "vpn_profile_drafts"


class DraftSave(BaseModel):
    revision: str = Field(min_length=64, max_length=64)
    profile: AdminVpnProfileUpsert


class DraftApply(BaseModel):
    revision: str = Field(min_length=64, max_length=64)
    network_ids: list[str] | None = Field(default=None, min_length=1, max_length=len(EXPECTED_PROTOCOL))


def _snapshot(cx):
    rows = cx.execute("SELECT * FROM vpn_profiles ORDER BY priority, network_id").fetchall()
    stored = cx.execute("SELECT value FROM admin_state WHERE key=?", (KEY,)).fetchone()
    drafts = json.loads(stored["value"]) if stored else {}
    raw = json.dumps([list(map(dict, rows)), drafts], sort_keys=True, ensure_ascii=False)
    revision = hashlib.sha256(raw.encode()).hexdigest()
    profiles = []
    for row in rows:
        item = _row_to_public(row)
        item["config"] = _decode_config(row["config_json"])
        draft = drafts.get(row["network_id"])
        if draft:
            published_config = item["config"]
            item.update(draft["profile"])
            if row["network_id"] == "global_world" and published_config.get("global_profiles") and not item["config"].get("global_profiles"):
                # Keep pre-upgrade pending edits while exposing the new selector.
                bank = json.loads(json.dumps(published_config["global_profiles"]))
                pending = dict(item["config"])
                if pending.get("host") and pending.get("security") == "tls":
                    pending.setdefault("verify_cert_name", pending["host"])
                bank["draft"] = pending
                item["config"] = dict(pending, global_profiles=bank, active_global_profile="draft")
        elif item["priority"] == 100:
            # Old default becomes the editor's new default, without publishing it.
            item["priority"] = 1
        item["pending"] = draft is not None
        profiles.append(item)
    return rows, drafts, {"revision": revision, "profiles": profiles, "pending_count": len(drafts)}


def _check_revision(actual, expected):
    if actual != expected:
        raise HTTPException(409, "Les profils ont changé dans une autre session. Actualisez avant de continuer.")


def _validate(profile, *, switched=False):
    payload = AdminVpnProfileUpsert.model_validate(profile).model_dump()
    if payload["network_id"] not in EXPECTED_PROTOCOL:
        raise HTTPException(400, "Réseau inconnu.")
    if payload["network_id"] == "global_world" and payload["display_name"] == "GLOBAL MONDIAL 🌍":
        payload["display_name"] = "GLOBAL MONDIAL"
    config = payload["config"]
    if payload["network_id"] == "global_world":
        from .global_profiles import normalize
        try: config = payload["config"] = normalize(config)
        except ValueError as error: raise HTTPException(400, str(error)) from error
    if payload["enabled"] and not config:
        raise HTTPException(400, "Impossible d'activer un service sans configuration.")
    if payload["enabled"] and (switched or payload["network_id"] in ("moov_bf_v3", "orange_bf_v3")):
        from .vpn_profiles import validate_v3
        try:
            validate_v3(payload["network_id"], payload["protocol"], config, switched=switched)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
    if payload["enabled"] and payload["protocol"] == "SLOWDNS":
        pub = config.get("dns_public_key") or config.get("dnstt_public_key") or config.get("public_key") or config.get("publicKey")
        ns = config.get("nameserver") or config.get("name_server") or config.get("ns")
        if not pub or not ns:
            raise HTTPException(400, "SlowDNS incomplet : renseignez le Name Server et la DNS Public Key.")
    if payload["protocol"] == "SSH_TLS" and config and payload["enabled"]:
        try: validate_tls_config(config)
        except ValueError as error: raise HTTPException(400, str(error)) from error
    if payload["protocol"] == "VLESS" and config:
        try: validate_vless_proxy(config)
        except ValueError as error: raise HTTPException(400, str(error)) from error
    return payload


@router.get("/drafts")
def get_drafts(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with transaction() as cx:
        return _snapshot(cx)[2]


@router.put("/drafts")
def save_draft(body: DraftSave, response: Response):
    response.headers["Cache-Control"] = "no-store"
    payload = _validate(body.profile.model_dump())
    with transaction() as cx:
        rows, drafts, state = _snapshot(cx)
        _check_revision(state["revision"], body.revision)
        row = next((r for r in rows if r["network_id"] == payload["network_id"]), None)
        if row is None:
            raise HTTPException(404, "Profil introuvable.")
        if row["protocol"] != payload["protocol"]:
            payload = _validate(payload, switched=True)
        drafts[payload["network_id"]] = {"base_version": row["version"], "profile": payload}
        cx.execute("""INSERT INTO admin_state(key,value,updated_at) VALUES(?,?,?)
                      ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
                   (KEY, json.dumps(drafts, ensure_ascii=False), now_ts()))
        return _snapshot(cx)[2]


@router.post("/apply")
def apply_drafts(body: DraftApply, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with transaction() as cx:
        rows, drafts, state = _snapshot(cx)
        _check_revision(state["revision"], body.revision)
        versions = {r["network_id"]: r["version"] for r in rows}
        selected = set(body.network_ids) if body.network_ids is not None else set(drafts)
        if selected - set(drafts):
            raise HTTPException(409, "Enregistrez les profils sélectionnés avant de les publier.")
        validated = []
        for network_id, draft in drafts.items():
            if network_id not in selected:
                continue
            if versions.get(network_id) != draft["base_version"]:
                raise HTTPException(409, "Un profil publié a changé. Enregistrez à nouveau son brouillon avant de valider.")
            current = next(row for row in rows if row["network_id"] == network_id)
            validated.append(_validate(draft["profile"], switched=current["protocol"] != draft["profile"]["protocol"]))
        now = now_ts()
        for p in validated:
            cx.execute("""UPDATE vpn_profiles SET display_name=?, protocol=?, enabled=?,
                       maintenance=?, priority=?, version=version+1, config_json=?, updated_at=?
                       WHERE network_id=?""",
                       (p["display_name"].strip(), p["protocol"], int(p["enabled"]),
                        int(p["maintenance"]), p["priority"],
                        json.dumps(p["config"], ensure_ascii=False, separators=(",", ":")), now, p["network_id"]))
        remaining = {key: value for key, value in drafts.items() if key not in selected}
        if remaining:
            cx.execute("UPDATE admin_state SET value=?,updated_at=? WHERE key=?",
                       (json.dumps(remaining, ensure_ascii=False), now, KEY))
        else:
            cx.execute("DELETE FROM admin_state WHERE key=?", (KEY,))
        result = _snapshot(cx)[2]
        result.update(applied_count=len(validated), applied_at=iso(now))
        return result
