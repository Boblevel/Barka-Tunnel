from __future__ import annotations

import json

from .db import connect, transaction
from .services import access_state, iso, now_ts

EXPECTED_PROTOCOL = {
    "moov_bf": "SLOWDNS",
        "moov_bf_v2": "SLOWDNS",
    "moov_bf_v3": "SLOWDNS",
    "moov_tiktok": "SSH_TLS",
    "orange_bf": "VLESS",
        "orange_bf_v2": "VLESS",
    "orange_bf_v3": "VLESS",
    "telecel_bf": "UDP",
    "global_world": "VLESS",
}


def _row_to_public(row) -> dict:
    return {
        "network_id": row["network_id"],
        "display_name": ("MOOV PASS TIKTOK" if row["network_id"] == "moov_tiktok"
                         and row["display_name"] == "MOOV FORFAIT TIKTOK" else row["display_name"]),
        "protocol": row["protocol"],
        "enabled": bool(row["enabled"]),
        "maintenance": bool(row["maintenance"]),
        "priority": int(row["priority"]),
        "version": int(row["version"]),
        "updated_at": iso(int(row["updated_at"])),
    }


def _decode_config(raw: str) -> dict:
    try:
        value = json.loads(raw or "{}")
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}


def list_catalog() -> list[dict]:
    cx = connect()
    try:
        rows = cx.execute(
            "SELECT * FROM vpn_profiles ORDER BY priority, network_id"
        ).fetchall()
    finally:
        cx.close()
    return [_row_to_public(row) for row in rows]


def get_profile_for_device(device_id: str, network_id: str) -> dict:
    access = access_state(device_id)
    if not access["allowed"]:
        raise PermissionError("Aucun accès actif.")

    cx = connect()
    try:
        row = cx.execute(
            "SELECT * FROM vpn_profiles WHERE network_id=?",
            (network_id,),
        ).fetchone()
    finally:
        cx.close()

    if not row or not bool(row["enabled"]):
        raise LookupError("Service VPN temporairement indisponible pour ce réseau.")
    if bool(row["maintenance"]):
        raise LookupError("Réseau en maintenance. Réessaie plus tard.")

    config = _decode_config(row["config_json"] or "{}")
    if not config:
        raise LookupError("Configuration VPN non publiée pour ce réseau.")

    result = _row_to_public(row)
    result["config"] = {k:v for k,v in config.items() if k not in ("global_profiles","active_global_profile")}
    return result


def list_admin_profiles() -> list[dict]:
    cx = connect()
    try:
        rows = cx.execute(
            "SELECT * FROM vpn_profiles ORDER BY priority, network_id"
        ).fetchall()
    finally:
        cx.close()

    result: list[dict] = []
    for row in rows:
        item = _row_to_public(row)
        item["config"] = _decode_config(row["config_json"] or "{}")
        result.append(item)
    return result


