"""Defensa en profundidad del canal público: PIN por IP, mesa distribuida, QR, edge, observabilidad."""
from __future__ import annotations

import os
import uuid

import psycopg
import pytest

from servicio.public import mesa_qr
from servicio.public.tests.test_api_publica import EMP, TOKEN, _auth, _publicar_revision, clientes  # noqa: F401

SECRETO = "secreto-de-prueba-del-qr-de-mesa-0123456789"
pytestmark = [pytest.mark.postgres]


def _pedido(clientes, token=None, pin=None, clave=None, headers=None, **extra):
    cuerpo = {"items": [{"id": "espresso", "quantity": 1}], "name": "Cliente", "phone": "+56912345678", **extra}
    if token is not None:
        cuerpo["mesaToken"] = token
    if pin is not None:
        cuerpo["mesaPin"] = pin
    cab = {**_auth(), "Idempotency-Key": clave or uuid.uuid4().hex}
    if headers:
        cab.update(headers)
    return clientes["cliente"].post("/api/v1/public/orders", json=cuerpo, headers=cab)


def _codigo(r):
    detalle = r.json().get("detail")
    return detalle.get("codigo") if isinstance(detalle, dict) else None


def _nucleo(clientes, usuario="ger_id"):
    from servicio.cafeteria.operacion import Nucleo
    from servicio.core.permisos import cargar_actor
    c = psycopg.connect(clientes["url"], autocommit=True)
    return c, Nucleo(c), cargar_actor(c, clientes[usuario])


def _emitir(clientes, mesa="M1"):
    c, n, actor = _nucleo(clientes)
    with c:
        return mesa_qr.emitir(n, SECRETO, actor, EMP, "CENTRO", mesa)


def _liberar(clientes, mesa="M1"):
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE cuentas SET estado = 'anulada' WHERE mesa_id = %s AND estado = 'abierta'", (mesa,))
        c.execute("UPDATE mesas_qr SET fallos = 0, bloqueada_hasta = NULL WHERE mesa_id = %s", (mesa,))
        c.execute("DELETE FROM limites_tasa_publico WHERE clave LIKE 'pinfail:%'")
        c.execute("UPDATE mesas SET activa = true WHERE id = %s", (mesa,))


@pytest.fixture(scope="module", autouse=True)
def _carta(clientes):
    _publicar_revision(clientes, motivo="carta seguridad publica")


def test_bloqueo_pin_por_ip_no_afecta_otra_ip(clientes):
    _liberar(clientes)
    qr = _emitir(clientes)
    malo = "0000" if qr["pin"] != "0000" else "1111"
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        for _ in range(mesa_qr.MAX_FALLOS_IP):
            try:
                mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], malo, ip="203.0.113.10")
            except mesa_qr.PinIncorrecto:
                pass
            except mesa_qr.PinBloqueadoIp:
                break
        with pytest.raises(mesa_qr.PinBloqueadoIp):
            mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], qr["pin"], ip="203.0.113.10")
        # Otra IP legítima no se ve afectada
        assert mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], qr["pin"], ip="198.51.100.2") == "M1"
    _liberar(clientes)


def test_bloqueo_mesa_requiere_ips_distintas(clientes):
    _liberar(clientes)
    qr = _emitir(clientes)
    malo = "0000" if qr["pin"] != "0000" else "1111"
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        # 3 IPs × 4 fallos = 12 → bloqueo de mesa
        for i, ip in enumerate(("203.0.113.1", "203.0.113.2", "203.0.113.3")):
            for _ in range(4):
                try:
                    mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], malo, ip=ip)
                except mesa_qr.PinIncorrecto:
                    pass
                except mesa_qr.PinBloqueadoIp:
                    pass
                except mesa_qr.MesaBloqueada:
                    break
        with pytest.raises(mesa_qr.MesaBloqueada):
            mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], qr["pin"], ip="203.0.113.9")
    _liberar(clientes)


def test_mesa_inactiva_rechaza_pedido_qr(clientes):
    _liberar(clientes)
    qr = _emitir(clientes)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE mesas SET activa = false WHERE empresa_id = %s AND id = 'M1'", (EMP,))
    r = _pedido(clientes, qr["token"], qr["pin"])
    assert r.status_code == 409 and _codigo(r) == "mesa_inactiva"
    _liberar(clientes)


def test_monto_excedido_en_pedido_qr(clientes, monkeypatch):
    _liberar(clientes)
    monkeypatch.setenv("PUBLIC_QR_MAX_MONTO_CLP", "100")
    qr = _emitir(clientes)
    r = _pedido(clientes, qr["token"], qr["pin"])
    assert r.status_code == 422 and _codigo(r) == "monto_excedido"
    monkeypatch.delenv("PUBLIC_QR_MAX_MONTO_CLP", raising=False)
    _liberar(clientes)


