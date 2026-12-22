"""Issue #225: ip_visible valida X-Forwarded-For y solo confía con proxy configurado."""
from __future__ import annotations

from types import SimpleNamespace

from servicio.rutas import comun


def _req(peer: str | None, xff: str | None = None):
    client = SimpleNamespace(host=peer) if peer is not None else None
    headers = {}
    if xff is not None:
        headers["x-forwarded-for"] = xff
    return SimpleNamespace(client=client, headers=headers)


def test_sin_proxy_ignora_xff(monkeypatch):
    monkeypatch.delenv("RAILWAY_ENVIRONMENT", raising=False)
    monkeypatch.delenv("CONFIAR_PROXY", raising=False)
    assert comun.ip_visible(_req("203.0.113.10", "198.51.100.1")) == "203.0.113.10"


def test_con_proxy_toma_ultimo_salto_valido(monkeypatch):
    monkeypatch.setenv("CONFIAR_PROXY", "1")
    assert comun.ip_visible(_req("10.0.0.1", "198.51.100.1, 203.0.113.9")) == "203.0.113.9"
    assert comun.ip_visible(_req("10.0.0.1", "2001:db8::1")) == "2001:db8::1"


def test_con_proxy_descarta_xff_invalido(monkeypatch):
    monkeypatch.setenv("CONFIAR_PROXY", "1")
    assert comun.ip_visible(_req("203.0.113.10", "not-an-ip")) == "203.0.113.10"
    assert comun.ip_visible(_req("203.0.113.10", "evil.com")) == "203.0.113.10"
    assert comun.ip_visible(_req("203.0.113.10", "203.0.113.9:8080")) == "203.0.113.10"
