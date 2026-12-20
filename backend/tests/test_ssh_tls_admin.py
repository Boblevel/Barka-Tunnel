"""No external servers, real credentials or production database in these tests."""
import asyncio
import hashlib
import socket
import ssl
import subprocess
from unittest.mock import AsyncMock
import pytest
from fastapi import HTTPException
from test_saspay_resellers_updates import env, client_for


def test_only_admin_checks_without_credentials_or_profile_writes(env, monkeypatch):
    from app import vpn_drafts as api
    target = dict(host="ssh.example.org", port=8443, sni="ssh.example.org")
    route = "/v1/admin/vpn/test-ssh-tls"
    probe = AsyncMock(return_value={"ssh": True, "expires": "test", "tls_cert_sha256": "a"*64})
    monkeypatch.setattr(api, "_probe_ssh_tls", probe)
    with client_for(env[5]) as client:
        before = client.get("/v1/admin/vpn/drafts").json()
        assert client.post(route, json=target, headers={"X-Admin-Token":"bad"}).status_code == 401
        for extra in ({"password":"invalid"}, {"port":True}, {"port":65536}, {"port":0}):
            assert client.post(route, json={**target, **extra}).status_code == 422
        probe.assert_not_awaited()
        reply = client.post(route, json=target)
        assert reply.headers["cache-control"] == "no-store" and reply.json() == probe.return_value
        assert probe.await_args.args[0].model_dump(exclude_none=True) == target
        for error in (TimeoutError("secret"), socket.gaierror("secret"), ssl.SSLError("secret")):
            probe.side_effect = error
            reply = client.post(route, json=target)
            assert reply.status_code == 502 and "secret" not in reply.text
        assert client.get("/v1/admin/vpn/drafts").json() == before


def test_vps_export_normalized_and_published_only_on_request(env,monkeypatch):
    from app import vpn_drafts as api
    monkeypatch.setattr(api, "_probe_ssh_tls", AsyncMock(return_value={"ssh":True,"tls_cert_sha256":"ab"*32}))
    device = "test-new-ssh-tls"
    env[1].start_trial(device)
    config = dict(ssl_host="ssh.example.org",ssl_sni="edge.example.net",ssl_port=8443,
                  ssl_ssh_host="ssh.example.org", username="fixture", password=" test ",
                  ssl_verify=True,tls_cert_sha256="AB:"*31+"AB",tls_test_status="ok")
    with client_for(env[5]) as c:
        route = "/v1/admin/vpn/drafts"
        state = c.get(route).json()
        profile = next(p for p in state["profiles"] if p["network_id"]=="moov_tiktok")
        profile.update(protocol="SSH_TLS",enabled=True,maintenance=False)
        def save(**updates):
            return c.put(route,json={"revision":state["revision"],"profile":{**profile,"config":{**config,**updates}}})
        for invalid in (dict(ssl_verify=False),dict(host="conflict"),dict(ssl_port=-1),
                        dict(ssl_ssh_host="different"),dict(tls_cert_sha256="wrong")):
            assert save(**invalid).status_code==400
        saved = save()
        assert saved.status_code==200, saved.text
        assert c.post("/v1/admin/vpn/apply",json={"revision":saved.json()["revision"],"network_ids":["moov_tiktok"]}).status_code==200
        result = c.post("/v1/vpn/profile",json={"device_id":device,"network_id":"moov_tiktok"}).json()
        assert result["config"] == dict(host="ssh.example.org",sni="edge.example.net",port=8443,
                     username="fixture",password=" test ",ssl_verify=True,tls_cert_sha256="ab"*32)


def test_no_internal_address_or_mixed_dns(monkeypatch):
    from app import vpn_drafts as api
    for ip in ("127.0.0.1","169.254.169.254","::1","::ffff:127.0.0.1","10.1.1.1","fc00::1",
               "64:ff9b::a00:1","100.64.1.1","168.63.129.16","224.0.0.1"):
        with pytest.raises(HTTPException):
            api._public_target(ip)
    async def run():
        loop = asyncio.get_running_loop()
        resolver = AsyncMock(return_value=[(0,0,0,"",(ip,443)) for ip in ("1.1.1.1","127.0.0.1")])
        monkeypatch.setattr(loop,"getaddrinfo",resolver)
        target = api.SshTlsTarget(host="ssh.example.org",sni="ssh.example.org",port=443)
        with pytest.raises(HTTPException):
            await api._resolve_target(target)
        resolver.return_value = resolver.return_value[:1]
        assert await api._resolve_target(target)==("1.1.1.1","ssh.example.org")
        target.host="8.8.8.8"
        resolver.reset_mock()
        assert await api._resolve_target(target)==("8.8.8.8",target.sni)
        resolver.assert_not_awaited()
        target.sni="invalid name"
        with pytest.raises(HTTPException):
            await api._resolve_target(target)
    asyncio.run(run())