def validate_v3(network_id, protocol, config, *, switched=False):
    """Persist form defaults and reject missing Android connection fields."""
    if not switched and network_id not in ("moov_bf_v3", "orange_bf_v3"):
        return
    def field(*keys):
        for key in keys:
            value = config.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        raise ValueError("Champ obligatoire manquant • " + keys[0])
    if protocol == "SLOWDNS":
        field("host", "server_ip")
        field("ssh_domain", "ssh_host")
        field("username")
        field("password")
        field("nameserver", "name_server", "ns", "tunnel_domain")
        field("dns_public_key", "dnstt_public_key", "public_key", "publicKey")
        if not any(k in config for k in ("dns", "dns_server", "dns_resolver")):
            config["dns"] = "1.1.1.1"
        field("dns", "dns_server", "dns_resolver")
        port = config.setdefault("ssh_port", config.get("port", 22))
    elif protocol == "UDP" and switched:
        field("host", "server_ip")
        field("username")
        field("password")
        port = config.setdefault("port", config.get("ssh_port", 22))
        gateway = str(config.get("udpgw_port", 7300))
        if not gateway.isascii() or not gateway.isdigit() or not 1 <= int(gateway) <= 65535:
            raise ValueError("Port UDPGW invalide.")
    elif protocol == "VLESS" and config.get("uri") and (switched or network_id == "orange_bf_v3"):
        import re
        from urllib.parse import urlsplit, parse_qsl
        uri = urlsplit(field("uri"))
        params = parse_qsl(uri.query, keep_blank_values=True)
        query = dict(params)
        if (uri.scheme != "vless" or not uri.hostname or not uri.port or uri.password or
                not re.fullmatch(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", uri.username or "") or
                len(query) != len(params) or query.get("type", query.get("network", "")).lower() != "ws" or
                query.get("security", "none").lower() not in ("tls", "none")):
            raise ValueError("Lien VLESS WebSocket invalide.")
        for k, v in (("address", uri.hostname), ("uuid", uri.username), ("port", uri.port)):
            if config.get(k) and str(config[k]).lower() != str(v).lower():
                raise ValueError("Conflit entre le lien VLESS et le champ " + k + ". Vérifiez votre configuration.")
        return
    elif protocol == "VLESS" and not config.get("uri"):
        import re
        for key in ("address", "host", "sni"):
            field(key)
        if not re.fullmatch(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", field("uuid")):
            raise ValueError("UUID VLESS invalide.")
        config.setdefault("network", "ws")
        config.setdefault("security", "tls")
        config.setdefault("path", "/")
        field("path")
        if field("network").lower() != "ws" or field("security").lower() not in ("tls", "none"):
            raise ValueError("Transport ou sécurité VLESS invalide.")
        port = config.setdefault("port", 443)
    else:
        return
    if not str(port).isascii() or not str(port).isdigit() or not 1 <= int(port) <= 65535:
        raise ValueError("Port du serveur invalide.")


def upsert_admin_profile(payload: dict) -> dict:
    network_id = str(payload["network_id"])
    protocol = str(payload["protocol"]).upper()
    expected = EXPECTED_PROTOCOL.get(network_id)
    if expected is None:
        raise ValueError("Réseau inconnu.")
    if protocol not in set(EXPECTED_PROTOCOL.values()):
        raise ValueError("Protocole inconnu.")

    config = payload.get("config") or {}
    if network_id == "global_world" and isinstance(config, dict):
        from .global_profiles import normalize
        config = normalize(config)
    if not isinstance(config, dict):
        raise ValueError("Configuration VPN invalide.")
    if payload.get("enabled") and not config:
        raise ValueError("Impossible d'activer un service sans configuration.")

    if payload.get("enabled"):
        validate_v3(network_id, protocol, config)
    if protocol == "SSH_TLS" and config:
        validate_tls_config(config)
        if payload.get("enabled"):
            from .vpn_drafts import verify_approved_target
            verify_approved_target(config)
    if protocol == "VLESS" and config:
        validate_vless_proxy(config)
    now = now_ts()
    encoded = json.dumps(config, ensure_ascii=False, separators=(",", ":"))

    with transaction() as cx:
        current = cx.execute(
            "SELECT version FROM vpn_profiles WHERE network_id=?",
            (network_id,),
        ).fetchone()
        version = int(current["version"] if current else 0) + 1
        cx.execute(
            """
            INSERT INTO vpn_profiles(
                network_id, display_name, protocol, enabled, maintenance, priority,
                version, config_json, updated_at
            ) VALUES(?,?,?,?,?,?,?,?,?)
            ON CONFLICT(network_id) DO UPDATE SET
                display_name=excluded.display_name,
                protocol=excluded.protocol,
                enabled=excluded.enabled,
                maintenance=excluded.maintenance,
                priority=excluded.priority,
                version=excluded.version,
                config_json=excluded.config_json,
                updated_at=excluded.updated_at
            """,
            (
                network_id,
                str(payload["display_name"]).strip(),
                protocol,
                1 if payload.get("enabled") else 0,
                1 if payload.get("maintenance") else 0,
                int(payload.get("priority", 1)),
                version,
                encoded,
                now,
            ),
        )

    return next(item for item in list_admin_profiles() if item["network_id"] == network_id)


def normalize_tls_pin(config):
    import re
    values = []
    for key in ("tls_cert_sha256", "ssl_cert_sha256"):
        if key not in config:
            continue
        pin = config[key]
        if not isinstance(pin, str):
            raise ValueError("Empreinte SHA-256 TLS invalide.")
        pin = re.sub(r"^sha-?256\s+fingerprint\s*=\s*", "", pin.strip(), flags=re.I)
        if not re.fullmatch(r"(?:[a-fA-F0-9]{64}|(?:[a-fA-F0-9]{2}:){31}[a-fA-F0-9]{2})", pin.strip()):
            raise ValueError("Empreinte SHA-256 TLS invalide.")
        values.append(pin.strip().replace(":", "").lower())
    if not values:
        raise ValueError("Empreinte SHA-256 obligatoire. Testez et approuvez le certificat.")
    if len(set(values)) != 1:
        raise ValueError("Empreintes TLS contradictoires.")
    return values[0]


def validate_tls_config(config):
    import re
    # Convert exports at save time so older Android clients receive Barka keys.
    for key, alias in (("host", "ssl_host"), ("port", "ssl_port"), ("sni", "ssl_sni")):
        if alias in config:
            if key in config and config[key] != config[alias]:
                raise ValueError("Valeurs TLS contradictoires pour " + key)
            config[key] = config.pop(alias)
    if "ssl_ssh_host" in config and config["ssl_ssh_host"] != config.get("host"):
        raise ValueError("Le SSH doit passer directement par le serveur TLS.")
    config.pop("ssl_ssh_host", None)
    for key in ("tls_test_at", "tls_test_status", "tls_test_message"):
        config.pop(key, None)
    if config.get("ssl_verify", True) is not True:
        raise ValueError("Le certificat TLS doit être vérifié.")
    config["tls_cert_sha256"] = normalize_tls_pin(config)
    config.pop("ssl_cert_sha256", None)
    if "tls_self_signed_pem" in config:
        import hashlib
        import ssl
        pem = config["tls_self_signed_pem"]
        if (not isinstance(pem, str) or len(pem) > 16384 or
                not re.fullmatch(r"-----BEGIN CERTIFICATE-----[a-zA-Z0-9+/=\r\n]+-----END CERTIFICATE-----", pem.strip())):
            raise ValueError("Un seul certificat public PEM est requis.")
        der = ssl.PEM_cert_to_DER_cert(pem.strip())
        if hashlib.sha256(der).hexdigest() != config["tls_cert_sha256"]:
            raise ValueError("Le certificat fourni ne correspond pas à l’empreinte approuvée.")
    for key in ('host','sni','username','password'):
        if not isinstance(config.get(key),str) or not config[key].strip():
            raise ValueError('Champ TLS manquant : '+key)
    for key,default in (('port',443),('udpgw_port',7300)):
        value=config.get(key,default)
        if isinstance(value,bool) or not isinstance(value,int) or not 1<=value<=65535:
            raise ValueError('Port TLS/UDPGW invalide : '+key)
    if config.get('allow_insecure'):
        raise ValueError('Le certificat TLS doit être vérifié.')


def validate_vless_proxy(config):
    from .global_profiles import payload_headers
    if config.get('proxy_payload'): payload_headers(config['proxy_payload'])
    if 'mux' in config and type(config['mux']) is not bool: raise ValueError('Mux invalide.')
    import re
    pin = config.get('pinned_cert_sha256', '')
    if not isinstance(pin, str) or (pin and not re.fullmatch(r'(?:[A-Fa-f0-9]{64}|(?:[A-Fa-f0-9]{2}:){31}[A-Fa-f0-9]{2})', pin)):
        raise ValueError('Empreinte SHA-256 du certificat invalide.')
    name=config.get('verify_cert_name','')
    if not isinstance(name,str) or (name and not re.fullmatch(r'[A-Za-z0-9.-]{1,253}',name)): raise ValueError('Nom du certificat invalide.')
    proxy_host = config.get('proxy_host')
    if proxy_host is None:
        return
    if not isinstance(proxy_host, str) or not proxy_host.strip() or len(proxy_host) > 253:
        raise ValueError('Adresse du proxy invalide.')
    if config.get('security') != 'tls' or config.get('network') != 'ws':
        raise ValueError('Le proxy VLESS exige WebSocket et TLS.')
    port = config.get('proxy_port')
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError('Port du proxy invalide.')
    headers = config.get('proxy_headers', {})
    if not isinstance(headers, dict) or len(headers) > 12:
        raise ValueError('En-têtes du proxy invalides.')
    import re
    for key, value in headers.items():
        if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9-]{1,40}', key) or \
           not isinstance(value, str) or len(value) > 200 or '\r' in value or '\n' in value:
            raise ValueError('En-tête du proxy invalide.')
    if config.get('allow_insecure'):
        raise ValueError('Le certificat TLS doit être vérifié.')
