"""Identidad Club sobre fidelizacion_socios, lotes FIFO, canje/reversa y migración 0152.

Flujo E2E: alta por +56 9 / RUN → vincular → cobrar → puntos+lote → canje → reversa compensatoria.
Verifica módulo 11, consentimiento WhatsApp, 0152 sin tablas clientes/recompensas/… y portal Mis puntos.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import psycopg
import pytest

from servicio import fidelizacion as fid_reglas
from servicio.cafeteria.clientes import Clientes, MIN_PUNTOS_CANJE_PESOS, PESOS_POR_PUNTO
from servicio.cafeteria.fidelizacion_ledger import FidelizacionLedger
from servicio.cafeteria.operacion import Nucleo, TransicionInvalida
from servicio.cafeteria.run_cl import digito_verificador, es_run_valido, normalizar_run
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, _url, actor, c, k, sucursal, url,
)
from servicio.core.permisos import Denegado
from servicio.migracion import aplicar_migraciones, DIRECTORIO_MIGRACIONES

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]


def _publicar_reglas(c, empresa_id: str, actor_id: str = "u-admin") -> dict:
    with c.transaction():
        fid_reglas.obtener_borrador(c, empresa_id, actor_id)
        publicada = fid_reglas.publicar(c, empresa_id, actor_id, nota="prueba integral")
    return publicada.reglas


def _asegurar_producto(n: Nucleo, ger, suc: str, precio: int = 5000) -> str:
    pid = f"cafe-{k()[:8]}"
    n.c.execute(
        "INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) "
        "VALUES (%s, %s, %s, 'g', 30) ON CONFLICT DO NOTHING",
        (EMP, f"ins-{pid}", "Café molido"),
    )
    n.publicar_producto(ger, EMP, pid, f"Café {pid}", precio, "barra", {f"ins-{pid}": 18}, [suc])
    return pid


def _producto_y_cuenta(n: Nucleo, adm, ger, suc: str, precio: int = 5000) -> tuple[str, str]:
    pid = _asegurar_producto(n, ger, suc, precio)
    cuenta = n.abrir_cuenta(adm, EMP, suc, "ordinaria", clave=k())["cuenta_id"]
    n.agregar_lineas(adm, EMP, cuenta, [{"producto_id": pid, "cantidad": 1}], clave=k())
    return cuenta, pid


def test_run_modulo_11_validador():
    assert digito_verificador("12345678") == "5"
    assert normalizar_run("12.345.678-5") == "12345678-5"
    assert es_run_valido("12345678-5")
    assert not es_run_valido("12345678-9")
    with pytest.raises(TransicionInvalida):
        normalizar_run("12.345.678-9")


@pytest.mark.rf("RF-051")
def test_alta_rapida_vinculo_cobro_acumulacion_canje_y_reversa(c, sucursal):  # noqa: F811
    adm, ger, caja = actor(c, "u-admin"), actor(c, "u-ger"), actor(c, "u-caja")
    n, cli, fl = Nucleo(c), Clientes(c), FidelizacionLedger(c)
    reglas = _publicar_reglas(c, EMP)
    telefono = f"+5691{uuid.uuid4().int % 10_000_000:07d}"
    ficha = cli.alta_rapida(
        caja, EMP, "Camila Test", telefono=telefono, consentimiento_whatsapp=False,
        inscribir_club=True, clave=k(), sucursal_id=sucursal,
    )
    assert ficha["cliente_id"] and ficha["club"] and ficha["club"]["socio_id"]
    assert ficha["cliente_id"] == ficha["club"]["socio_id"]
    assert ficha["consentimiento_whatsapp"] is False
    assert ficha["codigo_socio"]
    socio_id = ficha["club"]["socio_id"]
    saldo_inicial = int(ficha["club"]["saldo_puntos"])

    cuenta, _ = _producto_y_cuenta(n, adm, ger, sucursal, precio=5000)
    vin = cli.vincular_cuenta(caja, EMP, cuenta, cliente_id=ficha["cliente_id"], clave=k())
    assert vin["socio_fidelizacion_id"] == socio_id
    assert vin["cliente_unificado_id"] == ficha["cliente_id"]
    det = n.ver_cuenta(caja, EMP, cuenta)
    assert det["club"]["socio_id"] == socio_id
    assert det["catalogo_fidelizacion"]

    total = det["total_clp"]
    nivel = det["club"]["nivel"] or "bronce"
    esperado = fid_reglas.calcular_puntos_compra(reglas, total, nivel, datetime.now(timezone.utc))
    pago = n.registrar_pago(caja, EMP, cuenta, "efectivo", total, f"EF-{k()}", clave=k())
    assert pago["liquidada"] is True
    assert "fidelizacion" in pago
    assert pago["fidelizacion"]["puntos_ganados"] == esperado["puntos"]
    assert pago["fidelizacion"]["saldo_puntos"] == saldo_inicial + esperado["puntos"]
    # Lote FIFO creado.
    lote = c.execute(
        "SELECT puntos_iniciales, puntos_disponibles FROM fidelizacion_lotes_puntos "
        "WHERE empresa_id = %s AND socio_id = %s AND referencia_venta = %s",
        (EMP, socio_id, cuenta),
    ).fetchone()
    assert lote and int(lote[0]) == esperado["puntos"] and int(lote[1]) == esperado["puntos"]

    otra = fl.acumular_por_liquidacion(adm, EMP, socio_id, total, cuenta)
    assert otra["repetido"] is True

    beneficio = next(r for r in reglas["catalogo"] if r.get("activa", True))
    pts_canje = int(beneficio["puntos"])
    if pago["fidelizacion"]["saldo_puntos"] < pts_canje:
        fl.acumular(adm, EMP, socio_id, pts_canje, f"BOOST-{k()}", clave=k())
    cuenta2, _ = _producto_y_cuenta(n, adm, ger, sucursal, precio=25_000)
    cli.vincular_cuenta(caja, EMP, cuenta2, socio_id=socio_id, clave=k())
    canje = n.canjear_fidelizacion_cuenta(caja, EMP, cuenta2, beneficio["codigo"], clave=k())
    assert canje["repetido"] is False
    assert canje["descuento_clp"] > 0
    canje2 = n.canjear_fidelizacion_cuenta(caja, EMP, cuenta2, beneficio["codigo"], clave=k())
    assert canje2["repetido"] is True

    saldo_antes = n.ver_cuenta(caja, EMP, cuenta2)["saldo_clp"]
    assert saldo_antes > 0
    pago2 = n.registrar_pago(caja, EMP, cuenta2, "efectivo", saldo_antes, f"EF-{k()}", clave=k())
    assert pago2["liquidada"] is True

    pagos = n.detalle_cuenta(adm, EMP, cuenta2)["pagos"]
    pago_id = next(p["pago_id"] for p in pagos if p["estado"] == "confirmado" and not p["revertido"])
    saldo_socio_antes = c.execute(
        "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
        (EMP, socio_id),
    ).fetchone()[0]
    rev = n.revertir_pago(adm, EMP, pago_id, "Anulación de venta de prueba integral", clave=k())
    assert rev["repetida"] is False
    assert "fidelizacion" in rev
    # Movimiento compensatorio (nunca DELETE).
    assert c.execute(
        "SELECT 1 FROM fidelizacion_movimientos WHERE empresa_id = %s AND tipo = 'reversa' "
        "AND referencia_venta = %s",
        (EMP, cuenta2),
    ).fetchone()
    rev2 = fl.revertir_por_referencia(adm, EMP, cuenta2, "Anulación de venta de prueba integral")
    assert rev2["repetido"] is True
    assert saldo_socio_antes is not None


@pytest.mark.rf("RF-051")
def test_lotes_fifo_vencimiento_y_canje_pesos(c, sucursal):  # noqa: F811
    adm, ger, caja = actor(c, "u-admin"), actor(c, "u-ger"), actor(c, "u-caja")
    n, cli, fl = Nucleo(c), Clientes(c), FidelizacionLedger(c)
    _publicar_reglas(c, EMP)
    tel = f"+5694{uuid.uuid4().int % 10_000_000:07d}"
    ficha = cli.alta_rapida(caja, EMP, "FIFO Test", telefono=tel, clave=k(), sucursal_id=sucursal)
    sid = ficha["cliente_id"]
    fl.acumular(adm, EMP, sid, 150, f"L1-{k()}", clave=k())
    fl.acumular(adm, EMP, sid, 150, f"L2-{k()}", clave=k())
    # Forzar vencimiento distinto: lote 1 vence antes.
    c.execute(
        "UPDATE fidelizacion_lotes_puntos SET vence_en = %s "
        "WHERE empresa_id = %s AND socio_id = %s AND puntos_iniciales = 150 "
        "AND id = (SELECT id FROM fidelizacion_lotes_puntos WHERE empresa_id = %s AND socio_id = %s "
        "ORDER BY creado_en ASC LIMIT 1)",
        (datetime.now(timezone.utc) + timedelta(days=10), EMP, sid, EMP, sid),
    )
    cuenta, _ = _producto_y_cuenta(n, adm, ger, sucursal, precio=50_000)
    cli.vincular_cuenta(caja, EMP, cuenta, socio_id=sid, clave=k())
    canje = n.canjear_fidelizacion_cuenta(
        caja, EMP, cuenta, None, puntos_pesos=MIN_PUNTOS_CANJE_PESOS, clave=k(),
    )
    assert canje["descuento_clp"] == MIN_PUNTOS_CANJE_PESOS * PESOS_POR_PUNTO
    # Consumió primero el lote próximo a vencer.
    primer = c.execute(
        "SELECT puntos_disponibles FROM fidelizacion_lotes_puntos "
        "WHERE empresa_id = %s AND socio_id = %s ORDER BY vence_en ASC LIMIT 1",
        (EMP, sid),
    ).fetchone()
    assert int(primer[0]) == 0
    ficha2 = cli.obtener(caja, EMP, sid)
    assert ficha2["puntos_por_vencer_30d"] >= 0
    assert ficha2["equivalente_pesos_clp"] == ficha2["club"]["saldo_puntos"] * PESOS_POR_PUNTO


@pytest.mark.rf("RF-051")
def test_alta_con_run_y_consentimiento_whatsapp(c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    cli = Clientes(c)
    run = "12345678-5"
    tel = f"+5695{uuid.uuid4().int % 10_000_000:07d}"
    ficha = cli.alta_rapida(
        caja, EMP, "Run WA", telefono=tel, run=run, consentimiento_whatsapp=True,
        clave=k(), sucursal_id=sucursal,
    )
    assert ficha["run_normalizado"] == run
    assert ficha["consentimiento_whatsapp"] is True
    assert ficha["consentimiento_whatsapp_en"]
    bus = cli.buscar(caja, EMP, "12.345.678-5", sucursal_id=sucursal)
    assert any(x["cliente_id"] == ficha["cliente_id"] for x in bus["clientes"])
    bus2 = cli.buscar(caja, EMP, ficha["codigo_socio"], sucursal_id=sucursal)
    assert any(x["cliente_id"] == ficha["cliente_id"] for x in bus2["clientes"])
    off = cli.configurar_consentimiento_whatsapp(caja, EMP, ficha["cliente_id"], False)
    assert off["consentimiento_whatsapp"] is False


@pytest.mark.rf("RF-051")
def test_permisos_caja_vs_administracion(c, sucursal):  # noqa: F811
    adm, caja = actor(c, "u-admin"), actor(c, "u-caja")
    cli, fl = Clientes(c), FidelizacionLedger(c)
    _publicar_reglas(c, EMP)
    tel = f"+5692{uuid.uuid4().int % 10_000_000:07d}"
    ficha = cli.alta_rapida(caja, EMP, "Caja Cliente", telefono=tel, clave=k(), sucursal_id=sucursal)
    bus = cli.buscar(caja, EMP, tel, sucursal_id=sucursal)
    assert any(x["cliente_id"] == ficha["cliente_id"] for x in bus["clientes"])
    with pytest.raises(Denegado):
        fl.acumular(caja, EMP, ficha["club"]["socio_id"], 50, f"MAN-{k()}")
    with pytest.raises(Denegado):
        fl.registrar_socio(caja, EMP, f"admin-only-{k()[:6]}@example.invalid", "X")
    fl.acumular(adm, EMP, ficha["club"]["socio_id"], 50, f"MAN-{k()}", clave=k())


@pytest.mark.rf("RF-051")
def test_migracion_0152_idempotente_sin_colision_legado():
    nombre = f"fadwa_cli152_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        url_db = _url(nombre)
        aplicar_migraciones(url_db)
        with psycopg.connect(url_db, autocommit=True) as cx:
            cx.execute(
                "INSERT INTO empresas (id, rut, razon_social) VALUES (%s, '76999999-9', 'Test') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            # Simula tabla Club legado sin empresa_id.
            cx.execute(
                "CREATE TABLE IF NOT EXISTS clientes ("
                "id SERIAL PRIMARY KEY, nombre TEXT, telefono TEXT)"
            )
            cx.execute("INSERT INTO clientes (nombre, telefono) VALUES ('Legado Club', '912345678')")
            cx.execute(
                "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre) "
                "VALUES (%s, 'SOC-BACK', '+56987654321', 'Backfill') ON CONFLICT DO NOTHING",
                (EMP,),
            )
        sql = (DIRECTORIO_MIGRACIONES / "0152_clientes_y_fidelizacion_integral.sql").read_text(encoding="utf-8")
        with psycopg.connect(url_db, autocommit=True) as cx:
            cx.execute(sql)
            cx.execute(sql)  # idempotente
            # Legado renombrado, no DROP.
            assert cx.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = 'legado_club_clientes'"
            ).fetchone()
            assert cx.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = 'clientes'"
            ).fetchone() is None
            # Extensiones en socios.
            fila = cx.execute(
                "SELECT telefono_e164, codigo_socio FROM fidelizacion_socios "
                "WHERE empresa_id = %s AND id = 'SOC-BACK'",
                (EMP,),
            ).fetchone()
            assert fila and fila[0] == "+56987654321" and fila[1]
            assert cx.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = 'fidelizacion_lotes_puntos'"
            ).fetchone()
            # main nunca tuvo cliente_unificado_id; 0152 no lo crea ni lo droppea.
            assert cx.execute(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_name = 'cuentas' AND column_name = 'cliente_unificado_id'"
            ).fetchone() is None
            assert cx.execute(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_name = 'fidelizacion_socios' AND column_name = 'telefono_e164'"
            ).fetchone()
        rev_0155 = (DIRECTORIO_MIGRACIONES / "reversiones" / "0155_salon_ciclo_analitica.sql").read_text(
            encoding="utf-8"
        )
        rev = (DIRECTORIO_MIGRACIONES / "reversiones" / "0152_clientes_y_fidelizacion_integral.sql").read_text(
            encoding="utf-8"
        )
        with psycopg.connect(url_db, autocommit=True) as cx:
            cx.execute(rev_0155)
            cx.execute(rev)
            assert cx.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = 'fidelizacion_lotes_puntos'"
            ).fetchone() is None
            # Residuo legado se preserva.
            assert cx.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = 'legado_club_clientes'"
            ).fetchone()
        aplicar_migraciones(url_db)
        with psycopg.connect(url_db, autocommit=True) as cx:
            assert cx.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = 'fidelizacion_lotes_puntos'"
            ).fetchone()
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


@pytest.mark.rf("RF-051")
def test_http_caja_alta_vinculo_cobro_canje(url, c, sucursal):  # noqa: F811
    from fastapi.testclient import TestClient

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno

    _publicar_reglas(c, EMP)
    adm_actor, ger_actor = actor(c, "u-admin"), actor(c, "u-ger")
    n = Nucleo(c)
    cuenta, _ = _producto_y_cuenta(n, adm_actor, ger_actor, sucursal, precio=5000)

    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE", "EMPRESA_ES_SINTETICA")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(
        DATABASE_URL=url[0], ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP, EMPRESA_NOMBRE="Fadwa clientes", EMPRESA_ES_SINTETICA="1",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        CLAVE = "clave-de-prueba-larga-9"
        with psycopg.connect(url[0], autocommit=True) as cx:
            uid_caja = seguridad.crear_usuario(cx, EMP, f"caja152-{k()[:6]}", "caja", CLAVE)
            uid_adm = seguridad.crear_usuario(cx, EMP, f"adm152-{k()[:6]}", "caja", CLAVE)
            cx.execute(
                "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, 'caja')",
                (uid_caja, EMP, sucursal),
            )
            cx.execute(
                "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, NULL, 'administracion')",
                (uid_adm, EMP),
            )
            user_caja = cx.execute("SELECT nombre FROM usuarios WHERE id = %s", (uid_caja,)).fetchone()[0]
            user_adm = cx.execute("SELECT nombre FROM usuarios WHERE id = %s", (uid_adm,)).fetchone()[0]
        caja = TestClient(app)
        adm = TestClient(app)
        assert caja.post("/sesion", json={"usuario": user_caja, "clave": CLAVE}).status_code == 200
        assert adm.post("/sesion", json={"usuario": user_adm, "clave": CLAVE}).status_code == 200
        with psycopg.connect(url[0], autocommit=True) as cx:
            cx.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (uid_adm,))

        def h():
            return {"Idempotency-Key": uuid.uuid4().hex}

        tel = f"+5693{uuid.uuid4().int % 10_000_000:07d}"
        alta = caja.post(
            "/cafeteria/clientes",
            json={"nombre": "HTTP Camila", "telefono": tel, "inscribir_club": True,
                  "consentimiento_whatsapp": False},
            headers=h(),
        )
        assert alta.status_code == 200, alta.text
        cliente_id = alta.json()["cliente_id"]
        socio_id = alta.json()["club"]["socio_id"]
        assert cliente_id == socio_id

        assert caja.post(
            f"/cafeteria/fidelizacion/socios/{socio_id}/acumulaciones",
            json={"puntos": 10, "referencia_venta": f"X-{k()}"},
            headers=h(),
        ).status_code == 403

        vin = caja.post(
            f"/cafeteria/cuentas/{cuenta}/cliente",
            json={"cliente_id": cliente_id},
            headers=h(),
        )
        assert vin.status_code == 200, vin.text
        assert vin.json()["socio_fidelizacion_id"] == socio_id

        det = caja.get(f"/cafeteria/cuentas/{cuenta}/detalle")
        assert det.status_code == 200
        assert det.json()["club"]["socio_id"] == socio_id
        total = det.json()["saldo_clp"]
        pago = caja.post(
            f"/cafeteria/cuentas/{cuenta}/pagos",
            json={"medio": "efectivo", "monto_clp": total, "referencia_externa": f"EF-{k()}"},
            headers=h(),
        )
        assert pago.status_code == 200, pago.text
        assert pago.json()["liquidada"] is True
        assert pago.json()["fidelizacion"]["puntos_ganados"] > 0

        # Portal Mis puntos (público).
        pub = caja.get(f"/publico/club/mis-puntos?q={tel}")
        assert pub.status_code == 200, pub.text
        assert pub.json()["saldo_puntos"] > 0
        assert pub.json()["equivalente_pesos_clp"] == pub.json()["saldo_puntos"] * PESOS_POR_PUNTO
        assert pub.json()["codigo_socio"]

        pagos = adm.get(f"/cafeteria/cuentas/{cuenta}/detalle").json()["pagos"]
        pago_id = pagos[0]["pago_id"]
        rev = adm.post(
            f"/cafeteria/pagos/{pago_id}/reversa",
            json={"motivo": "Anulación HTTP de prueba integral"},
            headers=h(),
        )
        assert rev.status_code == 200, rev.text
        assert "fidelizacion" in rev.json()

        # Consentimiento WhatsApp con el mismo payload que frontend/app/mis-puntos/page.js.
        wa = caja.post(
            "/publico/club/consentimiento",
            json={"q": tel, "consentimiento_whatsapp": True},
        )
        assert wa.status_code == 200, wa.text
        assert wa.json()["consentimiento_whatsapp"] is True
        assert wa.json()["consentimiento_whatsapp_en"]
        # Payload con socio_id (extra forbid) debe fallar.
        bad = caja.post(
            "/publico/club/consentimiento",
            json={"socio_id": socio_id, "consentimiento_whatsapp": False},
        )
        assert bad.status_code == 422

        # Salón: vincular por cliente_id (payload del front) y alta rápida completa.
        # Necesita mesa con cuenta abierta en la sucursal del fixture.
        with psycopg.connect(url[0], autocommit=True) as cx:
            cx.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre) "
                "VALUES (%s, %s, 'M-CLUB', 'Mesa Club') ON CONFLICT DO NOTHING",
                (EMP, sucursal),
            )
        cta_salon = adm.post(
            "/cafeteria/cuentas",
            json={"sucursal_id": sucursal, "modalidad": "ordinaria", "mesa_id": "M-CLUB"},
            headers=h(),
        )
        assert cta_salon.status_code == 200, cta_salon.text
        ruta_cli = f"/cafeteria/sucursales/{sucursal}/salon/mesas/M-CLUB/cliente"
        # Igual que salon/page.js al elegir resultado de búsqueda.
        vin_salon = caja.post(
            ruta_cli,
            json={"cliente_id": cliente_id, "preferencias": "sin azúcar"},
            headers=h(),
        )
        assert vin_salon.status_code == 200, vin_salon.text
        assert vin_salon.json()["cliente_id"] == cliente_id
        # Desvincular para liberar y probar alta rápida.
        assert caja.post(ruta_cli, json={"socio_id": None}, headers=h()).status_code == 200
        tel_alta = f"+5694{uuid.uuid4().int % 10_000_000:07d}"
        alta_salon = caja.post(
            ruta_cli,
            json={
                "nombre": "Alta Salon HTTP",
                "telefono": tel_alta,
                "run": "12345678-5",
                "correo": "alta.salon@example.invalid",
                "consentimiento_whatsapp": True,
                "inscribir_club": True,
                "preferencias": "con hielo",
            },
            headers=h(),
        )
        assert alta_salon.status_code == 200, alta_salon.text
        assert alta_salon.json()["socio_fidelizacion_id"]
    finally:
        for key, val in previo.items():
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val


@pytest.mark.rf("RF-051")
def test_canje_pesos_y_reversa_restaura_lotes_y_descuento(c, sucursal):  # noqa: F811
    """Canje en pesos (ref cuenta:pesos) + pago + reversa restaura puntos, lotes y descuento."""
    adm, ger, caja = actor(c, "u-admin"), actor(c, "u-ger"), actor(c, "u-caja")
    n, cli, fl = Nucleo(c), Clientes(c), FidelizacionLedger(c)
    _publicar_reglas(c, EMP)
    tel = f"+5696{uuid.uuid4().int % 10_000_000:07d}"
    ficha = cli.alta_rapida(caja, EMP, "Pesos Rev", telefono=tel, clave=k(), sucursal_id=sucursal)
    sid = ficha["cliente_id"]
    fl.acumular(adm, EMP, sid, 400, f"SEED-{k()}", clave=k())
    saldo_antes = c.execute(
        "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
        (EMP, sid),
    ).fetchone()[0]
    lotes_antes = c.execute(
        "SELECT COALESCE(SUM(puntos_disponibles), 0) FROM fidelizacion_lotes_puntos "
        "WHERE empresa_id = %s AND socio_id = %s",
        (EMP, sid),
    ).fetchone()[0]

    cuenta, _ = _producto_y_cuenta(n, adm, ger, sucursal, precio=50_000)
    cli.vincular_cuenta(caja, EMP, cuenta, socio_id=sid, clave=k())
    canje = n.canjear_fidelizacion_cuenta(
        caja, EMP, cuenta, None, puntos_pesos=MIN_PUNTOS_CANJE_PESOS, clave=k(),
    )
    assert canje["repetido"] is False
    assert canje["descuento_clp"] == MIN_PUNTOS_CANJE_PESOS * PESOS_POR_PUNTO
    det = n.ver_cuenta(caja, EMP, cuenta)
    assert int(det["descuento_fidelizacion_clp"]) == canje["descuento_clp"]
    # Movimiento bajo ref cuenta:pesos.
    assert c.execute(
        "SELECT 1 FROM fidelizacion_movimientos WHERE empresa_id = %s AND tipo = 'canje' "
        "AND referencia_venta = %s",
        (EMP, f"{cuenta}:pesos"),
    ).fetchone()

    saldo_cuenta = det["saldo_clp"]
    pago = n.registrar_pago(caja, EMP, cuenta, "efectivo", saldo_cuenta, f"EF-{k()}", clave=k())
    assert pago["liquidada"] is True
    pagos = n.detalle_cuenta(adm, EMP, cuenta)["pagos"]
    pago_id = next(p["pago_id"] for p in pagos if p["estado"] == "confirmado" and not p["revertido"])
    rev = n.revertir_pago(adm, EMP, pago_id, "Anulación canje pesos", clave=k())
    assert rev["repetida"] is False
    assert "fidelizacion" in rev
    # Puntos restaurados (canje pesos deshecho).
    saldo_despues = c.execute(
        "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
        (EMP, sid),
    ).fetchone()[0]
    assert saldo_despues == saldo_antes
    lotes_despues = c.execute(
        "SELECT COALESCE(SUM(puntos_disponibles), 0) FROM fidelizacion_lotes_puntos "
        "WHERE empresa_id = %s AND socio_id = %s",
        (EMP, sid),
    ).fetchone()[0]
    assert int(lotes_despues) == int(lotes_antes)
    # Descuento restaurado en la cuenta.
    det2 = n.ver_cuenta(adm, EMP, cuenta)
    assert int(det2["descuento_fidelizacion_clp"]) == 0
    # Idempotencia de la reversa pesos.
    rev2 = fl.revertir_por_referencia(adm, EMP, f"{cuenta}:pesos", "Anulación canje pesos")
    assert rev2["repetido"] is True


@pytest.mark.rf("RF-051")
def test_reversa_neto_cero_canje_catalogo_y_acumulacion(c, sucursal, monkeypatch):  # noqa: F811
    """Canje catálogo + acumulación netean 0 bajo cuenta_id: dos reversas no nulas, lotes y saldo OK."""
    monkeypatch.setattr(fid_reglas, "_dia_semana", lambda *a, **k: 3)  # miércoles: la prueba no debe depender de los días de doble puntos (lunes y martes)
    adm, ger, caja = actor(c, "u-admin"), actor(c, "u-ger"), actor(c, "u-caja")
    n, cli, fl = Nucleo(c), Clientes(c), FidelizacionLedger(c)
    reglas = _publicar_reglas(c, EMP)
    tel = f"+5695{uuid.uuid4().int % 10_000_000:07d}"
    ficha = cli.alta_rapida(caja, EMP, "Neto Cero", telefono=tel, clave=k(), sucursal_id=sucursal)
    sid = ficha["cliente_id"]
    beneficio = next(r for r in reglas["catalogo"] if r.get("codigo") == "te-sobre")
    pts_canje = int(beneficio["puntos"])
    fl.acumular(adm, EMP, sid, pts_canje, f"SEED-{k()}", clave=k())
    saldo_antes = int(
        c.execute(
            "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
            (EMP, sid),
        ).fetchone()[0]
    )
    lotes_seed = int(
        c.execute(
            "SELECT COALESCE(SUM(puntos_disponibles), 0) FROM fidelizacion_lotes_puntos "
            "WHERE empresa_id = %s AND socio_id = %s",
            (EMP, sid),
        ).fetchone()[0]
    )

    # Precio tal que, tras el descuento del canje, el total liquidado acumule exactamente pts_canje.
    nivel = "bronce"
    ahora = datetime.now(timezone.utc)
    precio = None
    for candidato in range(pts_canje * int(reglas["clp_por_punto"]), pts_canje * int(reglas["clp_por_punto"]) + 20_000):
        total_neto = candidato - pts_canje * PESOS_POR_PUNTO
        if total_neto <= 0:
            continue
        ganados = fid_reglas.calcular_puntos_compra(reglas, total_neto, nivel, ahora)["puntos"]
        if ganados == pts_canje:
            precio = candidato
            break
    assert precio is not None

    cuenta, _ = _producto_y_cuenta(n, adm, ger, sucursal, precio=precio)
    cli.vincular_cuenta(caja, EMP, cuenta, socio_id=sid, clave=k())
    canje = n.canjear_fidelizacion_cuenta(caja, EMP, cuenta, beneficio["codigo"], clave=k())
    assert canje["repetido"] is False
    det = n.ver_cuenta(caja, EMP, cuenta)
    pago = n.registrar_pago(caja, EMP, cuenta, "efectivo", det["saldo_clp"], f"EF-{k()}", clave=k())
    assert pago["liquidada"] is True
    assert int(pago["fidelizacion"]["puntos_ganados"]) == pts_canje

    movs = c.execute(
        "SELECT tipo, puntos FROM fidelizacion_movimientos "
        "WHERE empresa_id = %s AND referencia_venta = %s AND tipo IN ('acumulacion', 'canje') "
        "ORDER BY tipo",
        (EMP, cuenta),
    ).fetchall()
    assert {m[0] for m in movs} == {"acumulacion", "canje"}
    assert sum(int(m[1]) for m in movs) == 0

    lote_acum_antes = c.execute(
        "SELECT puntos_disponibles FROM fidelizacion_lotes_puntos "
        "WHERE empresa_id = %s AND socio_id = %s AND referencia_venta = %s",
        (EMP, sid, cuenta),
    ).fetchone()
    assert lote_acum_antes and int(lote_acum_antes[0]) == pts_canje

    pagos = n.detalle_cuenta(adm, EMP, cuenta)["pagos"]
    pago_id = next(p["pago_id"] for p in pagos if p["estado"] == "confirmado" and not p["revertido"])
    rev = n.revertir_pago(adm, EMP, pago_id, "Anulación neto cero catálogo", clave=k())
    assert rev["repetida"] is False

    reversas = c.execute(
        "SELECT puntos FROM fidelizacion_movimientos "
        "WHERE empresa_id = %s AND tipo = 'reversa' AND referencia_venta = %s ORDER BY puntos",
        (EMP, cuenta),
    ).fetchall()
    assert len(reversas) == 2
    assert all(int(r[0]) != 0 for r in reversas)
    assert sorted(int(r[0]) for r in reversas) == [-pts_canje, pts_canje]

    lote_acum_despues = c.execute(
        "SELECT puntos_disponibles FROM fidelizacion_lotes_puntos "
        "WHERE empresa_id = %s AND socio_id = %s AND referencia_venta = %s",
        (EMP, sid, cuenta),
    ).fetchone()
    assert lote_acum_despues is not None and int(lote_acum_despues[0]) == 0
    lotes_despues = int(
        c.execute(
            "SELECT COALESCE(SUM(puntos_disponibles), 0) FROM fidelizacion_lotes_puntos "
            "WHERE empresa_id = %s AND socio_id = %s",
            (EMP, sid),
        ).fetchone()[0]
    )
    assert lotes_despues == lotes_seed
    saldo_despues = int(
        c.execute(
            "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
            (EMP, sid),
        ).fetchone()[0]
    )
    assert saldo_despues == saldo_antes

    rev2 = fl.revertir_por_referencia(adm, EMP, cuenta, "Anulación neto cero catálogo")
    assert rev2["repetido"] is True
    n_rev = c.execute(
        "SELECT COUNT(*) FROM fidelizacion_movimientos "
        "WHERE empresa_id = %s AND tipo = 'reversa' AND referencia_venta = %s",
        (EMP, cuenta),
    ).fetchone()[0]
    assert int(n_rev) == 2


@pytest.mark.rf("RF-051")
def test_salon_vincular_por_cliente_id_y_alta_rapida_completa(c, sucursal):  # noqa: F811
    """POST mesa/cliente acepta cliente_id (búsqueda) y alta con RUN+celular+WhatsApp."""
    from servicio.cafeteria.salon_vivo import SalonVivo

    adm, caja = actor(c, "u-admin"), actor(c, "u-caja")
    n, cli, salon = Nucleo(c), Clientes(c), SalonVivo(c)
    _publicar_reglas(c, EMP)
    # Abrir cuenta en mesa M1 del fixture.
    cuenta = n.abrir_cuenta(adm, EMP, sucursal, "ordinaria", mesa_id="M1", clave=k())["cuenta_id"]

    tel = f"+5697{uuid.uuid4().int % 10_000_000:07d}"
    ficha = cli.alta_rapida(caja, EMP, "Salon Busca", telefono=tel, clave=k(), sucursal_id=sucursal)
    # Vincular como lo hace el front: cuerpo con cliente_id.
    vin = salon.vincular_cliente(
        adm, EMP, sucursal, "M1",
        cliente_id=ficha["cliente_id"], preferencias="sin azúcar", clave=k(),
    )
    assert vin["socio_fidelizacion_id"] == ficha["cliente_id"]
    assert vin["cliente_id"] == ficha["cliente_id"]

    # Desvincular y alta rápida completa en otra mesa/cuenta.
    salon.vincular_cliente(adm, EMP, sucursal, "M1", socio_id=None, clave=k())
    # Cerrar cuenta M1 liquidando vacío no; abrir en M1 de nuevo tras liquidar no aplica.
    # Usamos alta con teléfono nuevo + RUN + WhatsApp sobre la misma mesa (cuenta sigue abierta).
    tel2 = f"+5698{uuid.uuid4().int % 10_000_000:07d}"
    alta = salon.vincular_cliente(
        adm, EMP, sucursal, "M1",
        nombre="Salon Alta", telefono=tel2, run="12345678-5",
        correo="salon.alta@example.invalid",
        consentimiento_whatsapp=True, inscribir_club=True, clave=k(),
    )
    assert alta["socio_fidelizacion_id"]
    ficha2 = cli.obtener(adm, EMP, alta["cliente_id"])
    assert ficha2["run_normalizado"] == "12345678-5"
    assert ficha2["consentimiento_whatsapp"] is True
    assert ficha2["telefono_e164"] == tel2
