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


def test_migracion_0150_se_revierte_y_se_vuelve_a_aplicar():
    from pathlib import Path

    from servicio.migracion import DIRECTORIO_MIGRACIONES, aplicar_migraciones

    nombre = f"fadwa_rev50_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre)) as cx:
            cx.execute(
                (Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0150_salon_operacion_en_vivo.sql").read_text(encoding="utf-8")
            )
            cx.commit()
            assert cx.execute("SELECT to_regclass('mesa_sesion_eventos')").fetchone()[0] is None
            assert cx.execute(
                "SELECT 1 FROM information_schema.columns WHERE table_name = 'cuentas' AND column_name = 'atendido_por'"
            ).fetchone() is None
        assert aplicar_migraciones(_url(nombre)) == ["0150_salon_operacion_en_vivo"]
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')
