"""Operación en vivo del salón e Inteligencia de Salón (#223)."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import psycopg
import pytest

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]

EMP = "EMP-FADWA-SALON"
CLAVE = "clave-de-prueba-larga-4"
ZONA = ZoneInfo("America/Santiago")


def _url(nombre):
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


@pytest.fixture(scope="module")
def clientes():
    from fastapi.testclient import TestClient

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.cafeteria.operacion import Nucleo
    from servicio.configuracion import cargar_desde_entorno
    from servicio.core.permisos import cargar_actor

    nombre = f"fadwa_http_salon_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE", "EMPRESA_ES_SINTETICA")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(
        DATABASE_URL=_url(nombre), ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP, EMPRESA_NOMBRE="Fadwa salón", EMPRESA_ES_SINTETICA="1",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        ids = {}
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute(
                "INSERT INTO empresas VALUES (%s, '76000099-7', 'Herencia SpA (sintética)') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) "
                "VALUES (%s, 'A', 'CAFETERIA', 'Local A', true), (%s, 'B', 'CAFETERIA', 'Local B', true) "
                "ON CONFLICT DO NOTHING",
                (EMP, EMP),
            )
            for usuario, sucursal, rol in (
                ("ger", None, "gerencia"),
                ("caja", "A", "caja"),
                ("adm-b", "B", "administracion"),
                ("fin", None, "finanzas"),
                ("bodega", "A", "bodega"),
                ("prod", "A", "produccion"),
            ):
                ids[usuario] = seguridad.crear_usuario(c, EMP, usuario, "caja", CLAVE)
                c.execute(
                    "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, %s)",
                    (ids[usuario], EMP, sucursal, rol),
                )
            Nucleo(c).publicar_producto(
                cargar_actor(c, ids["ger"]), EMP, "latte", "Latte", 3200, "barra", {}, ["A"]
            )
            c.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, asientos) "
                "VALUES (%s, 'A', 'M1', 'Mesa 1', 100, 200, 80, 80, 4) ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO planos_salon (empresa_id, sucursal_id, ancho_cm, alto_cm, elementos, actualizado_por) "
                "VALUES (%s, 'A', 620, 1140, %s::jsonb, %s) ON CONFLICT DO NOTHING",
                (
                    EMP,
                    '[{"tipo":"zona","nombre":"Salón ventanal","x":50,"y":100,"ancho":400,"alto":400,"color":"salvia"}]',
                    ids["ger"],
                ),
            )
            c.execute(
                "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre, nivel, saldo_puntos) "
                "VALUES (%s, 'SOC1', 'dalal@fadwa.cl', 'Dalal', 'oro', 120) ON CONFLICT DO NOTHING",
                (EMP,),
            )
        sesiones = {}
        for usuario in ("ger", "caja", "adm-b", "fin", "bodega", "prod"):
            cli = TestClient(app)
            assert cli.post("/sesion", json={"usuario": usuario, "clave": CLAVE}).status_code == 200
            sesiones[usuario] = cli
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            # Tras el login: roles privilegiados requieren TOTP en operaciones, no en la cookie ya abierta.
            c.execute(
                "UPDATE usuarios SET totp_activado = true WHERE id = ANY(%s)",
                ([ids["ger"], ids["adm-b"], ids["fin"]],),
            )
        sesiones["ids"] = ids
        sesiones["url"] = _url(nombre)
        yield sesiones
    finally:
        for k, v in previo.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def _hdr(clave):
    return {"Idempotency-Key": clave}


@pytest.mark.rf("RF-090")
def test_salon_en_vivo_senales_asignacion_y_permisos(clientes):
    caja, ger, otra = clientes["caja"], clientes["ger"], clientes["adm-b"]
    base = "/cafeteria/sucursales/A/salon"

    r = caja.get(base)
    assert r.status_code == 200
    cuerpo = r.json()
    assert "resumen" in cuerpo and "mesas" in cuerpo
    mesa = next(m for m in cuerpo["mesas"] if m["mesa_id"] == "M1")
    assert mesa["estado_operativo"] == "libre"
    assert mesa.get("minutos_abierta") is None

    # Abrir cuenta en la mesa
    abierta = caja.post(
        "/cafeteria/cuentas",
        json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "M1"},
        headers=_hdr(f"abrir-{uuid.uuid4().hex}"),
    )
    assert abierta.status_code == 200
    cuenta_id = abierta.json()["cuenta_id"]

    vivo = caja.get(base).json()
    mesa = next(m for m in vivo["mesas"] if m["mesa_id"] == "M1")
    assert mesa["cuenta_id"] == cuenta_id
    assert mesa["estado_operativo"] == "esperando_atencion"
    assert mesa["minutos_abierta"] is not None
    assert vivo["resumen"]["mesas_ocupadas"] == 1

    equipo = caja.get(base + "/equipo")
    assert equipo.status_code == 200
    assert any(p["usuario_id"] == clientes["ids"]["caja"] for p in equipo.json()["equipo"])

    # Asignar responsable (caja puede)
    asg = caja.post(
        f"{base}/mesas/M1/responsable",
        json={"usuario_id": clientes["ids"]["caja"]},
        headers=_hdr(f"resp-{uuid.uuid4().hex}"),
    )
    assert asg.status_code == 200
    assert asg.json()["atendido_por"] == clientes["ids"]["caja"]

    com = caja.post(
        f"{base}/mesas/M1/comensales",
        json={"comensales": 3},
        headers=_hdr(f"com-{uuid.uuid4().hex}"),
    )
    assert com.status_code == 200 and com.json()["comensales"] == 3

    club = caja.post(
        f"{base}/mesas/M1/cliente",
        json={"socio_id": "SOC1", "preferencias": "leche vegetal"},
        headers=_hdr(f"cli-{uuid.uuid4().hex}"),
    )
    assert club.status_code == 200
    mesa = next(m for m in caja.get(base).json()["mesas"] if m["mesa_id"] == "M1")
    assert mesa["fidelizacion"]["tipo"] == "club"
    assert mesa["fidelizacion"]["preferencias"] == "leche vegetal"
    assert mesa["comensales"] == 3

    # Local ajeno
    assert otra.get(base).status_code == 404
    # Caja no ve inteligencia de salón
    assert caja.get("/cafeteria/inteligencia/sucursales/A/salon").status_code == 403
    # Gerencia y finanzas sí
    assert ger.get("/cafeteria/inteligencia/sucursales/A/salon").status_code == 200
    assert clientes["fin"].get("/cafeteria/inteligencia/sucursales/A/salon").status_code == 200


@pytest.mark.rf("RF-090")
def test_inteligencia_salon_kpis_y_export_tz_utc(clientes, monkeypatch):
    """Con TZ=UTC el período sigue anclado a America/Santiago."""
    monkeypatch.setenv("TZ", "UTC")
    ger = clientes["ger"]
    caja = clientes["caja"]

    # Liquidar una visita sintética directa en BD para tener muestra
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        ahora = datetime.now(ZONA)
        c.execute(
            "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, mesa_id, estado, total_clp, pagado_clp, "
            "abierta_por, abierta_en, liquidada_en, atendido_por, comensales, socio_fidelizacion_id) "
            "VALUES (%s, 'A', 'CTA-HIST-1', 'ordinaria', 'M1', 'liquidada', 6400, 6400, %s, %s, %s, %s, 2, 'SOC1') "
            "ON CONFLICT DO NOTHING",
            (
                EMP,
                clientes["ids"]["caja"],
                ahora - timedelta(hours=2),
                ahora - timedelta(hours=1),
                clientes["ids"]["caja"],
            ),
        )

    r = ger.get("/cafeteria/inteligencia/sucursales/A/salon")
    assert r.status_code == 200
    data = r.json()
    assert "kpis" in data and "por_zona" in data and "mapa_calor" in data
    assert "fidelizacion" in data and "insights" in data
    assert data["periodo"]["zona_horaria"] == "America/Santiago"
    assert data["kpis"]["muestra"]["n"] >= 1
    assert any(z["zona"] == "Salón ventanal" for z in data["por_zona"]) or data["por_zona"]

    csv = ger.get("/cafeteria/inteligencia/sucursales/A/salon/exportar.csv")
    assert csv.status_code == 200
    assert "text/csv" in csv.headers["content-type"]
    assert caja.get("/cafeteria/inteligencia/sucursales/A/salon/exportar.csv").status_code == 403


def test_derivar_estado_y_enmascarar():
    from servicio.cafeteria.salon_vivo import derivar_estado, enmascarar_telefono

    assert derivar_estado(False, None, None, []) == "libre"
    assert derivar_estado(True, None, None, []) == "por_limpiar"
    assert derivar_estado(False, "C1", None, []) == "esperando_atencion"
    assert derivar_estado(False, "C1", None, ["enviada"]) == "en_preparacion"
    assert derivar_estado(False, "C1", None, ["preparada"]) == "lista_retiro"
    assert derivar_estado(False, "C1", None, ["entregada", "entregada"]) == "servida"
    assert derivar_estado(False, "C1", "servida", ["enviada"]) == "servida"
    # El override no tapa un avance real de cocina.
    assert derivar_estado(False, "C1", "esperando_atencion", ["enviada"]) == "en_preparacion"
    assert derivar_estado(False, "C1", "en_preparacion", ["entregada"]) == "servida"
    assert derivar_estado(False, "C1", "servida", ["entregada"], cuenta_pedida_en="x") == "cuenta_pedida"
    assert derivar_estado(True, None, None, [], cuenta_pedida_en="x") == "por_limpiar"
    assert enmascarar_telefono("+56912345678") == "+569****5678"


@pytest.mark.rf("RF-090")
def test_club_por_celular_y_dashboard_sin_inyectar_socio(clientes):
    """Flujo real: socio por celular (endpoint …/cliente) → mesa Club → inteligencia cuenta visitas Club."""
    from servicio.cafeteria.fidelizacion_match import variantes_identificador_telefono

    caja, ger = clientes["caja"], clientes["ger"]
    base = "/cafeteria/sucursales/A/salon"
    telefono = "+56987654321"
    assert "+56987654321" in variantes_identificador_telefono(telefono)

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre, nivel, saldo_puntos) "
            "VALUES (%s, 'SOC-CEL', %s, 'Socio Celular', 'plata', 40) ON CONFLICT DO NOTHING",
            (EMP, telefono.lower()),
        )
        # Libera M1 si quedó ocupada por otra prueba del módulo.
        c.execute(
            "UPDATE cuentas SET estado = 'anulada' WHERE empresa_id = %s AND sucursal_id = 'A' "
            "AND mesa_id = 'M1' AND estado = 'abierta'",
            (EMP,),
        )

    abierta = caja.post(
        "/cafeteria/cuentas",
        json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "M1"},
        headers=_hdr(f"abrir-cel-{uuid.uuid4().hex}"),
    )
    assert abierta.status_code == 200, abierta.text
    cuenta_id = abierta.json()["cuenta_id"]

    # Sin vincular: Nuevo
    mesa = next(m for m in caja.get(base).json()["mesas"] if m["mesa_id"] == "M1")
    assert mesa["fidelizacion"]["tipo"] == "nuevo"

    # Vincula por celular (no por socio_id ni por SQL sobre la cuenta).
    club = caja.post(
        f"{base}/mesas/M1/cliente",
        json={"telefono": "987654321", "preferencias": "sin azúcar"},
        headers=_hdr(f"cli-cel-{uuid.uuid4().hex}"),
    )
    assert club.status_code == 200, club.text
    assert club.json()["socio_fidelizacion_id"] == "SOC-CEL"

    mesa = next(m for m in caja.get(base).json()["mesas"] if m["mesa_id"] == "M1")
    assert mesa["fidelizacion"]["tipo"] == "club"
    assert mesa["fidelizacion"]["club"]["nombre"] == "Socio Celular"
    assert mesa["fidelizacion"]["preferencias"] == "sin azúcar"

    # Búsqueda de socios (ficha lateral).
    bus = caja.get(base + "/socios", params={"q": "Socio Cel"})
    assert bus.status_code == 200
    assert any(s["socio_id"] == "SOC-CEL" for s in bus.json()["socios"])

    # Auto-match al «crear» pedido web (mismo punto que pedidos.py), no en GET /salon.
    from servicio.cafeteria.fidelizacion_match import vincular_cuenta_si_club

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, asientos) "
            "VALUES (%s, 'A', 'M2', 'Mesa 2', 200, 200, 80, 80, 2) ON CONFLICT DO NOTHING",
            (EMP,),
        )
    abierta2 = caja.post(
        "/cafeteria/cuentas",
        json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "M2"},
        headers=_hdr(f"abrir-m2-{uuid.uuid4().hex}"),
    )
    assert abierta2.status_code == 200
    cta2 = abierta2.json()["cuenta_id"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO pedidos_web_contacto (empresa_id, cuenta_id, token, telefono_e164, pago_confirmado, comanda_liberada) "
            "VALUES (%s, %s, %s, %s, true, true)",
            (EMP, cta2, f"tok-{uuid.uuid4().hex[:12]}", telefono),
        )
        assert c.execute(
            "SELECT socio_fidelizacion_id FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, cta2),
        ).fetchone()[0] is None
        assert vincular_cuenta_si_club(c, EMP, cta2, telefono) == "SOC-CEL"

    mesa2 = next(m for m in caja.get(base).json()["mesas"] if m["mesa_id"] == "M2")
    assert mesa2["fidelizacion"]["tipo"] == "club"
    assert mesa2["fidelizacion"]["club"]["nombre"] == "Socio Celular"

    # Liquida la visita vinculada por el endpoint (sin tocar socio_fidelizacion_id).
    ahora = datetime.now(ZONA)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET estado = 'liquidada', total_clp = 5000, pagado_clp = 5000, "
            "liquidada_en = %s WHERE empresa_id = %s AND id = %s AND socio_fidelizacion_id = 'SOC-CEL'",
            (ahora - timedelta(minutes=5), EMP, cuenta_id),
        )
        c.execute(
            "UPDATE cuentas SET estado = 'liquidada', total_clp = 3200, pagado_clp = 3200, "
            "liquidada_en = %s WHERE empresa_id = %s AND id = %s AND socio_fidelizacion_id = 'SOC-CEL'",
            (ahora - timedelta(minutes=2), EMP, cta2),
        )

    intel = ger.get("/cafeteria/inteligencia/sucursales/A/salon")
    assert intel.status_code == 200
    fid = intel.json()["fidelizacion"]
    assert fid["visitas_club"] >= 1
    assert fid["visitas_club"] > 0


@pytest.mark.rf("RF-090")
def test_desvincular_club_persiste_tras_get_y_no_muta_version(clientes):
    """Pedido web con celular Club → desvincular → GET /salon sigue «nuevo» y no toca version."""
    from servicio.cafeteria.fidelizacion_match import vincular_cuenta_si_club

    caja = clientes["caja"]
    base = "/cafeteria/sucursales/A/salon"
    telefono = "+56911112222"

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre, nivel, saldo_puntos) "
            "VALUES (%s, 'SOC-DESV', %s, 'Socio Desvincular', 'bronce', 10) ON CONFLICT DO NOTHING",
            (EMP, telefono.lower()),
        )
        c.execute(
            "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, asientos) "
            "VALUES (%s, 'A', 'M3', 'Mesa 3', 300, 200, 80, 80, 2) ON CONFLICT DO NOTHING",
            (EMP,),
        )
        c.execute(
            "UPDATE cuentas SET estado = 'anulada' WHERE empresa_id = %s AND sucursal_id = 'A' "
            "AND mesa_id = 'M3' AND estado = 'abierta'",
            (EMP,),
        )

    abierta = caja.post(
        "/cafeteria/cuentas",
        json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "M3"},
        headers=_hdr(f"abrir-desv-{uuid.uuid4().hex}"),
    )
    assert abierta.status_code == 200
    cuenta_id = abierta.json()["cuenta_id"]

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO pedidos_web_contacto (empresa_id, cuenta_id, token, telefono_e164, pago_confirmado, comanda_liberada) "
            "VALUES (%s, %s, %s, %s, true, true)",
            (EMP, cuenta_id, f"tok-desv-{uuid.uuid4().hex[:10]}", telefono),
        )
        assert vincular_cuenta_si_club(c, EMP, cuenta_id, telefono) == "SOC-DESV"

    mesa = next(m for m in caja.get(base).json()["mesas"] if m["mesa_id"] == "M3")
    assert mesa["fidelizacion"]["tipo"] == "club"

    desv = caja.post(
        f"{base}/mesas/M3/cliente",
        json={"socio_id": None},
        headers=_hdr(f"desv-{uuid.uuid4().hex}"),
    )
    assert desv.status_code == 200, desv.text
    assert desv.json()["socio_fidelizacion_id"] is None

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        version_antes = c.execute(
            "SELECT version, socio_fidelizacion_id FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, cuenta_id),
        ).fetchone()
        assert version_antes[1] is None
        # El desvínculo quedó auditado.
        ultimo = c.execute(
            "SELECT valor FROM mesa_sesion_eventos WHERE empresa_id = %s AND cuenta_id = %s AND tipo = 'cliente' "
            "ORDER BY creado_en DESC, id DESC LIMIT 1",
            (EMP, cuenta_id),
        ).fetchone()
        assert ultimo and ultimo[0] == "nuevo"

    # Varios GET: no re-vinculan ni incrementan version.
    for _ in range(3):
        mesa = next(m for m in caja.get(base).json()["mesas"] if m["mesa_id"] == "M3")
        assert mesa["fidelizacion"]["tipo"] == "nuevo"

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        version_despues = c.execute(
            "SELECT version, socio_fidelizacion_id FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, cuenta_id),
        ).fetchone()
        assert version_despues[0] == version_antes[0]
        assert version_despues[1] is None
        # El auto-match tampoco debe reaplicar tras el desvínculo.
        assert vincular_cuenta_si_club(c, EMP, cuenta_id, telefono) is None


@pytest.mark.rf("RF-090")
def test_salon_oculta_pii_cliente_a_bodega_y_produccion(clientes):
    """GET /salon: caja ve nombre/puntos; bodega y producción solo el distintivo operativo."""
    caja, bodega, prod = clientes["caja"], clientes["bodega"], clientes["prod"]
    base = "/cafeteria/sucursales/A/salon"

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET estado = 'anulada' WHERE empresa_id = %s AND sucursal_id = 'A' "
            "AND mesa_id = 'M1' AND estado = 'abierta'",
            (EMP,),
        )

    abierta = caja.post(
        "/cafeteria/cuentas",
        json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "M1"},
        headers=_hdr(f"abrir-pii-{uuid.uuid4().hex}"),
    )
    assert abierta.status_code == 200
    assert caja.post(
        f"{base}/mesas/M1/cliente",
        json={"socio_id": "SOC1", "preferencias": "privado"},
        headers=_hdr(f"cli-pii-{uuid.uuid4().hex}"),
    ).status_code == 200

    vista_caja = next(m for m in caja.get(base).json()["mesas"] if m["mesa_id"] == "M1")
    assert vista_caja["fidelizacion"]["tipo"] == "club"
    assert vista_caja["fidelizacion"]["club"]["nombre"] == "Dalal"
    assert "saldo_puntos" in vista_caja["fidelizacion"]["club"]
    assert vista_caja["fidelizacion"]["preferencias"] == "privado"

    for cli in (bodega, prod):
        r = cli.get(base)
        assert r.status_code == 200
        mesa = next(m for m in r.json()["mesas"] if m["mesa_id"] == "M1")
        assert mesa["fidelizacion"]["tipo"] == "club"
        assert mesa["fidelizacion"].get("preferencias") is None
        assert mesa["fidelizacion"].get("telefono_enmascarado") is None
        club = mesa["fidelizacion"].get("club") or {}
        assert club.get("es_club") is True
        assert "nombre" not in club
        assert "identificador" not in club
        assert "saldo_puntos" not in club


@pytest.mark.rf("RF-090")
def test_ciclo_mesa_cuenta_pedida_traslado_union_y_export(clientes):
    caja, ger = clientes["caja"], clientes["ger"]
    base = "/cafeteria/sucursales/A/salon"
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        for mid, nom, x in (("M4", "Mesa 4", 400), ("M5", "Mesa 5", 480), ("M6", "Mesa 6", 560)):
            c.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, asientos) "
                "VALUES (%s, 'A', %s, %s, %s, 200, 80, 80, 2) ON CONFLICT DO NOTHING",
                (EMP, mid, nom, x),
            )
        c.execute(
            "UPDATE cuentas SET estado = 'anulada' WHERE empresa_id = %s AND sucursal_id = 'A' "
            "AND mesa_id IN ('M4', 'M5', 'M6') AND estado = 'abierta'",
            (EMP,),
        )

    a4 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "M4"},
                   headers=_hdr(f"a4-{uuid.uuid4().hex}"))
    a5 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "M5"},
                   headers=_hdr(f"a5-{uuid.uuid4().hex}"))
    assert a4.status_code == 200 and a5.status_code == 200
    dup = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "M4"},
                    headers=_hdr(f"dup-{uuid.uuid4().hex}"))
    assert dup.status_code == 409

    pedida = caja.post(f"{base}/mesas/M4/cuenta-pedida", headers=_hdr(f"ped-{uuid.uuid4().hex}"))
    assert pedida.status_code == 200, pedida.text
    mesa = next(m for m in caja.get(base).json()["mesas"] if m["mesa_id"] == "M4")
    assert mesa["estado_operativo"] == "cuenta_pedida"

    tras = caja.post(f"{base}/mesas/M4/trasladar", json={"mesa_destino_id": "M6"},
                     headers=_hdr(f"tr-{uuid.uuid4().hex}"))
    assert tras.status_code == 200, tras.text
    vivo = {m["mesa_id"]: m for m in caja.get(base).json()["mesas"]}
    assert vivo["M4"]["cuenta_id"] is None
    assert vivo["M4"]["estado_operativo"] == "por_limpiar"
    assert vivo["M6"]["cuenta_id"] == a4.json()["cuenta_id"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT por_limpiar FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A' AND id = 'M4'",
            (EMP,),
        ).fetchone()[0] is True

    caja.post("/cafeteria/cuentas/" + a5.json()["cuenta_id"] + "/lineas",
              json={"items": [{"producto_id": "latte", "cantidad": 1}]},
              headers=_hdr(f"lin-{uuid.uuid4().hex}"))
    union = caja.post(f"{base}/mesas/unir-cuentas",
                      json={"mesa_ids": ["M5", "M6"], "mesa_destino_id": "M6"},
                      headers=_hdr(f"un-{uuid.uuid4().hex}"))
    assert union.status_code == 200, union.text
    assert union.json()["total_clp"] >= 3200
    vivo = {m["mesa_id"]: m for m in caja.get(base).json()["mesas"]}
    assert vivo["M5"]["cuenta_id"] is None
    assert vivo["M5"]["estado_operativo"] == "por_limpiar"
    assert vivo["M6"]["cuenta_id"] == a4.json()["cuenta_id"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT por_limpiar FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A' AND id = 'M5'",
            (EMP,),
        ).fetchone()[0] is True

    params = caja.get(base + "/parametros")
    assert params.status_code == 200
    assert params.json()["permanencia_ambar_min"] == 45
    assert ger.put(base + "/parametros", json={"cocina_min": 20},
                   headers=_hdr(f"par-{uuid.uuid4().hex}")).status_code == 200
    assert caja.get(base + "/parametros").json()["cocina_min"] == 20
    # HH:MM inválido → 422
    mal = ger.put(
        base + "/parametros",
        json={"horarios": [
            {"apertura": "aa:bb", "cierre": "22:00", "cerrado": False} for _ in range(7)
        ]},
        headers=_hdr(f"par-bad-{uuid.uuid4().hex}"),
    )
    assert mal.status_code == 422, mal.text

    intel = ger.get("/cafeteria/inteligencia/sucursales/A/salon")
    assert intel.status_code == 200
    kpis = intel.json()["kpis"]
    assert "revpash_clp" in kpis and "cobertura_comensales_pct" in kpis
    assert "mesa" in intel.json()["fidelizacion"]["canales"]
    csv = ger.get("/cafeteria/inteligencia/sucursales/A/salon/exportar-visitas.csv")
    assert csv.status_code == 200 and "text/csv" in csv.headers["content-type"]
    js = ger.get("/cafeteria/inteligencia/sucursales/A/salon/exportar-visitas.json")
    assert js.status_code == 200
    assert "visitas" in js.json() and "lineas" in js.json()
    ficha = caja.get(base + "/socios/SOC1")
    assert ficha.status_code == 200
    assert "saldo_puntos" in ficha.json() and "productos_favoritos" in ficha.json()


def test_migracion_0150_se_revierte_y_se_vuelve_a_aplicar():
    from pathlib import Path

    from servicio.migracion import DIRECTORIO_MIGRACIONES, aplicar_migraciones

    nombre = f"fadwa_rev50_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre)) as cx:
            # 0155 crea vistas sobre mesa_sesion_eventos: hay que revertirla antes que 0150.
            cx.execute(
                (Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0155_salon_ciclo_analitica.sql").read_text(encoding="utf-8")
            )
            cx.execute(
                (Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0150_salon_operacion_en_vivo.sql").read_text(encoding="utf-8")
            )
            cx.commit()
            assert cx.execute("SELECT to_regclass('mesa_sesion_eventos')").fetchone()[0] is None
            assert cx.execute(
                "SELECT 1 FROM information_schema.columns WHERE table_name = 'cuentas' AND column_name = 'atendido_por'"
            ).fetchone() is None
        assert aplicar_migraciones(_url(nombre)) == [
            "0150_salon_operacion_en_vivo",
            "0155_salon_ciclo_analitica",
        ]
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_migracion_0155_vistas_y_reversion():
    from pathlib import Path

    from servicio.migracion import DIRECTORIO_MIGRACIONES, aplicar_migraciones

    nombre = f"fadwa_rev55_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre)) as cx:
            assert cx.execute("SELECT to_regclass('salon_parametros')").fetchone()[0] == "salon_parametros"
            assert cx.execute("SELECT to_regclass('v_ds_visita_salon')").fetchone()[0] == "v_ds_visita_salon"
            assert cx.execute("SELECT to_regclass('v_ds_linea_venta')").fetchone()[0] == "v_ds_linea_venta"
            assert cx.execute("SELECT to_regclass('v_ds_eventos_mesa')").fetchone()[0] == "v_ds_eventos_mesa"
            assert cx.execute(
                "SELECT 1 FROM pg_indexes WHERE indexname = 'cuentas_una_abierta_por_mesa'"
            ).fetchone()
            # Consulta mínima de las vistas (vacías, sin error de columnas).
            assert cx.execute("SELECT count(*) FROM v_ds_visita_salon").fetchone()[0] == 0
            assert cx.execute("SELECT count(*) FROM v_ds_linea_venta").fetchone()[0] == 0
            assert cx.execute("SELECT count(*) FROM v_ds_eventos_mesa").fetchone()[0] == 0
            cx.execute(
                (Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0155_salon_ciclo_analitica.sql").read_text(
                    encoding="utf-8"
                )
            )
            cx.commit()
            assert cx.execute("SELECT to_regclass('salon_parametros')").fetchone()[0] is None
            assert cx.execute("SELECT to_regclass('v_ds_visita_salon')").fetchone()[0] is None
            assert cx.execute(
                "SELECT 1 FROM information_schema.columns WHERE table_name = 'cuentas' AND column_name = 'canal_servicio'"
            ).fetchone() is None
        assert aplicar_migraciones(_url(nombre)) == ["0155_salon_ciclo_analitica"]
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def _asegurar_mesas(clientes, *mesas):
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        for i, mid in enumerate(mesas):
            c.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, ancho_cm, alto_cm, asientos) "
                "VALUES (%s, 'A', %s, %s, %s, 300, 80, 80, 2) ON CONFLICT DO NOTHING",
                (EMP, mid, f"Mesa {mid}", 100 + i * 80),
            )
            c.execute(
                "UPDATE cuentas SET estado = 'anulada' WHERE empresa_id = %s AND sucursal_id = 'A' "
                "AND mesa_id = %s AND estado = 'abierta'",
                (EMP, mid),
            )
            c.execute(
                "UPDATE mesas SET por_limpiar = false WHERE empresa_id = %s AND sucursal_id = 'A' AND id = %s",
                (EMP, mid),
            )


def test_unir_rechaza_pedido_web_pendiente_y_sigue_pagado(clientes):
    """QR pendiente de pago → 409; QR ya pagado → unión ok y ver() sigue el consumo."""
    from servicio.public.pedidos import PedidosPublicos

    caja = clientes["caja"]
    base = "/cafeteria/sucursales/A/salon"
    _asegurar_mesas(clientes, "MW1", "MW2", "MW3", "MW4")

    # --- Caso 1: pendiente de pago → 409 ---
    a1 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MW1"},
                   headers=_hdr(f"w1-{uuid.uuid4().hex}"))
    a2 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MW2"},
                   headers=_hdr(f"w2-{uuid.uuid4().hex}"))
    assert a1.status_code == 200 and a2.status_code == 200
    cta_pend = a1.json()["cuenta_id"]
    tok_pend = f"tok-pend-{uuid.uuid4().hex[:10]}"
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET canal_servicio = 'web_mesa' WHERE empresa_id = %s AND id = %s",
            (EMP, cta_pend),
        )
        c.execute(
            "INSERT INTO pedidos_web_contacto "
            "(empresa_id, cuenta_id, token, telefono_e164, pago_confirmado, comanda_liberada) "
            "VALUES (%s, %s, %s, '+56987654321', false, false)",
            (EMP, cta_pend, tok_pend),
        )
    rech = caja.post(
        f"{base}/mesas/unir-cuentas",
        json={"mesa_ids": ["MW1", "MW2"], "mesa_destino_id": "MW2"},
        headers=_hdr(f"un-pend-{uuid.uuid4().hex}"),
    )
    assert rech.status_code == 409, rech.text
    assert "pendiente de pago" in (rech.json().get("detail") or {}).get("detalle", "").lower()

    # --- Caso 2: ya pagado → unión + seguimiento intacto ---
    a3 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MW3"},
                   headers=_hdr(f"w3-{uuid.uuid4().hex}"))
    a4 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MW4"},
                   headers=_hdr(f"w4-{uuid.uuid4().hex}"))
    assert a3.status_code == 200 and a4.status_code == 200
    cta_pag = a3.json()["cuenta_id"]
    dest = a4.json()["cuenta_id"]
    tok_pag = f"tok-pag-{uuid.uuid4().hex[:10]}"
    caja.post(
        f"/cafeteria/cuentas/{cta_pag}/lineas",
        json={"items": [{"producto_id": "latte", "cantidad": 1}]},
        headers=_hdr(f"lin-w-{uuid.uuid4().hex}"),
    )
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET canal_servicio = 'web_mesa' WHERE empresa_id = %s AND id = %s",
            (EMP, cta_pag),
        )
        c.execute(
            "INSERT INTO pedidos_publicos "
            "(empresa_id, token, sucursal_id, cuenta_id, catalogo_revision, codigo_retiro) "
            "VALUES (%s, %s, 'A', %s, 1, 'AB2CD')",
            (EMP, tok_pag, cta_pag),
        )
        c.execute(
            "INSERT INTO pedidos_web_contacto "
            "(empresa_id, cuenta_id, token, telefono_e164, pago_confirmado, comanda_liberada) "
            "VALUES (%s, %s, %s, '+56987654322', true, true)",
            (EMP, cta_pag, tok_pag),
        )
    ok = caja.post(
        f"{base}/mesas/unir-cuentas",
        json={"mesa_ids": ["MW3", "MW4"], "mesa_destino_id": "MW4"},
        headers=_hdr(f"un-pag-{uuid.uuid4().hex}"),
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["cuenta_id"] == dest
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT cuenta_unida_en_id FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, cta_pag),
        ).fetchone()[0] == dest
        assert c.execute(
            "SELECT por_limpiar FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A' AND id = 'MW3'",
            (EMP,),
        ).fetchone()[0] is True
        vista = PedidosPublicos(c).ver(EMP, tok_pag)
    assert vista["items"], vista
    assert any(i["id"] == "latte" for i in vista["items"])
    assert vista["status"] != "cancelado"


def test_unir_rechaza_canje_origen_y_socios_distintos(clientes):
    """Canje en origen o dos socios distintos → 409 legible."""
    caja = clientes["caja"]
    base = "/cafeteria/sucursales/A/salon"
    _asegurar_mesas(clientes, "MF1", "MF2", "MF3", "MF4")

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre, nivel, saldo_puntos) "
            "VALUES (%s, 'SOC-U1', 'u1@fadwa.cl', 'Socio U1', 'oro', 500), "
            "(%s, 'SOC-U2', 'u2@fadwa.cl', 'Socio U2', 'plata', 500) ON CONFLICT DO NOTHING",
            (EMP, EMP),
        )

    # Canje en origen
    o1 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MF1"},
                   headers=_hdr(f"f1-{uuid.uuid4().hex}"))
    d1 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MF2"},
                   headers=_hdr(f"f2-{uuid.uuid4().hex}"))
    assert o1.status_code == 200 and d1.status_code == 200
    cta_o = o1.json()["cuenta_id"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET descuento_fidelizacion_clp = 1000, total_clp = greatest(total_clp, 1000), "
            "socio_fidelizacion_id = 'SOC-U1' WHERE empresa_id = %s AND id = %s",
            (EMP, cta_o),
        )
        c.execute(
            "INSERT INTO fidelizacion_movimientos "
            "(empresa_id, id, socio_id, tipo, puntos, referencia_venta, motivo, actor) "
            "VALUES (%s, %s, 'SOC-U1', 'canje', -200, %s, 'canje test', 'test')",
            (EMP, f"FMO-{uuid.uuid4().hex[:12]}", f"{cta_o}:pesos"),
        )
    canje_rech = caja.post(
        f"{base}/mesas/unir-cuentas",
        json={"mesa_ids": ["MF1", "MF2"], "mesa_destino_id": "MF2"},
        headers=_hdr(f"un-canje-{uuid.uuid4().hex}"),
    )
    assert canje_rech.status_code == 409, canje_rech.text
    assert "canje" in (canje_rech.json().get("detail") or {}).get("detalle", "").lower()

    # Socios distintos
    o2 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MF3"},
                   headers=_hdr(f"f3-{uuid.uuid4().hex}"))
    d2 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MF4"},
                   headers=_hdr(f"f4-{uuid.uuid4().hex}"))
    assert o2.status_code == 200 and d2.status_code == 200
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET socio_fidelizacion_id = 'SOC-U1' WHERE empresa_id = %s AND id = %s",
            (EMP, o2.json()["cuenta_id"]),
        )
        c.execute(
            "UPDATE cuentas SET socio_fidelizacion_id = 'SOC-U2' WHERE empresa_id = %s AND id = %s",
            (EMP, d2.json()["cuenta_id"]),
        )
    socio_rech = caja.post(
        f"{base}/mesas/unir-cuentas",
        json={"mesa_ids": ["MF3", "MF4"], "mesa_destino_id": "MF4"},
        headers=_hdr(f"un-soc-{uuid.uuid4().hex}"),
    )
    assert socio_rech.status_code == 409, socio_rech.text
    assert "socios distintos" in (socio_rech.json().get("detail") or {}).get("detalle", "").lower()


def test_unir_rechaza_destino_sin_socio_y_origenes_con_socios_distintos(clientes):
    """Destino sin socio + dos orígenes con socios distintos → 409 (no descarta al segundo)."""
    caja = clientes["caja"]
    base = "/cafeteria/sucursales/A/salon"
    _asegurar_mesas(clientes, "MS1", "MS2", "MS3")
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre, nivel, saldo_puntos) "
            "VALUES (%s, 'SOC-D1', 'd1@fadwa.cl', 'Socio D1', 'oro', 10), "
            "(%s, 'SOC-D2', 'd2@fadwa.cl', 'Socio D2', 'plata', 10) ON CONFLICT DO NOTHING",
            (EMP, EMP),
        )
    dest = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MS1"},
                     headers=_hdr(f"sd-{uuid.uuid4().hex}"))
    o1 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MS2"},
                   headers=_hdr(f"so1-{uuid.uuid4().hex}"))
    o2 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MS3"},
                   headers=_hdr(f"so2-{uuid.uuid4().hex}"))
    assert dest.status_code == 200 and o1.status_code == 200 and o2.status_code == 200
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET socio_fidelizacion_id = NULL WHERE empresa_id = %s AND id = %s",
            (EMP, dest.json()["cuenta_id"]),
        )
        c.execute(
            "UPDATE cuentas SET socio_fidelizacion_id = 'SOC-D1' WHERE empresa_id = %s AND id = %s",
            (EMP, o1.json()["cuenta_id"]),
        )
        c.execute(
            "UPDATE cuentas SET socio_fidelizacion_id = 'SOC-D2' WHERE empresa_id = %s AND id = %s",
            (EMP, o2.json()["cuenta_id"]),
        )
    rech = caja.post(
        f"{base}/mesas/unir-cuentas",
        json={"mesa_ids": ["MS1", "MS2", "MS3"], "mesa_destino_id": "MS1"},
        headers=_hdr(f"un-ds-{uuid.uuid4().hex}"),
    )
    assert rech.status_code == 409, rech.text
    assert "socios distintos" in (rech.json().get("detail") or {}).get("detalle", "").lower()
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        socios = [
            r[0]
            for r in c.execute(
                "SELECT socio_fidelizacion_id FROM cuentas WHERE empresa_id = %s AND id = ANY(%s) AND estado = 'abierta'",
                (EMP, [dest.json()["cuenta_id"], o1.json()["cuenta_id"], o2.json()["cuenta_id"]]),
            ).fetchall()
        ]
    assert set(socios) == {None, "SOC-D1", "SOC-D2"}


def test_liberacion_tras_traslado_no_hereda_cierre_anterior(clientes):
    """Origen por_limpiar por traslado: al marcar limpia, liberacion no toma un cierre previo."""
    caja = clientes["caja"]
    base = "/cafeteria/sucursales/A/salon"
    _asegurar_mesas(clientes, "LT1", "LT2")

    # Visita anterior en LT1: liquidar y marcar limpia.
    previa = caja.post(
        "/cafeteria/cuentas",
        json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "LT1"},
        headers=_hdr(f"lt-prev-{uuid.uuid4().hex}"),
    )
    assert previa.status_code == 200
    cta_prev = previa.json()["cuenta_id"]
    assert caja.post(
        f"/cafeteria/cuentas/{cta_prev}/lineas",
        json={"items": [{"producto_id": "latte", "cantidad": 1}]},
        headers=_hdr(f"lt-lin-{uuid.uuid4().hex}"),
    ).status_code == 200
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        total = int(c.execute(
            "SELECT total_clp FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, cta_prev),
        ).fetchone()[0])
    pago = caja.post(
        f"/cafeteria/cuentas/{cta_prev}/pagos",
        json={"medio": "efectivo", "monto_clp": total, "referencia_externa": f"EF-LT-{uuid.uuid4().hex[:6]}"},
        headers=_hdr(f"lt-pag-{uuid.uuid4().hex}"),
    )
    assert pago.status_code == 200 and pago.json().get("liquidada") is True
    assert caja.post(
        f"{base}/mesas/LT1/estado", json={"estado": "libre"},
        headers=_hdr(f"lt-lib-{uuid.uuid4().hex}"),
    ).status_code == 200

    # Nueva visita en LT1, traslado a LT2: origen queda por_limpiar sin cierre propio.
    abierta = caja.post(
        "/cafeteria/cuentas",
        json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "LT1"},
        headers=_hdr(f"lt-new-{uuid.uuid4().hex}"),
    )
    assert abierta.status_code == 200
    cta_nueva = abierta.json()["cuenta_id"]
    tras = caja.post(
        f"{base}/mesas/LT1/trasladar", json={"mesa_destino_id": "LT2"},
        headers=_hdr(f"lt-tr-{uuid.uuid4().hex}"),
    )
    assert tras.status_code == 200, tras.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT por_limpiar FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A' AND id = 'LT1'",
            (EMP,),
        ).fetchone()[0] is True
    limpia = caja.post(
        f"{base}/mesas/LT1/estado", json={"estado": "libre"},
        headers=_hdr(f"lt-limpia-{uuid.uuid4().hex}"),
    )
    assert limpia.status_code == 200, limpia.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        ev = c.execute(
            "SELECT cuenta_id FROM mesa_sesion_eventos "
            "WHERE empresa_id = %s AND mesa_id = 'LT1' AND tipo = 'liberacion' "
            "ORDER BY creado_en DESC, id DESC LIMIT 1",
            (EMP,),
        ).fetchone()
        assert ev is not None
        assert ev[0] is None
        # La visita anterior conserva su propia liberación; no se pisa con esta.
        prev_lib = c.execute(
            "SELECT cuenta_id FROM mesa_sesion_eventos "
            "WHERE empresa_id = %s AND mesa_id = 'LT1' AND tipo = 'liberacion' AND cuenta_id = %s",
            (EMP, cta_prev),
        ).fetchone()
        assert prev_lib is not None
        # La cuenta trasladada sigue abierta en el destino.
        assert c.execute(
            "SELECT mesa_id, estado FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, cta_nueva),
        ).fetchone() == ("LT2", "abierta")


def test_revertir_pago_tras_unir_cuentas_sin_canje_origen(clientes):
    """Unión limpia + pago + reversa reabre la cuenta destino (regresión)."""
    caja = clientes["caja"]
    base = "/cafeteria/sucursales/A/salon"
    _asegurar_mesas(clientes, "MR1", "MR2")

    a1 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MR1"},
                   headers=_hdr(f"r1-{uuid.uuid4().hex}"))
    a2 = caja.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "MR2"},
                   headers=_hdr(f"r2-{uuid.uuid4().hex}"))
    assert a1.status_code == 200 and a2.status_code == 200
    dest = a2.json()["cuenta_id"]
    for cta in (a1.json()["cuenta_id"], dest):
        assert caja.post(
            f"/cafeteria/cuentas/{cta}/lineas",
            json={"items": [{"producto_id": "latte", "cantidad": 1}]},
            headers=_hdr(f"lin-r-{uuid.uuid4().hex}"),
        ).status_code == 200
    union = caja.post(
        f"{base}/mesas/unir-cuentas",
        json={"mesa_ids": ["MR1", "MR2"], "mesa_destino_id": "MR2"},
        headers=_hdr(f"un-r-{uuid.uuid4().hex}"),
    )
    assert union.status_code == 200, union.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        total = int(c.execute(
            "SELECT total_clp FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, dest),
        ).fetchone()[0])
    pago = caja.post(
        f"/cafeteria/cuentas/{dest}/pagos",
        json={"medio": "efectivo", "monto_clp": total, "referencia_externa": f"EF-R-{uuid.uuid4().hex[:6]}"},
        headers=_hdr(f"pag-r-{uuid.uuid4().hex}"),
    )
    assert pago.status_code == 200 and pago.json().get("liquidada") is True
    pago_id = pago.json()["pago_id"]
    from servicio.cafeteria.operacion import Nucleo
    from servicio.core.permisos import cargar_actor

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        # Reversa exige rol con permiso (caja no); se prueba el núcleo tras la unión.
        actor = cargar_actor(c, clientes["ids"]["fin"])
        rev = Nucleo(c).revertir_pago(
            actor, EMP, pago_id, "regresión unión de cuentas", clave=f"rev-r-{uuid.uuid4().hex}",
        )
        assert rev.get("repetida") is False
        estado, pagado = c.execute(
            "SELECT estado, pagado_clp FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, dest),
        ).fetchone()
    assert estado == "abierta"
    assert int(pagado) == 0


def test_liberacion_puebla_vista_y_evento(clientes):
    """Liquidar + marcar limpia registra liberacion y llena liberacion_en / permanencia."""
    caja = clientes["caja"]
    base = "/cafeteria/sucursales/A/salon"
    _asegurar_mesas(clientes, "ML1")

    abierta = caja.post(
        "/cafeteria/cuentas",
        json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": "ML1"},
        headers=_hdr(f"lib-{uuid.uuid4().hex}"),
    )
    assert abierta.status_code == 200
    cuenta = abierta.json()["cuenta_id"]
    lin = caja.post(
        f"/cafeteria/cuentas/{cuenta}/lineas",
        json={"items": [{"producto_id": "latte", "cantidad": 1}]},
        headers=_hdr(f"lin-lib-{uuid.uuid4().hex}"),
    )
    assert lin.status_code == 200, lin.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        total = int(c.execute(
            "SELECT total_clp FROM cuentas WHERE empresa_id = %s AND id = %s",
            (EMP, cuenta),
        ).fetchone()[0])
    pago = caja.post(
        f"/cafeteria/cuentas/{cuenta}/pagos",
        json={"medio": "efectivo", "monto_clp": total, "referencia_externa": f"EF-{uuid.uuid4().hex[:8]}"},
        headers=_hdr(f"pag-lib-{uuid.uuid4().hex}"),
    )
    assert pago.status_code == 200, pago.text
    assert pago.json().get("liquidada") is True

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT por_limpiar FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A' AND id = 'ML1'",
            (EMP,),
        ).fetchone()[0] is True

    limpia = caja.post(
        f"{base}/mesas/ML1/estado",
        json={"estado": "libre"},
        headers=_hdr(f"est-lib-{uuid.uuid4().hex}"),
    )
    assert limpia.status_code == 200, limpia.text

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        ev = c.execute(
            "SELECT tipo, cuenta_id FROM mesa_sesion_eventos "
            "WHERE empresa_id = %s AND mesa_id = 'ML1' AND tipo = 'liberacion' "
            "ORDER BY creado_en DESC LIMIT 1",
            (EMP,),
        ).fetchone()
        assert ev is not None
        assert ev[0] == "liberacion"
        assert ev[1] == cuenta
        fila = c.execute(
            "SELECT liberacion_en, permanencia_hasta_liberacion_min "
            "FROM v_ds_visita_salon WHERE empresa_id = %s AND cuenta_id = %s",
            (EMP, cuenta),
        ).fetchone()
        assert fila is not None
        assert fila[0] is not None
        assert fila[1] is not None and float(fila[1]) >= 0
