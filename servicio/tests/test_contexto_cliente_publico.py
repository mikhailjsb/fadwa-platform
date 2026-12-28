"""contexto_cliente_publico: cabeceras firmadas, Cloudflare y fallback."""
from __future__ import annotations

import hashlib
import hmac
import time
from types import SimpleNamespace

from servicio.rutas import comun


def _req(peer="10.0.0.1", headers=None, token=None):
    app = SimpleNamespace(state=SimpleNamespace(configuracion=SimpleNamespace(public_api_token=token)))
    client = SimpleNamespace(host=peer) if peer is not None else None
    return SimpleNamespace(client=client, headers=headers or {}, app=app)


def _firmar(token: str, ts: str, ip: str, country="", region="", city="") -> str:
    return hmac.new(
        token.encode("utf-8"),
        f"{ts}|{ip}|{country}|{region}|{city}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def test_landing_firmado_valido(monkeypatch):
    monkeypatch.delenv("RAILWAY_ENVIRONMENT", raising=False)
    monkeypatch.delenv("CONFIAR_PROXY", raising=False)
    token = "tok-secreto-prueba"
    ts = str(int(time.time()))
    ip = "203.0.113.50"
    sig = _firmar(token, ts, ip, "CL", "Ñuble", "Chillán")
    req = _req(
        headers={
            "x-fadwa-client-ip": ip,
            "x-fadwa-client-country": "CL",
            "x-fadwa-client-region": "Ñuble",
            "x-fadwa-client-city": "Chillán",
            "x-fadwa-client-ts": ts,
            "x-fadwa-client-sig": sig,
        },
        token=token,
    )
    ctx = comun.contexto_cliente_publico(req)
    assert ctx["fuente"] == "landing_firmado"
    assert ctx["ip"] == ip
    assert ctx["pais"] == "CL"
    assert ctx["region"] == "Ñuble"
    assert ctx["ciudad"] == "Chillán"


def test_landing_firmado_firma_invalida_cae_a_proxy(monkeypatch):
    monkeypatch.delenv("RAILWAY_ENVIRONMENT", raising=False)
    monkeypatch.delenv("CONFIAR_PROXY", raising=False)
    ts = str(int(time.time()))
    req = _req(
        peer="198.51.100.1",
        headers={
            "x-fadwa-client-ip": "203.0.113.50",
            "x-fadwa-client-ts": ts,
            "x-fadwa-client-sig": "deadbeef",
        },
        token="tok",
    )
    ctx = comun.contexto_cliente_publico(req)
    assert ctx["fuente"] == "proxy"
    assert ctx["ip"] == "198.51.100.1"


def test_landing_firmado_ts_vencido(monkeypatch):
    monkeypatch.delenv("CONFIAR_PROXY", raising=False)
    token = "tok"
    ts = str(int(time.time()) - 400)
    ip = "203.0.113.9"
    sig = _firmar(token, ts, ip)
    req = _req(
        peer="10.0.0.2",
        headers={
            "x-fadwa-client-ip": ip,
            "x-fadwa-client-ts": ts,
            "x-fadwa-client-sig": sig,
        },
        token=token,
    )
    ctx = comun.contexto_cliente_publico(req)
    assert ctx["fuente"] == "proxy"
    assert ctx["ip"] == "10.0.0.2"


def test_cloudflare_con_proxy_confianza(monkeypatch):
    monkeypatch.setenv("CONFIAR_PROXY", "1")
    req = _req(
        peer="10.0.0.1",
        headers={
            "cf-connecting-ip": "198.51.100.77",
            "cf-ipcountry": "CL",
            "cf-region": "Biobío",
            "cf-ipcity": "Concepción",
        },
        token=None,
    )
    ctx = comun.contexto_cliente_publico(req)
    assert ctx["fuente"] == "cloudflare"
    assert ctx["ip"] == "198.51.100.77"
    assert ctx["pais"] == "CL"
    assert ctx["region"] == "Biobío"
    assert ctx["ciudad"] == "Concepción"
