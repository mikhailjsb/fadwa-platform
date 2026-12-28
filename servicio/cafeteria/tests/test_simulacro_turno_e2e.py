"""Simulacro de un día operativo de Cafetería Fadwa: CSV → turno → QR mesa → pedido →
cocina → descuento BOM → lista-compra con ruta Maps → cierre de turno."""
from __future__ import annotations

import os
import uuid
from decimal import Decimal
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]

EMP = "EMP-FADWA-SIM"
CLAVE = "clave-de-prueba-larga-2"
TOKEN = "token-publico-simulacro-e2e"
SECRETO_QR = "secreto-de-prueba-del-qr-de-mesa-0123456789"
SUC = "CENTRO"


def _url(nombre):
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


def h():
    return {"Idempotency-Key": uuid.uuid4().hex}


@pytest.fixture(scope="module")
def mundo():
    from fastapi.testclient import TestClient

    from servicio import seguridad
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno
    from servicio.core.permisos import cargar_actor
    from servicio.cafeteria.operacion import Nucleo

    nombre = f"fadwa_sim_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    claves = (
        "DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE",
        "EMPRESA_ES_SINTETICA", "PUBLIC_API_TOKEN", "PUBLIC_SUCURSAL_ID", "TAREAS_DE_FONDO",
        "MESA_QR_SECRET", "PUBLIC_ORDERS_RATE_MAX", "PUBLIC_READ_RATE_MAX",
        "PUBLIC_ORDERS_IP_MAX", "PUBLIC_ORDERS_IP_HORA", "PUBLIC_ORDERS_MESA_MAX",
        "PUBLIC_ORDERS_PHONE_MAX", "EDGE_SHARED_SECRET",
    )
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.pop("EDGE_SHARED_SECRET", None)
    os.environ.update(
        DATABASE_URL=_url(nombre),
        ADMIN_USUARIO="admin",
        ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP,
        EMPRESA_NOMBRE="Fadwa simulacro",
        EMPRESA_ES_SINTETICA="1",
        PUBLIC_API_TOKEN=TOKEN,
        PUBLIC_SUCURSAL_ID=SUC,
        MESA_QR_SECRET=SECRETO_QR,
        TAREAS_DE_FONDO="0",
        PUBLIC_ORDERS_RATE_MAX="10000",
        PUBLIC_READ_RATE_MAX="10000",
        PUBLIC_ORDERS_IP_MAX="10000",
        PUBLIC_ORDERS_IP_HORA="10000",
        PUBLIC_ORDERS_MESA_MAX="10000",
        PUBLIC_ORDERS_PHONE_MAX="10000",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute(
                "INSERT INTO empresas VALUES (%s, '76000009-7', 'Fadwa simulacro') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado, localidad) VALUES "
                "(%s, %s, 'CAFETERIA', 'Local Centro', true, 'Chillán') ON CONFLICT DO NOTHING",
                (EMP, SUC),
            )
            c.execute("INSERT INTO mesas VALUES (%s, %s, 'M1', 'Mesa 1')", (EMP, SUC))
            c.execute(
                "INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES "
                "(%s, 'cafe', 'Café', 'g', 30), (%s, 'leche', 'Leche', 'ml', 1)",
                (EMP, EMP),
            )
            c.execute("UPDATE insumos SET se_guarda_en_bodega = false")
            ids = {}
            for usuario, sucursal, rol in (
                ("administra", None, "administracion"),
                ("gerente", None, "gerencia"),
                ("bodega", SUC, "bodega"),
                ("cajera", SUC, "caja"),
                ("cocina", SUC, "produccion"),
            ):
                ids[usuario] = seguridad.crear_usuario(c, EMP, usuario, "caja", CLAVE)
                c.execute(
                    "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, %s)",
                    (ids[usuario], EMP, sucursal, rol),
                )
            # Producto sin receta aún: la carga CSV de recetas la completa.
            Nucleo(c).publicar_producto(
                cargar_actor(c, ids["gerente"]), EMP, "latte", "Latte", 3500, "barra", {}, [SUC],
            )
            Nucleo(c).publicar_catalogo_publico(
                cargar_actor(c, ids["gerente"]), EMP, SUC, "carta simulacro",
            )
        sesiones = {"url": _url(nombre), "ids": ids, "app": app, "publico": TestClient(app)}
        for usuario in ids:
            cl = TestClient(app)
            assert cl.post("/sesion", json={"usuario": usuario, "clave": CLAVE}).status_code == 200
            sesiones[usuario] = cl
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute(
                "UPDATE usuarios SET totp_activado = true WHERE id = ANY(%s)",
                ([ids["administra"], ids["gerente"]],),
            )
        yield sesiones
    finally:
        for k, v in previo.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_simulacro_turno_completo_e2e(mundo):
    adm, ger, caja = mundo["administra"], mundo["gerente"], mundo["cajera"]
    publico = mundo["publico"]
    auth = {"Authorization": f"Bearer {TOKEN}"}

    # 1) Carga masiva: stock, proveedores, recetas
    csv_stock = (
        "insumo_id;nombre;unidad;stock_actual;stock_minimo\n"
        "cafe;Café;g;100;500\n"   # bajo el mínimo a propósito tras vender
        "leche;Leche;ml;200;2000\n"
    )
    r = adm.post("/bodega/importar-csv/stock", json={
        "csv_texto": csv_stock, "dry_run": False, "sucursal_id": SUC,
    })
    assert r.status_code == 200 and r.json()["aplicados"] == 2, r.text

    csv_prov = (
        "proveedor;rut;telefono;rubro;insumo_nombre;precio_unitario;unidad_compra\n"
        "Lácteos del Sur;76.543.210-3;912345678;lácteos;Leche;1190;caja\n"
        "Café Andino;76.111.222-8;987654321;café;Café;45;kg\n"
    )
    r = adm.post("/bodega/importar-csv/proveedores", json={
        "csv_texto": csv_prov, "dry_run": False, "sucursal_id": SUC,
    })
    assert r.status_code == 200 and r.json()["aplicados"] == 2, r.text

    csv_rec = "producto_nombre;insumo_nombre;cantidad;unidad\nLatte;Café;18;g\nLatte;Leche;150;ml\n"
    r = ger.post("/bodega/importar-csv/recetas", json={
        "csv_texto": csv_rec, "dry_run": False, "sucursal_id": SUC,
    })
    assert r.status_code == 200 and r.json()["aplicados"] == 1, r.text
    # La carta pública debe verse con la versión que ya trae BOM.
    from servicio.cafeteria.operacion import Nucleo
    from servicio.core.permisos import cargar_actor
    with psycopg.connect(mundo["url"], autocommit=True) as c:
        Nucleo(c).publicar_catalogo_publico(
            cargar_actor(c, mundo["ids"]["gerente"]), EMP, SUC, "carta con recetas",
        )

    # 2) Abrir turno de caja
    r = caja.post(f"/cafeteria/caja/{SUC}/turnos", json={"fondo_inicial_clp": 20000}, headers=h())
    assert r.status_code == 200, r.text
    turno_id = r.json()["turno_id"]

    # 3) Emitir QR + PIN Mesa 1
    from servicio.public import mesa_qr

    with psycopg.connect(mundo["url"], autocommit=True) as c:
        n = Nucleo(c)
        actor_ger = cargar_actor(c, mundo["ids"]["gerente"])
        qr = mesa_qr.emitir(n, SECRETO_QR, actor_ger, EMP, SUC, "M1")
    assert len(qr["pin"]) == 4 and qr["token"]

    # 4) Pedido público por QR con teléfono chileno
    pedido = publico.post(
        "/api/v1/public/orders",
        json={
            "items": [{"id": "latte", "quantity": 1}],
            "name": "Camila Rojas",
            "phone": "+56912345678",
            "mesaToken": qr["token"],
            "mesaPin": qr["pin"],
        },
        headers={**auth, **h()},
    )
    assert pedido.status_code in (200, 202), pedido.text
    token_pedido = pedido.json()["orderToken"]

    # 5) Confirmar pago y liberar comanda → cocina/barra
    from servicio.public.pedidos import PedidosPublicos

    with psycopg.connect(mundo["url"], autocommit=True) as c:
        cuenta = c.execute(
            "SELECT cuenta_id FROM pedidos_publicos WHERE empresa_id = %s AND token = %s",
            (EMP, token_pedido),
        ).fetchone()[0]
        PedidosPublicos(c).liberar_tras_pago(EMP, cuenta)

    # Pago en caja (cierra financiero del pedido) + envío de comanda si aplica
    detalle = caja.get(f"/cafeteria/cuentas/{cuenta}/detalle")
    assert detalle.status_code == 200, detalle.text
    total = detalle.json()["total_clp"]
    pago = caja.post(
        f"/cafeteria/cuentas/{cuenta}/pagos",
        json={"medio": "efectivo", "monto_clp": total, "referencia_externa": "EF-SIM-1"},
        headers=h(),
    )
    assert pago.status_code == 200, pago.text

    # Estación barra/cocina ve el pedido (o ya estuvo liberado)
    cocina = mundo["cocina"]
    est = cocina.get(f"/cafeteria/sucursales/{SUC}/estaciones/barra/pendientes")
    assert est.status_code == 200, est.text
    assert est.json()  # hay pendientes en barra tras liberar el pedido
    with psycopg.connect(mundo["url"]) as c:
        enviadas = c.execute(
            "SELECT count(*) FROM unidades_consumo WHERE empresa_id = %s AND cuenta_id = %s "
            "AND estado IN ('enviada', 'en_preparacion', 'lista', 'entregada')",
            (EMP, cuenta),
        ).fetchone()[0]
        assert enviadas >= 1

    # 6) BOM descontó insumos
    with psycopg.connect(mundo["url"]) as c:
        saldo_cafe = c.execute(
            "SELECT COALESCE(sum(cantidad),0) FROM movimientos_kardex "
            "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = 'cafe'",
            (EMP, SUC),
        ).fetchone()[0]
        saldo_leche = c.execute(
            "SELECT COALESCE(sum(cantidad),0) FROM movimientos_kardex "
            "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = 'leche'",
            (EMP, SUC),
        ).fetchone()[0]
    assert saldo_cafe == Decimal(100 - 18)
    assert saldo_leche == Decimal(200 - 150)

    # 7) lista-compra detecta faltante, precio del proveedor importado y ruta Maps
    lista = ger.get(
        "/cafeteria/mercado/radar/abastecimiento/lista-compra",
        params={"sucursal_id": SUC},
    )
    assert lista.status_code == 200, lista.text
    data = lista.json()
    ruta = data.get("ruta_compra") or {}
    # T-85: sin coordenadas reales de los comercios no se inventa un enlace de Maps; la ruta sí lista las paradas.
    assert ruta.get("total_paradas", 0) >= 1 and ruta.get("google_maps_url") is None
    items = data.get("items") or []
    leche = next((x for x in items if x.get("insumo_id") == "leche" or "leche" in (x.get("nombre") or "").casefold()), None)
    assert leche is not None, data
    # Precio del proveedor importado visible en ranking / mejor proveedor
    blob = str(data).casefold()
    assert "1190" in blob or "lácteos" in blob or "lacteos" in blob or leche.get("mejor_proveedor")

    # 8) Cerrar turno y conciliar
    estado = caja.get(f"/cafeteria/caja/{SUC}/estado").json()
    esperado = int(estado["turno"]["totales"]["efectivo_esperado_clp"])
    arqueo = {}
    resto = esperado
    for denom in (20000, 10000, 5000, 2000, 1000, 500, 100, 50, 10):
        if resto >= denom:
            arqueo[str(denom)] = resto // denom
            resto %= denom
    assert resto == 0, f"no se pudo armar arqueo exacto para {esperado}"
    cierre = caja.post(
        f"/cafeteria/caja/turnos/{turno_id}/cierre",
        json={"arqueo": arqueo},
        headers=h(),
    )
    assert cierre.status_code == 200, cierre.text
    assert cierre.json()["diferencia_clp"] == 0
