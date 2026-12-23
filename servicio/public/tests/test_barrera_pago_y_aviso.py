"""Barrera pago→QR, teléfono +56 9 y aviso de pedido listo (#221)."""
from __future__ import annotations

import uuid

import psycopg
import pytest

from servicio.public.tests.test_api_publica import EMP, _auth, _publicar_revision, clientes  # noqa: F401
from servicio.public.tests.test_pedidos_publicos import TELEFONO, _liberar, _post

pytestmark = [pytest.mark.postgres]


@pytest.fixture(scope="module", autouse=True)
def _revision(clientes):
    _publicar_revision(clientes, motivo="carta barrera pago")


def test_sin_telefono_o_telefono_malo_se_rechaza(clientes):
    assert _post(clientes, {"items": [{"id": "espresso", "quantity": 1}], "name": "Ana", "phone": "812345678"}).status_code == 422
    # Forzar cuerpo sin phone: el helper lo agrega; mandamos phone vacío explícito.
    r = clientes["cliente"].post(
        "/api/v1/public/orders",
        json={"items": [{"id": "espresso", "quantity": 1}], "name": "Ana", "phone": ""},
        headers={**_auth(), "Idempotency-Key": uuid.uuid4().hex},
    )
    assert r.status_code == 422
    r2 = clientes["cliente"].post(
        "/api/v1/public/orders",
        json={"items": [{"id": "espresso", "quantity": 1}], "name": "Ana"},
        headers={**_auth(), "Idempotency-Key": uuid.uuid4().hex},
    )
    assert r2.status_code == 422


def test_pedido_impago_no_obtiene_qr_y_si_tras_confirmar_pago(clientes):
    r = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}], "name": "Pía", "phone": "9 8765 4321"})
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "pendiente_pago" and "pickupCode" not in body
    token = body["orderToken"]
    qr = clientes["cliente"].get(f"/api/v1/public/orders/{token}/pickup-qr", headers=_auth())
    assert qr.status_code == 409
    assert "Pago pendiente" in qr.json()["detail"]["detalle"]
    with psycopg.connect(clientes["url"]) as c:
        tel = c.execute(
            "SELECT telefono_e164, pago_confirmado FROM pedidos_web_contacto WHERE token = %s", (token,),
        ).fetchone()
        assert tel == ("+56987654321", False)
        assert c.execute(
            "SELECT count(*) FROM unidades_consumo u JOIN pedidos_publicos p ON p.cuenta_id = u.cuenta_id "
            "WHERE p.token = %s AND u.estado = 'enviada'", (token,),
        ).fetchone()[0] == 0
    liberado = _liberar(clientes, token)
    assert liberado["pickupCode"]
    assert clientes["cliente"].get(f"/api/v1/public/orders/{token}/pickup-qr", headers=_auth()).status_code == 200
    seg = clientes["cliente"].get(f"/api/v1/public/orders/{token}", headers=_auth()).json()
    assert seg["pickupCode"] == liberado["pickupCode"] and seg["status"] == "en_preparacion"


def test_enviar_comanda_rechaza_pedido_web_impago_y_acepta_tras_pago(clientes):
    """Desde caja: POST comandas → 409 si el pedido web sigue impago; 200 tras confirmar pago."""
    from fastapi.testclient import TestClient

    r = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}], "name": "Caja", "phone": TELEFONO})
    assert r.status_code == 202
    token = r.json()["orderToken"]
    with psycopg.connect(clientes["url"]) as c:
        cuenta = c.execute(
            "SELECT cuenta_id FROM pedidos_publicos WHERE empresa_id = %s AND token = %s",
            (EMP, token),
        ).fetchone()[0]
    caja = TestClient(clientes["app"])
    assert caja.post("/sesion", json={"usuario": "cajera", "clave": "clave-de-prueba-larga-2"}).status_code == 200
    detalle = caja.get(f"/cafeteria/cuentas/{cuenta}/detalle")
    assert detalle.status_code == 200
    assert detalle.json()["pedido_web"] is True and detalle.json()["pago_confirmado"] is False
    bloqueado = caja.post(
        f"/cafeteria/cuentas/{cuenta}/comandas",
        headers={"Idempotency-Key": uuid.uuid4().hex},
    )
    assert bloqueado.status_code == 409
    assert "Pago pendiente" in bloqueado.json()["detail"]["detalle"]
    # Confirmar pago sin liberar comanda automáticamente (solo marca el flag).
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE pedidos_web_contacto SET pago_confirmado = true, pago_confirmado_en = clock_timestamp() "
            "WHERE empresa_id = %s AND token = %s",
            (EMP, token),
        )
    ok = caja.post(
        f"/cafeteria/cuentas/{cuenta}/comandas",
        headers={"Idempotency-Key": uuid.uuid4().hex},
    )
    assert ok.status_code == 200, ok.text
    assert "comandas" in ok.json() and ok.json()["comandas"]


def test_aviso_al_marcar_listo_y_enlace_whatsapp(clientes):
    from fastapi.testclient import TestClient
    from servicio.cafeteria.operacion import Nucleo
    from servicio.core.permisos import cargar_actor

    r = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}], "name": "Diego", "phone": TELEFONO})
    token = r.json()["orderToken"]
    liberado = _liberar(clientes, token)
    cuenta = liberado["cuenta_id"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        unidad = c.execute(
            "SELECT id FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s", (EMP, cuenta),
        ).fetchone()[0]
        # Usuario cocina
        from servicio import seguridad
        coc_id = seguridad.crear_usuario(c, EMP, f"cocina-{uuid.uuid4().hex[:6]}", "caja", "clave-de-prueba-larga-2")
        c.execute(
            "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, 'CENTRO', 'produccion')",
            (coc_id, EMP),
        )
        out = Nucleo(c).marcar_preparada(cargar_actor(c, coc_id), EMP, unidad)
        assert out["estado"] == "preparada"
        assert out.get("aviso", {}).get("wa_me", "").startswith("https://wa.me/569")
        aviso = c.execute(
            "SELECT estado, telefono_e164, mensaje FROM avisos_pedido_cliente WHERE cuenta_id = %s", (cuenta,),
        ).fetchone()
        assert aviso[0] == "pendiente" and aviso[1] == TELEFONO
        assert "listo" in aviso[2].lower()
    caja = TestClient(clientes["app"])
    assert caja.post("/sesion", json={"usuario": "cajera", "clave": "clave-de-prueba-larga-2"}).status_code == 200
    lista = caja.get("/cafeteria/sucursales/CENTRO/pedidos-web").json()
    mio = next(p for p in lista if p["cuenta_id"] == cuenta)
    assert mio["aviso"]["wa_me"].startswith("https://wa.me/")
    assert "listo" in mio["aviso"]["mensaje"].lower()
