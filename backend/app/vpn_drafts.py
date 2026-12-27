"""Admin-only persistent VPN drafts; publishing is one SQLite transaction."""
from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import re
import socket
import ssl

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from contextlib import closing
from .db import connect, transaction
from .models import AdminVpnProfileUpsert
from .request_protection import panel_admin as require_admin, panel_read
from .services import iso, now_ts
from .vpn_profiles import EXPECTED_PROTOCOL, _decode_config, _row_to_public, validate_tls_config, validate_vless_proxy

router = APIRouter(prefix="/v1/admin/vpn", dependencies=[Depends(require_admin)])
KEY = "vpn_profile_drafts"


class SshTlsTarget(BaseModel):
    model_config = {"extra": "forbid"}
    host: str = Field(min_length=1, max_length=253)
    sni: str = Field(min_length=1, max_length=253)
    port: int = Field(strict=True, ge=1, le=65535)
    tls_self_signed_pem: str | None = Field(default=None, max_length=16384)
    tls_cert_sha256: str | None = Field(default=None, max_length=128)


def _public_target(value):
    addr = ipaddress.ip_address(value)
    if (not addr.is_global or addr.is_multicast or addr.is_reserved or addr.is_loopback
            or addr.is_link_local or addr.is_unspecified or str(addr) == "168.63.129.16"
            or (addr.version == 6 and (addr.ipv4_mapped or addr.sixtofour or addr.teredo
                or addr.is_site_local or addr not in ipaddress.ip_network("2000::/3")))):
        raise HTTPException(400, "Adresse publique requise pour ce test.")
    return addr


