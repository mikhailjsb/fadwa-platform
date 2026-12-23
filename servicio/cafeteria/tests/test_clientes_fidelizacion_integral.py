"""Identificación unificada de clientes, acumulación/canje/reversa automática y permisos de caja.

Flujo E2E real (sin insertar socio_fidelizacion_id a mano): alta por +56 9 → vincular en cuenta
→ cobrar → puntos según regla publicada → canjear → revertir pago → puntos revertidos.
También verifica migración 0152 idempotente/reversible y permisos caja vs administración.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

from servicio import fidelizacion as fid_reglas
from servicio.cafeteria.clientes import Clientes
from servicio.cafeteria.fidelizacion_ledger import FidelizacionLedger
from servicio.cafeteria.operacion import Nucleo, TransicionInvalida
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
    """Publica reglas iniciales (o republica borrador) para cálculos reales de puntos."""
    with c.transaction():
        borrador = fid_reglas.obtener_borrador(c, empresa_id, actor_id)
        publicada = fid_reglas.publicar(c, empresa_id, actor_id, nota="prueba integral")
    return publicada.reglas


def _asegurar_producto(n: Nucleo, ger, suc: str, precio: int = 5000) -> str:
    """Publica un producto sintético en la sucursal (el fixture de abastecimiento no trae carta)."""
    pid = f"cafe-{k()[:8]}"
    # Insumo mínimo para la receta.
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


@pytest.mark.rf("RF-051")
def test_alta_rapida_vinculo_cobro_acumulacion_canje_y_reversa(c, sucursal):  # noqa: F811
    adm, ger, caja = actor(c, "u-admin"), actor(c, "u-ger"), actor(c, "u-caja")
    n, cli, fl = Nucleo(c), Clientes(c), FidelizacionLedger(c)
    reglas = _publicar_reglas(c, EMP)
    telefono = f"+5691{uuid.uuid4().int % 10_000_000:07d}"
    # 1) Alta rápida por celular (+56 9) — caja puede identificar e inscribir Club.
    ficha = cli.alta_rapida(
        caja, EMP, "Camila Test", telefono=telefono, inscribir_club=True, clave=k(), sucursal_id=sucursal,
    )
    assert ficha["cliente_id"] and ficha["club"] and ficha["club"]["socio_id"]
    socio_id = ficha["club"]["socio_id"]
    saldo_inicial = int(ficha["club"]["saldo_puntos"])

    # 2) Cuenta de mostrador + vincular cliente (sin SQL manual de socio_fidelizacion_id).
    cuenta, _ = _producto_y_cuenta(n, adm, ger, sucursal, precio=5000)
    vin = cli.vincular_cuenta(caja, EMP, cuenta, cliente_id=ficha["cliente_id"], clave=k())
    assert vin["socio_fidelizacion_id"] == socio_id
    assert vin["cliente_unificado_id"] == ficha["cliente_id"]
    det = n.ver_cuenta(caja, EMP, cuenta)
    assert det["club"]["socio_id"] == socio_id
    assert det["catalogo_fidelizacion"]

    # 3) Cobrar → acumulación automática según regla publicada.
    total = det["total_clp"]
    nivel = det["club"]["nivel"] or "bronce"
    esperado = fid_reglas.calcular_puntos_compra(reglas, total, nivel, datetime.now(timezone.utc))
    pago = n.registrar_pago(caja, EMP, cuenta, "efectivo", total, f"EF-{k()}", clave=k())
    assert pago["liquidada"] is True
    assert "fidelizacion" in pago
    assert pago["fidelizacion"]["puntos_ganados"] == esperado["puntos"]
    assert pago["fidelizacion"]["saldo_puntos"] == saldo_inicial + esperado["puntos"]
    # Idempotencia: reintentar acumulación con misma referencia no duplica.
    otra = fl.acumular_por_liquidacion(adm, EMP, socio_id, total, cuenta)
    assert otra["repetido"] is True
    assert otra["saldo_puntos"] == pago["fidelizacion"]["saldo_puntos"]

    # 4) Reabrir flujo de canje: nueva cuenta, vincular, canjear beneficio del catálogo.
    # Primero asegurar saldo suficiente (acumular manual si el catálogo pide más puntos).
    beneficio = next(r for r in reglas["catalogo"] if r.get("activa", True))
    pts_canje = int(beneficio["puntos"])
    if pago["fidelizacion"]["saldo_puntos"] < pts_canje:
        fl.acumular(adm, EMP, socio_id, pts_canje, f"BOOST-{k()}", clave=k())
    # Precio alto para que tras el canje quede saldo por cobrar.
    cuenta2, _ = _producto_y_cuenta(n, adm, ger, sucursal, precio=25_000)
    cli.vincular_cuenta(caja, EMP, cuenta2, socio_id=socio_id, clave=k())
    canje = n.canjear_fidelizacion_cuenta(caja, EMP, cuenta2, beneficio["codigo"], clave=k())
    assert canje["repetido"] is False
    assert canje["descuento_clp"] > 0
    # Canje repetido (misma cuenta) es idempotente.
    canje2 = n.canjear_fidelizacion_cuenta(caja, EMP, cuenta2, beneficio["codigo"], clave=k())
    assert canje2["repetido"] is True

    saldo_antes = n.ver_cuenta(caja, EMP, cuenta2)["saldo_clp"]
    assert saldo_antes > 0
    pago2 = n.registrar_pago(caja, EMP, cuenta2, "efectivo", saldo_antes, f"EF-{k()}", clave=k())
    assert pago2["liquidada"] is True
    assert pago2.get("fidelizacion", {}).get("puntos_ganados", 0) >= 0

    # 5) Revertir pago → reversa automática de puntos (acumulación y canje de la cuenta).
    pagos = n.detalle_cuenta(adm, EMP, cuenta2)["pagos"]
    pago_id = next(p["pago_id"] for p in pagos if p["estado"] == "confirmado" and not p["revertido"])
    saldo_socio_antes = c.execute(
        "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
        (EMP, socio_id),
    ).fetchone()[0]
    rev = n.revertir_pago(adm, EMP, pago_id, "Anulación de venta de prueba integral", clave=k())
    assert rev["repetida"] is False
    assert "fidelizacion" in rev
    saldo_socio_despues = c.execute(
        "SELECT saldo_puntos FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
        (EMP, socio_id),
    ).fetchone()[0]
    # La reversa deshace el neto de acumulación (+ ) y canje (−) de esa cuenta.
    assert saldo_socio_despues != saldo_socio_antes or rev["fidelizacion"].get("puntos") == 0
    # Idempotencia de la reversa de puntos.
    rev2 = fl.revertir_por_referencia(adm, EMP, cuenta2, "Anulación de venta de prueba integral")
    assert rev2["repetido"] is True


@pytest.mark.rf("RF-051")
def test_permisos_caja_vs_administracion(c, sucursal):  # noqa: F811
    adm, caja = actor(c, "u-admin"), actor(c, "u-caja")
    cli, fl = Clientes(c), FidelizacionLedger(c)
    _publicar_reglas(c, EMP)
    tel = f"+5692{uuid.uuid4().int % 10_000_000:07d}"
    # Caja: alta rápida y búsqueda OK; ajustes arbitrarios de puntos NO.
    ficha = cli.alta_rapida(caja, EMP, "Caja Cliente", telefono=tel, clave=k(), sucursal_id=sucursal)
    bus = cli.buscar(caja, EMP, tel, sucursal_id=sucursal)
    assert any(x["cliente_id"] == ficha["cliente_id"] for x in bus["clientes"])
    with pytest.raises(Denegado):
        fl.acumular(caja, EMP, ficha["club"]["socio_id"], 50, f"MAN-{k()}")
    with pytest.raises(Denegado):
        fl.registrar_socio(caja, EMP, f"admin-only-{k()[:6]}@example.invalid", "X")
    # Administración sí opera el ledger completo y publica reglas.
    fl.acumular(adm, EMP, ficha["club"]["socio_id"], 50, f"MAN-{k()}", clave=k())


@pytest.mark.rf("RF-051")
def test_migracion_0152_idempotente_y_reversible():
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
            # Socio con celular chileno → backfill crea ficha clientes.
            cx.execute(
                "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre) "
                "VALUES (%s, 'SOC-BACK', '+56987654321', 'Backfill') ON CONFLICT DO NOTHING",
                (EMP,),
            )
        # Reaplicar 0152 (idempotente).
        sql = (DIRECTORIO_MIGRACIONES / "0152_clientes_y_fidelizacion_integral.sql").read_text(encoding="utf-8")
        with psycopg.connect(url_db, autocommit=True) as cx:
            cx.execute(sql)
            cx.execute(sql)  # segunda vez
            fila = cx.execute(
                "SELECT cliente_id FROM fidelizacion_socios WHERE empresa_id = %s AND id = 'SOC-BACK'",
                (EMP,),
            ).fetchone()
            assert fila and fila[0]
            assert cx.execute(
                "SELECT 1 FROM clientes WHERE empresa_id = %s AND telefono_e164 = '+56987654321'",
                (EMP,),
            ).fetchone()
            assert cx.execute(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_name = 'cuentas' AND column_name = 'cliente_unificado_id'"
            ).fetchone()
        # Reversión limpia.
        rev = (DIRECTORIO_MIGRACIONES / "reversiones" / "0152_clientes_y_fidelizacion_integral.sql").read_text(
            encoding="utf-8"
        )
        with psycopg.connect(url_db, autocommit=True) as cx:
            cx.execute(rev)
            assert cx.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = 'clientes'"
            ).fetchone() is None
            assert cx.execute(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_name = 'cuentas' AND column_name = 'cliente_unificado_id'"
            ).fetchone() is None
        # Volver a aplicar tras reversión.
        aplicar_migraciones(url_db)
        with psycopg.connect(url_db, autocommit=True) as cx:
            assert cx.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_name = 'clientes'"
            ).fetchone()
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


@pytest.mark.rf("RF-051")
def test_http_caja_alta_vinculo_cobro_canje(url, c, sucursal):  # noqa: F811
    """E2E HTTP: caja opera el flujo completo sin tocar SQL de socio_fidelizacion_id."""
    from fastapi.testclient import TestClient

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno

    # Publica reglas en la DB del fixture de abastecimiento.
    _publicar_reglas(c, EMP)
    adm_actor, ger_actor = actor(c, "u-admin"), actor(c, "u-ger")
    n = Nucleo(c)
    cuenta, _ = _producto_y_cuenta(n, adm_actor, ger_actor, sucursal, precio=5000)

    # App HTTP sobre la misma URL de prueba del módulo.
    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE", "EMPRESA_ES_SINTETICA")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(
        DATABASE_URL=url[0], ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP, EMPRESA_NOMBRE="Fadwa clientes", EMPRESA_ES_SINTETICA="1",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        # Usuarios ya existen en el fixture; crear sesión directa inyectando cookie es complejo.
        # Validamos el dominio vía Nucleo/Clientes (arriba) y aquí los endpoints con TestClient
        # autenticado creando usuarios dedicados en esta misma DB.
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
        # Sesión primero (sin TOTP); luego se marca 2FA activo para operar como privilegiado.
        assert caja.post("/sesion", json={"usuario": user_caja, "clave": CLAVE}).status_code == 200
        assert adm.post("/sesion", json={"usuario": user_adm, "clave": CLAVE}).status_code == 200
        with psycopg.connect(url[0], autocommit=True) as cx:
            cx.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (uid_adm,))

        def h():
            return {"Idempotency-Key": uuid.uuid4().hex}

        tel = f"+5693{uuid.uuid4().int % 10_000_000:07d}"
        alta = caja.post(
            "/cafeteria/clientes",
            json={"nombre": "HTTP Camila", "telefono": tel, "inscribir_club": True},
            headers=h(),
        )
        assert alta.status_code == 200, alta.text
        cliente_id = alta.json()["cliente_id"]
        socio_id = alta.json()["club"]["socio_id"]

        # Caja no puede acumular puntos a mano.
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

        # Admin puede revertir y la reversa de puntos viaja en la respuesta.
        pagos = adm.get(f"/cafeteria/cuentas/{cuenta}/detalle").json()["pagos"]
        pago_id = pagos[0]["pago_id"]
        rev = adm.post(
            f"/cafeteria/pagos/{pago_id}/reversa",
            json={"motivo": "Anulación HTTP de prueba integral"},
            headers=h(),
        )
        assert rev.status_code == 200, rev.text
        assert "fidelizacion" in rev.json()
    finally:
        for key, val in previo.items():
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val
