"""#384 (primer corte) por la API: el cierre de turno y de día responde 409 con una cuenta abierta; al cobrarla o anularla, cierra."""
from __future__ import annotations

import uuid
from datetime import date

import pytest

from servicio.cafeteria.tests.test_mesas_orden_y_tope import EMP, URL_SERVIDOR, clientes  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def h():
    return {"Idempotency-Key": uuid.uuid4().hex}


def _abrir_turno(caja):
    r = caja.post("/cafeteria/caja/A/turnos", json={"fondo_inicial_clp": 10000}, headers=h())
    assert r.status_code == 200, r.text
    return r.json()["turno_id"]


def _cuenta(caja, con_cafe=True):
    r = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria"}, headers=h())
    assert r.status_code == 200, r.text
    cuenta = r.json()["cuenta_id"]
    if con_cafe:
        assert caja.post(f"/cafeteria/cuentas/{cuenta}/lineas", json={"items": [{"producto_id": "cafe", "cantidad": 1}]}, headers=h()).status_code == 200
    return cuenta


def test_el_turno_no_cierra_con_una_cuenta_con_saldo_y_cierra_al_cobrarla(clientes):  # noqa: F811
    caja = clientes["cajera-a"]
    turno = _abrir_turno(caja)
    cuenta = _cuenta(caja)
    r = caja.post(f"/cafeteria/caja/turnos/{turno}/cierre", json={"arqueo": {"10000": 1}}, headers=h())
    assert r.status_code == 409 and "cuenta(s) abierta(s)" in r.text and cuenta in r.text, r.text
    estado = caja.get("/cafeteria/caja/A/estado").json()
    assert [x["cuenta_id"] for x in estado["cuentas_por_cerrar"]] == [cuenta] and estado["cuentas_por_cerrar"][0]["saldo_clp"] == 4000
    assert caja.post(f"/cafeteria/cuentas/{cuenta}/pagos", json={"medio": "tarjeta", "monto_clp": 4000, "referencia_externa": "t-1"}, headers=h()).status_code == 200
    r = caja.post(f"/cafeteria/caja/turnos/{turno}/cierre", json={"arqueo": {"10000": 1}}, headers=h())
    assert r.status_code == 200, r.text


def test_el_turno_no_cierra_con_una_cuenta_vacia_y_cierra_al_anularla(clientes):  # noqa: F811
    caja = clientes["cajera-a"]
    turno = _abrir_turno(caja)
    vacia = _cuenta(caja, con_cafe=False)
    assert caja.post(f"/cafeteria/caja/turnos/{turno}/cierre", json={"arqueo": {"10000": 1}}, headers=h()).status_code == 409
    assert next(x for x in caja.get("/cafeteria/caja/A/estado").json()["cuentas_por_cerrar"] if x["cuenta_id"] == vacia)["vacia"] is True
    assert caja.post(f"/cafeteria/cuentas/{vacia}/anular", json={"motivo": "Cliente se fue sin pedir"}, headers=h()).status_code == 200
    assert caja.post(f"/cafeteria/caja/turnos/{turno}/cierre", json={"arqueo": {"10000": 1}}, headers=h()).status_code == 200


def test_el_dia_no_cierra_con_una_cuenta_abierta_y_cierra_al_anularla(clientes):  # noqa: F811
    from fastapi.testclient import TestClient
    caja, gerente = clientes["cajera-a"], TestClient(clientes["gerente"].app)
    import psycopg
    from servicio import seguridad
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        uid = seguridad.crear_usuario(c, EMP, "admin-384", "admin", "clave-de-prueba-larga-1")
        c.execute("INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, NULL, 'administracion')", (uid, EMP))
    r = gerente.post("/sesion", json={"usuario": "admin-384", "clave": "clave-de-prueba-larga-1"})
    assert r.status_code == 200, r.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (uid,))
    hoy = date.today().isoformat()
    olvidada = _cuenta(caja, con_cafe=False)   # sin turno abierto: la cuenta quedó abierta
    r = gerente.post("/cafeteria/caja/A/dia/cierre", json={"fecha": hoy, "observacion": "Cierro igual, explicado aquí"}, headers=h())
    assert r.status_code == 409 and "no se puede cerrar el día" in r.text, r.text
    resumen = gerente.get(f"/cafeteria/caja/A/dia?fecha={hoy}").json()
    assert olvidada in [x["cuenta_id"] for x in resumen["cuentas_por_cerrar"]]
    assert caja.post(f"/cafeteria/cuentas/{olvidada}/anular", json={"motivo": "Cuenta abierta por error"}, headers=h()).status_code == 200
    r = gerente.post("/cafeteria/caja/A/dia/cierre", json={"fecha": hoy, "observacion": "Sin turnos hoy; nada que cobrar"}, headers=h())
    assert r.status_code == 200, r.text