async def _resolve_target(target):
    host, sni = target.host.strip().lower(), target.sni.strip().lower()
    def domain(name):
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,62}", name):
            raise HTTPException(400, "Indiquez le domaine complet du certificat TLS.")
        return name

    async def resolve(name, label):
        try:
            records = await asyncio.get_running_loop().getaddrinfo(
                domain(name) + ".", target.port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
        except socket.gaierror:
            records = []
        if not records:
            raise HTTPException(502, f"DNS • résolution impossible pour {label}. Vérifiez le domaine et ses enregistrements.")
        return [_public_target(row[4][0]) for row in records]

    domain(sni)
    if "%" in host:
        raise HTTPException(400, "Adresse de serveur invalide.")
    try:
        addresses = [_public_target(host)]
    except ValueError:
        addresses = await resolve(host, "le serveur TLS")
    # Only the configured host is dialled. TLS validates the SNI against the certificate.
    return str(min(addresses, key=lambda ip: ip.version)), sni


async def _probe_ssh_tls(target):
    # Resolve once, then dial a vetted numeric address. Never send SSH credentials.
    address, sni = await _resolve_target(target)
    if target.tls_self_signed_pem is not None:
        # Trust only the public certificate supplied separately by the operator.
        try:
            from .vpn_profiles import normalize_tls_pin
            pem = target.tls_self_signed_pem.strip()
            expected = normalize_tls_pin({"tls_cert_sha256": target.tls_cert_sha256})
            if not re.fullmatch(r"-----BEGIN CERTIFICATE-----[a-zA-Z0-9+/=\r\n]+-----END CERTIFICATE-----", pem):
                raise ValueError()
            if hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest() != expected:
                raise ValueError()
            ctx = ssl.create_default_context(cadata=pem)
            ctx.verify_flags |= ssl.VERIFY_X509_TRUSTED_FIRST
        except (ValueError, ssl.SSLError):
            raise HTTPException(400, "Vérifiez le certificat public et son empreinte sur le VPS.") from None
    else:
        ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.hostname_checks_common_name = False
    reader, writer = await asyncio.open_connection(
        address, target.port, ssl=ctx, server_hostname=sni, limit=1024,
        flags=socket.AI_NUMERICHOST, ssl_handshake_timeout=4)
    try:
        tls = writer.get_extra_info("ssl_object")
        cert = tls.getpeercert(binary_form=True)
        digest = hashlib.sha256(cert).hexdigest()
        if target.tls_self_signed_pem is not None and (
                digest != expected or tls.getpeercert()["issuer"] != tls.getpeercert()["subject"]):
            raise HTTPException(400, "Certificat autosigné différent de celui approuvé.")
        result = {"tls_cert_sha256": digest,
                  "expires": tls.getpeercert()["notAfter"], "ssh": False}
        try:
            async with asyncio.timeout(3):
                for _ in range(5):
                    line = await reader.readline()
                    if not line:
                        break
                    if line.startswith(b"SSH-"):
                        result["ssh"] = bool(re.fullmatch(rb"SSH-(?:2\.0|1\.99)-[!-~]+(?: [ -~]*)?\r?\n", line)) and len(line) <= 255
                        break
        except (TimeoutError, ValueError, OSError):
            pass
        return result
    finally:
        writer.close()


async def fetch_tls_cert_sha256(host, port=443, sni=None, timeout=8):
    target = SshTlsTarget(host=host, port=port, sni=sni or host)
    result = await asyncio.wait_for(_probe_ssh_tls(target), timeout=timeout)
    return result["tls_cert_sha256"]


class SniNotCovered(ValueError):
    """The server certificate did not match the requested DNS name."""


async def refresh_tls_pin(cfg):
    # The input is an explicit admin approval. Discovery alone never writes a pin.
    approved = dict(cfg)
    validate_tls_config(approved)
    target = SshTlsTarget(host=approved["host"], port=approved.get("port", 443),
                          sni=approved["sni"], tls_cert_sha256=approved["tls_cert_sha256"],
                          tls_self_signed_pem=approved.get("tls_self_signed_pem"))
    try:
        result = await asyncio.wait_for(_probe_ssh_tls(target), timeout=8)
    except ssl.SSLCertVerificationError as exc:
        if exc.verify_code == 62:
            raise SniNotCovered("Le certificat ne couvre pas le nom SNI.") from None
        raise ValueError("Certificat TLS non validé. Configuration précédente conservée.") from None
    except (TimeoutError, OSError):
        raise ValueError("Test TLS impossible. Configuration précédente conservée.") from None
    if not result["ssh"]:
        raise ValueError("Service SSH non confirmé. Ancienne configuration conservée.")
    if result["tls_cert_sha256"] != approved["tls_cert_sha256"]:
        raise ValueError("Certificat différent. Vérifiez la nouvelle empreinte avant approbation.")
    approved["tls_cert_sha256"] = result["tls_cert_sha256"]
    cfg.clear()
    cfg.update(approved)
    return cfg


def verify_approved_target(config, *, draft_only_on_mismatch=False):
    # Sync FastAPI handlers run in worker threads, outside the DB transaction.
    from pydantic import ValidationError
    from .request_protection import consume_limits
    consume_limits([("admin-ssh-tls", "global", 10, 60)])
    try:
        asyncio.run(refresh_tls_pin(config))
    except SniNotCovered as exc:
        if draft_only_on_mismatch:
            return False
        raise HTTPException(400, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(400, "Vérifiez les coordonnées TLS et l’empreinte approuvée."
                            if isinstance(exc, ValidationError) else str(exc)) from None
    return True


@router.post("/test-ssh-tls")
async def test_ssh_tls(body: SshTlsTarget, response: Response):
    from .request_protection import consume_limits
    consume_limits([("admin-ssh-tls", "global", 10, 60)])
    response.headers["Cache-Control"] = "no-store"
    try:
        return await asyncio.wait_for(_probe_ssh_tls(body), timeout=10)
    except socket.gaierror:
        detail = "Résolution DNS impossible."
    except ssl.SSLCertVerificationError as exc:
        detail = {62: "SNI non couvert • Le certificat ne couvre pas le nom SNI. Choisissez un nom certifié ou installez le certificat adapté sur Stunnel.",
                  10: "Certificat expiré.", 9: "Certificat pas encore valide."}.get(
                      exc.verify_code, "Certificat non reconnu ou chaîne incomplète.")
    except ssl.SSLError:
        detail = "Négociation TLS impossible. Vérifiez le port TLS."
    except TimeoutError:
        detail = "Délai de connexion dépassé."
    except ConnectionRefusedError:
        detail = "Connexion refusée. Vérifiez que le service TLS écoute sur ce port."
    except OSError:
        detail = "Connexion impossible. Vérifiez le serveur et le port."
    raise HTTPException(502, detail)


class DraftSave(BaseModel):
    revision: str = Field(min_length=64, max_length=64)
    profile: AdminVpnProfileUpsert


class DraftApply(BaseModel):
    revision: str = Field(min_length=64, max_length=64)
    confirm_uncovered_sni: str | None = Field(default=None, min_length=1, max_length=253)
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
        if item["network_id"] == "moov_tiktok" and item["display_name"] == "MOOV FORFAIT TIKTOK":
            item["display_name"] = "MOOV PASS TIKTOK"
        if draft and draft.get("sni_uncovered"):
            item["sni_uncovered"] = True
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
async def get_drafts(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return await panel_read(_read_drafts)


def _read_drafts():
    with closing(connect()) as cx:
        cx.execute("PRAGMA query_only=ON")
        cx.execute("BEGIN")
        return _snapshot(cx)[2]


@router.put("/drafts")
def save_draft(body: DraftSave, response: Response):
    response.headers["Cache-Control"] = "no-store"
    payload = _validate(body.profile.model_dump())
    uncovered = False
    if payload["enabled"] and payload["protocol"] == "SSH_TLS":
        uncovered = verify_approved_target(
            payload["config"], draft_only_on_mismatch=payload["network_id"] == "moov_tiktok"
        ) is False
    with transaction() as cx:
        rows, drafts, state = _snapshot(cx)
        _check_revision(state["revision"], body.revision)
        row = next((r for r in rows if r["network_id"] == payload["network_id"]), None)
        if row is None:
            raise HTTPException(404, "Profil introuvable.")
        if row["protocol"] != payload["protocol"]:
            payload = _validate(payload, switched=True)
        entry = {"base_version": row["version"], "profile": payload}
        if uncovered:
            entry["sni_uncovered"] = True
        drafts[payload["network_id"]] = entry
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
            if draft.get("sni_uncovered"):
                profile = draft["profile"]
                if draft.get("base_version") is None:
                    raise HTTPException(409, "Ancien brouillon MOOV PASS TIKTOK. Cliquez sur Enregistrer une fois avant de publier.")
                # Acknowledge this exact saved hostname. The Android TLS checks are unchanged.
                if (network_id != "moov_tiktok" or profile["protocol"] != "SSH_TLS"
                        or not body.confirm_uncovered_sni
                        or body.confirm_uncovered_sni != profile["config"].get("sni")):
                    raise HTTPException(409, "MOOV PASS TIKTOK • Confirmez le SNI non couvert avant publication.")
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