def test_real_local_tls_and_banner(tmp_path,monkeypatch):
    from app import vpn_drafts as api
    cert, key = tmp_path/"server.pem", tmp_path/"key.pem"
    subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                    "-subj","/CN=ssh.example.org","-addext","subjectAltName=DNS:ssh.example.org,DNS:edge.example.net,DNS:*.vpn.example.org",
                    "-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert,key)
    digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    async def run():
        banner = b"Welcome\r\nSSH-2.0-OpenSSH_test\r\n"
        async def greet(reader,writer):
            writer.write(banner)
            await writer.drain()
            writer.close()
        async def local(target):
            return "127.0.0.1",target.sni
        monkeypatch.setattr(api,"_resolve_target",local)
        async with await asyncio.start_server(greet,"127.0.0.1",0,ssl=context) as server:
            target=api.SshTlsTarget(host="ssh.example.org",sni="ssh.example.org",port=server.sockets[0].getsockname()[1])
            with pytest.raises(ssl.SSLCertVerificationError):
                await api._probe_ssh_tls(target)
            cfg=dict(host=target.host,port=target.port,sni=target.sni,username="demo",password="demo",
                     tls_self_signed_pem=cert.read_text(),ssl_cert_sha256=digest.upper())
            await api.refresh_tls_pin(cfg)
            assert cfg["tls_cert_sha256"]==digest and "ssl_cert_sha256" not in cfg
            with pytest.raises(ValueError):
                await api.refresh_tls_pin(dict(cfg,tls_cert_sha256="ab"*32))
            monkeypatch.setenv("SSL_CERT_FILE",str(cert))
            assert await api.fetch_tls_cert_sha256(target.host,target.port)==digest
            for name in ("video.vpn.example.org","direct.vpn.example.org"):
                assert await api.fetch_tls_cert_sha256(target.host,target.port,name)==digest
            for name in ("vpn.example.org","x.y.vpn.example.org","video.example.org"):
                with pytest.raises(ssl.SSLCertVerificationError):
                    await api.fetch_tls_cert_sha256(target.host,target.port,name)
            alias = target.model_copy(update={"sni":"edge.example.net"})
            assert (await api._probe_ssh_tls(alias))["tls_cert_sha256"] == digest
            with pytest.raises(ssl.SSLCertVerificationError):
                await api._probe_ssh_tls(target.model_copy(update={"sni":"unlisted.example.net"}))
            result=await api._probe_ssh_tls(target)
            assert result["ssh"] and result["tls_cert_sha256"]==digest
            # Rotate the leaf while keeping the same private key, name and port.
            # A public-key hash would miss this change.
            old = cfg.copy()
            subprocess.run(["openssl","req","-x509","-key",str(key),"-days","2",
                            "-subj","/CN=ssh.example.org","-addext","subjectAltName=DNS:ssh.example.org",
                            "-out",str(cert)],check=True,capture_output=True)
            context.load_cert_chain(cert,key)
            renewed = await api.fetch_tls_cert_sha256(target.host,target.port)
            assert renewed != digest
            with pytest.raises(ValueError):
                await api.refresh_tls_pin(cfg)
            assert cfg == old
            cfg.update(tls_self_signed_pem=cert.read_text(),tls_cert_sha256=renewed)
            assert (await api.refresh_tls_pin(cfg))["tls_cert_sha256"] == renewed
            banner=b"HTTP/1.1 200 OK\r\n"
            assert not (await api._probe_ssh_tls(target))["ssh"]
            target.sni="other.example.org"
            with pytest.raises(ssl.SSLCertVerificationError):
                await api._probe_ssh_tls(target)
    asyncio.run(run())


def test_dial_only_public_server_and_authenticate_separate_sni(env, monkeypatch):
    from app import vpn_drafts as api
    target = api.SshTlsTarget(host="vpn.example.org", port=8443, sni="ssh.example.org")
    async def run():
        loop = asyncio.get_running_loop()
        lookups = AsyncMock()
        monkeypatch.setattr(loop, "getaddrinfo", lookups)
        dial = AsyncMock()
        monkeypatch.setattr(api.asyncio, "open_connection", dial)
        a = [(0, 0, 0, "", ("1.1.1.1", 8443))]
        b = [(0, 0, 0, "", ("8.8.8.8", 8443))]
        for answers in ([socket.gaierror()], [[]]):
            lookups.side_effect = answers
            with pytest.raises(HTTPException) as failure:
                await api._probe_ssh_tls(target)
            assert "serveur TLS" in failure.value.detail
            dial.assert_not_awaited()
        lookups.reset_mock()
        lookups.side_effect = [a+b]
        dial.side_effect = ssl.SSLCertVerificationError("SNI mismatch")
        with pytest.raises(ssl.SSLCertVerificationError):
            await api._probe_ssh_tls(target)
        lookups.assert_awaited_once()
        assert lookups.await_args.args[0] == "vpn.example.org."
        dial.assert_awaited_once()
        assert dial.await_args.args == ("1.1.1.1", target.port)
        assert dial.await_args.kwargs["server_hostname"] == target.sni
        assert dial.await_args.kwargs["ssl"].check_hostname
        assert dial.await_args.kwargs["ssl"].verify_mode == ssl.CERT_REQUIRED
    asyncio.run(run())


