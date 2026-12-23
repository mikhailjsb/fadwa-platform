"""Corte X/Z, kardex, productos rápidos y clientes desde caja (Issue #227)."""
from __future__ import annotations

import os
import uuid
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [pytest.mark.postgres,
              pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]

EMP = "EMP-FADWA-CORTES"
CLAVE = "clave-de-prueba-larga-2"


def _url(nombre):
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


@pytest.fixture(scope="module")
def clientes():
    from fastapi.testclient import TestClient

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno
    from servicio.core.permisos import cargar_actor
    from servicio.cafeteria.operacion import Nucleo

    nombre = f"fadwa_http_cortes_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE", "EMPRESA_ES_SINTETICA")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(DATABASE_URL=_url(nombre), ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
                      EMPRESA_ID=EMP, EMPRESA_NOMBRE="Fadwa cortes", EMPRESA_ES_SINTETICA="1")
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("INSERT INTO empresas VALUES (%s, '76000019-7', 'Herencia SpA (sintética)') ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES "
                      "(%s, 'A', 'CAFETERIA', 'Local A', true) ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO mesas VALUES (%s, 'A', 'A1', 'Mesa A1')", (EMP,))
            c.execute("INSERT INTO insumos VALUES (%s, 'cafe', 'Café', 'g', 30)", (EMP,))
            c.execute(
                "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre, nivel, saldo_puntos, opt_out_campanas) "
                "VALUES (%s, 'SOC-1', '56912345678', 'Dalal Prueba', 'bronce', 100, false)",
                (EMP,),
            )
            ids = {}
            for usuario, sucursal, rol in (("cajera-a", "A", "caja"), ("gerente", None, "gerencia")):
                ids[usuario] = seguridad.crear_usuario(c, EMP, usuario, "caja", CLAVE)
                c.execute("INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, %s)",
                          (ids[usuario], EMP, sucursal, rol))
            Nucleo(c).publicar_producto(cargar_actor(c, ids["gerente"]), EMP, "cafe", "Café", 4000, "barra", {"cafe": 18}, ["A"])
        sesiones = {"url": _url(nombre)}
        for usuario in ("cajera-a", "gerente"):
            cliente = TestClient(app)
            r = cliente.post("/sesion", json={"usuario": usuario, "clave": CLAVE})
            assert r.status_code == 200, r.text
            sesiones[usuario] = cliente
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (ids["gerente"],))
        yield sesiones
    finally:
        for k, v in previo.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def h():
    return {"Idempotency-Key": uuid.uuid4().hex}


@pytest.mark.rf("RF-040")
def test_corte_x_parcial_y_corte_z_al_cerrar(clientes):
    caja = clientes["cajera-a"]
    r = caja.post("/cafeteria/caja/A/turnos", json={"fondo_inicial_clp": 10000}, headers=h())
    assert r.status_code == 200, r.text
    turno = r.json()["turno_id"]

    cuenta = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "A1"}, headers=h()).json()["cuenta_id"]
    caja.post(f"/cafeteria/cuentas/{cuenta}/lineas", json={"items": [{"producto_id": "cafe", "cantidad": 1}]}, headers=h())
    caja.post(f"/cafeteria/cuentas/{cuenta}/pagos", json={"medio": "efectivo", "monto_clp": 5000, "referencia_externa": "EF-C1"},
              headers=h())

    x = caja.get(f"/cafeteria/caja/turnos/{turno}/corte-x")
    assert x.status_code == 200, x.text
    body = x.json()
    assert body["tipo_corte"] == "x"
    assert body["etiqueta"].startswith("Corte X")
    assert body["fondo_inicial_clp"] == 10000
    assert body["por_medio_clp"]["efectivo"] == 4000
    assert body["cantidad_ventas"] >= 1
    assert "ticket_promedio_clp" in body
    assert body["diferencia_arqueo_clp"] is None  # aún abierto

    z_antes = caja.get(f"/cafeteria/caja/turnos/{turno}/corte-z")
    assert z_antes.status_code == 409

    # 10000 fondo + 4000 venta = 14000 esperado.
    cierre = caja.post(f"/cafeteria/caja/turnos/{turno}/cierre", json={"arqueo": {"10000": 1, "2000": 2}}, headers=h())
    assert cierre.status_code == 200, cierre.text

    z = caja.get(f"/cafeteria/caja/turnos/{turno}/corte-z")
    assert z.status_code == 200, z.text
    assert z.json()["tipo_corte"] == "z"
    assert z.json()["estado_turno"] == "cerrado"

    xlsx = caja.get(f"/cafeteria/caja/turnos/{turno}/corte-x?formato=xlsx")
    assert xlsx.status_code == 200
    assert "spreadsheetml" in xlsx.headers["content-type"]
    pdf = caja.get(f"/cafeteria/caja/turnos/{turno}/corte-z?formato=pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


@pytest.mark.rf("RF-040")
def test_productos_rapidos_y_busqueda_clientes_desde_caja(clientes):
    caja = clientes["cajera-a"]
    fav = caja.get("/cafeteria/caja/A/productos-rapidos")
    assert fav.status_code == 200
    assert "productos" in fav.json()
    # Sin historial cae a la carta.
    assert any(p["producto_id"] == "cafe" for p in fav.json()["productos"])

    bus = caja.get("/cafeteria/caja/A/clientes?q=Dalal")
    assert bus.status_code == 200, bus.text
    assert any(s["nombre"] == "Dalal Prueba" for s in bus.json()["club"])

    corto = caja.get("/cafeteria/caja/A/clientes?q=x")
    assert corto.status_code == 422


@pytest.mark.rf("RF-075")
def test_cajero_no_ve_costos_en_kardex_ni_inteligencia(clientes):
    caja = clientes["cajera-a"]
    ger = clientes["gerente"]
    # Inventario sin costos para caja.
    inv = caja.get("/cafeteria/inventario/A")
    assert inv.status_code == 200
    assert "valor" not in inv.json()

    kardex = caja.get("/cafeteria/inventario/A/kardex/cafe")
    assert kardex.status_code == 200
    for m in kardex.json()["movimientos"]:
        assert "costo_unitario_clp" not in m

    # Inteligencia y exportes: caja denegada.
    assert caja.get("/cafeteria/inteligencia/sucursales/A/comercial").status_code == 403
    assert caja.get("/cafeteria/inteligencia/sucursales/A/resumen-diario").status_code == 403
    assert caja.get("/cafeteria/inteligencia/sucursales/A/exportar.xlsx").status_code == 403

    ok = ger.get("/cafeteria/inteligencia/sucursales/A/resumen-diario")
    assert ok.status_code == 200
    assert "venta_dia_clp" in ok.json()
    assert "top5" in ok.json()