def test_expira_pedido_qr_abandonado_libera_mesa(clientes, monkeypatch):
    _liberar(clientes)
    monkeypatch.setenv("PUBLIC_QR_EXPIRA_MINUTOS", "20")
    qr = _emitir(clientes)
    r1 = _pedido(clientes, qr["token"], qr["pin"])
    assert r1.status_code in (200, 202), r1.text
    # Simula abandono: cuenta abierta sin pago, abierta hace 30 min
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET abierta_en = NOW() - interval '30 minutes' "
            "WHERE mesa_id = 'M1' AND estado = 'abierta'"
        )
        c.execute(
            "UPDATE pedidos_web_contacto SET pago_confirmado = false "
            "WHERE cuenta_id IN (SELECT id FROM cuentas WHERE mesa_id = 'M1' AND estado = 'abierta')"
        )
    r2 = _pedido(clientes, qr["token"], qr["pin"], phone="+56987654321", name="Otro")
    assert r2.status_code in (200, 202), r2.text
    _liberar(clientes)


def test_ip_bloqueada_rechaza_orders(clientes):
    _liberar(clientes)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO ips_bloqueadas_publico (ip, motivo, creado_por, activa) "
            "VALUES ('testclient', 'prueba', 'test', TRUE) "
            "ON CONFLICT (ip) DO UPDATE SET activa = TRUE, bloqueada_hasta = NULL"
        )
    try:
        r = _pedido(clientes)
        # TestClient peer suele ser "testclient"
        assert r.status_code == 403 and _codigo(r) == "ip_bloqueada"
    finally:
        with psycopg.connect(clientes["url"], autocommit=True) as c:
            c.execute("UPDATE ips_bloqueadas_publico SET activa = FALSE WHERE ip = 'testclient'")


def test_edge_shared_secret_exige_cabecera(clientes, monkeypatch):
    monkeypatch.setenv("EDGE_SHARED_SECRET", "borde-secreto-xyz")
    try:
        r = clientes["cliente"].get("/api/v1/public/catalog", headers=_auth())
        assert r.status_code == 403
        assert r.json()["detail"]["codigo"] == "origen_invalido"
        r2 = clientes["cliente"].get(
            "/api/v1/public/catalog",
            headers={**_auth(), "X-Fadwa-Edge": "borde-secreto-xyz"},
        )
        assert r2.status_code == 200
    finally:
        monkeypatch.delenv("EDGE_SHARED_SECRET", raising=False)


def test_api_observabilidad_seguridad(clientes):
    from fastapi.testclient import TestClient

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO eventos_seguridad_publica "
            "(tipo, severidad, ip, pais, region, ciudad, bloqueado, puntaje) "
            "VALUES ('pin_invalido', 'media', '203.0.113.8', 'CL', 'Ñuble', 'Chillán', false, 1), "
            "('limite_tasa', 'media', '203.0.113.8', 'CL', 'Ñuble', 'Chillán', true, 3), "
            "('geo_fuera_zona', 'baja', '198.51.100.1', 'AR', 'BA', 'Buenos Aires', false, 1)"
        )

    ger = TestClient(clientes["app"])
    r_login = ger.post("/sesion", json={"usuario": "gerente", "clave": "clave-de-prueba-larga-2"})
    assert r_login.status_code == 200, r_login.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (clientes["ger_id"],))

    r = ger.get("/seguridad/observabilidad?horas=24")
    assert r.status_code == 200, r.text
    body = r.json()
    assert "resumen" in body and "eventos" in body and "capas" in body
    assert body["capas"]["rate_limit_persistente"] is True
    assert body["resumen"]["total_eventos"] >= 3
    assert body["eventos"]["pagina"] == 1

    rb = ger.post("/seguridad/ips-bloqueadas", json={"ip": "203.0.113.99", "motivo": "prueba", "minutos": 30})
    assert rb.status_code == 200, rb.text
    rd = ger.delete("/seguridad/ips-bloqueadas/203.0.113.99")
    assert rd.status_code == 200 and rd.json()["desbloqueada"] is True


def test_tasa_persistente_fallback_memoria():
    from servicio.public import eventos_seguridad as es
    ok1, _ = es.incrementar_tasa(None, "unit:test:a", ventana_s=60, maximo=2)
    ok2, _ = es.incrementar_tasa(None, "unit:test:a", ventana_s=60, maximo=2)
    ok3, espera = es.incrementar_tasa(None, "unit:test:a", ventana_s=60, maximo=2)
    assert ok1 and ok2 and not ok3 and espera >= 1