def test_accept_openssl_fingerprint_without_trusting_test_metadata(env):
    from app.vpn_profiles import validate_tls_config
    config = dict(host="ssh.example.org",sni="ssh.example.org",username="test",password="test",
                  tls_cert_sha256="sha256 Fingerprint=" + ":".join(["CE"]*32))
    validate_tls_config(config)
    assert config["tls_cert_sha256"] == "ce"*32
    for bad in ("sha256 Fingerprint=", "sha256 Fingerprint="+"XX"*32, "md5 Fingerprint="+"ee"*32):
        with pytest.raises(ValueError):
            validate_tls_config({**config, "tls_cert_sha256":bad})


def test_required_fingerprint_and_rotation(env, monkeypatch):
    from app import vpn_drafts as api
    from app.vpn_profiles import validate_tls_config
    base = dict(host="vpn.example.org", port=443, sni="vpn.example.org", username="u", password="p")
    pin = "de"*32
    for extra in ({}, {"tls_cert_sha256":None}, {"ssl_cert_sha256":"abc"},
                  {"tls_cert_sha256":pin, "ssl_cert_sha256":"ab"*32},
                  {"tls_cert_sha256":pin, "ssl_cert_sha256":""}):
        with pytest.raises(ValueError):
            validate_tls_config({**base, **extra})
    ok = dict(base, tls_cert_sha256=pin, ssl_cert_sha256="DE:"*31+"DE")
    validate_tls_config(ok)
    assert ok == dict(base,tls_cert_sha256=pin)
    before = ok.copy()
    for response in ({"ssh":True,"tls_cert_sha256":"aa"*32}, {"ssh":False,"tls_cert_sha256":pin}, TimeoutError()):
        probe = AsyncMock(side_effect=[response])
        monkeypatch.setattr(api,"_probe_ssh_tls",probe)
        with pytest.raises(ValueError):
            asyncio.run(api.refresh_tls_pin(ok))
        assert before == ok


def test_moov_sni_publication_requires_explicit_confirmation(env, monkeypatch):
    from app import vpn_drafts as api
    from app import vpn_profiles as vpn
    net = "moov_tiktok"
    with env[0].transaction() as cx:
        cx.execute("UPDATE vpn_profiles SET display_name=? WHERE network_id=?",
                   ("MOOV FORFAIT TIKTOK", net))

    def moov(rows):
        return next(p for p in rows if p["network_id"] == net)

    pin = "ab" * 32
    good = {"ssh": True, "tls_cert_sha256": pin, "expires": "fixture"}
    probe = AsyncMock(return_value=good)
    monkeypatch.setattr(api, "_probe_ssh_tls", probe)
    route = "/v1/admin/vpn/drafts"
    with client_for(env[5]) as c:
        def save(sni):
            state = c.get(route).json()
            profile = moov(state["profiles"])
            assert profile["display_name"] == "MOOV PASS TIKTOK"
            profile.update(enabled=True, protocol="SSH_TLS", config=dict(
                host="server.example.org", port=443, username="test", password="test",
                sni=sni, tls_cert_sha256=pin))
            return c.put(route, json={"revision": state["revision"], "profile": profile})

        def publish(saved, **kwargs):
            return c.post("/v1/admin/vpn/apply", json={"revision": saved.json()["revision"], **kwargs})

        assert moov(vpn.list_catalog())["display_name"] == "MOOV PASS TIKTOK"
        assert publish(save("server.example.org")).status_code == 200
        before = moov(vpn.list_admin_profiles())
        other = "different.example.net"
        err = ssl.SSLCertVerificationError("fixture")
        err.verify_code = 62
        probe.side_effect = err
        check = c.post("/v1/admin/vpn/test-ssh-tls", json={
            "host": "server.example.org", "sni": other, "port": 443})
        assert check.json()["detail"].startswith("SNI non couvert")
        saved = save(other)
        assert saved.status_code == 200
        draft = moov(c.get(route).json()["profiles"])
        assert draft["sni_uncovered"] and draft["pending"]
        assert draft["config"]["sni"] == other
        assert publish(saved, network_ids=[net]).status_code == 409
        assert publish(saved).status_code == 409
        assert moov(vpn.list_admin_profiles()) == before
        err.verify_code = 10
        assert save("expired.example.net").status_code == 400
        assert moov(c.get(route).json()["profiles"]) == draft
        assert publish(saved, confirm_uncovered_sni="wrong.example.org").status_code == 409
        assert moov(vpn.list_admin_profiles()) == before
        err.verify_code = 62
        assert publish(saved, network_ids=[net], confirm_uncovered_sni=other).status_code == 200
        live = moov(vpn.list_admin_profiles())
        assert live["config"] == dict(before["config"], sni=other)
        assert publish(saved, confirm_uncovered_sni=other).status_code == 409
        grouped = save("another.example.org")
        assert publish(grouped, confirm_uncovered_sni="another.example.org").status_code == 200
        assert moov(vpn.list_admin_profiles())["config"]["sni"] == "another.example.org"
        probe.side_effect = None
        ready = save(other)
        assert not moov(ready.json()["profiles"]).get("sni_uncovered")
        assert publish(ready).status_code == 200
        assert moov(vpn.list_admin_profiles())["config"]["sni"] == other
