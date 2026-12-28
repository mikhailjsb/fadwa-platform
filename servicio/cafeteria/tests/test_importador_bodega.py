"""Carga masiva CSV de Bodega: plantillas, dry_run, aplicación atómica y límites."""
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

EMP = "EMP-FADWA-CSV"
CLAVE = "clave-de-prueba-larga-2"
SUC = "A"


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

    nombre = f"fadwa_csv_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE", "EMPRESA_ES_SINTETICA")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(
        DATABASE_URL=_url(nombre), ADMIN_USUARIO="admin", ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP, EMPRESA_NOMBRE="Fadwa csv", EMPRESA_ES_SINTETICA="1",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute("INSERT INTO empresas VALUES (%s, '76000009-7', 'Fadwa CSV') ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING", (EMP,))
            c.execute(
                "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES "
                "(%s, 'A', 'CAFETERIA', 'Local A', true) ON CONFLICT DO NOTHING", (EMP,),
            )
            c.execute(
                "INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES "
                "(%s, 'leche', 'Leche', 'ml', 1), (%s, 'cafe', 'Café', 'g', 30)",
                (EMP, EMP),
            )
            c.execute("UPDATE insumos SET se_guarda_en_bodega = false")
            ids = {}
            for usuario, sucursal, rol in (
                ("bodega-a", "A", "bodega"),
                ("administra", None, "administracion"),
                ("gerente", None, "gerencia"),
                ("cajera", "A", "caja"),
                ("cocina", "A", "produccion"),
            ):
                ids[usuario] = seguridad.crear_usuario(c, EMP, usuario, "caja", CLAVE)
                c.execute(
                    "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, %s)",
                    (ids[usuario], EMP, sucursal, rol),
                )
            Nucleo(c).publicar_producto(
                cargar_actor(c, ids["gerente"]), EMP, "latte", "Latte", 3500, "barra", {}, ["A"],
            )
        sesiones = {"url": _url(nombre), "ids": ids, "app": app}
        for usuario in ids:
            cliente = TestClient(app)
            r = cliente.post("/sesion", json={"usuario": usuario, "clave": CLAVE})
            assert r.status_code == 200, r.text
            sesiones[usuario] = cliente
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute(
                "UPDATE usuarios SET totp_activado = true WHERE id = ANY(%s)",
                ([ids["administra"], ids["gerente"]],),
            )
        yield sesiones
    finally:
        for k, v in previo.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_sesion_reporta_roles_de_membresia_no_solo_caja(clientes):
    """Cuentas operativas nacen con usuarios.rol=caja; GET /sesion debe exponer membresías."""
    for usuario, rol_op in (("bodega-a", "bodega"), ("cocina", "produccion"), ("gerente", "gerencia")):
        yo = clientes[usuario].get("/sesion")
        assert yo.status_code == 200, yo.text
        assert yo.json()["rol"] == "caja"
        assert rol_op in yo.json()["roles"]
    # Login fresco (sin TOTP) también devuelve roles de membresía.
    from fastapi.testclient import TestClient
    fresco = TestClient(clientes["app"])
    login = fresco.post("/sesion", json={"usuario": "bodega-a", "clave": CLAVE})
    assert login.status_code == 200
    assert login.json()["rol"] == "caja" and "bodega" in login.json()["roles"]


def test_plantilla_stock_prerellenada_bom_y_separador(clientes):
    adm = clientes["administra"]
    r = adm.get(f"/bodega/plantilla-csv/stock?sucursal_id={SUC}")
    assert r.status_code == 200, r.text
    assert "text/csv" in r.headers["content-type"]
    assert "fadwa-plantilla-stock.csv" in r.headers.get("content-disposition", "")
    texto = r.content.decode("utf-8-sig")
    lineas = [ln for ln in texto.splitlines() if ln.strip()]
    assert lineas[0].startswith("# Cafetería Fadwa")
    assert "insumo_id;nombre;unidad;stock_actual;stock_minimo" in lineas[1]
    assert "leche" in texto and "Leche" in texto
    # Fórmula neutralizada en exportación si hubiera riesgo (cabecera limpia).
    assert "'=" not in lineas[1]


def test_plantilla_xlsx_sello_y_reimportacion(clientes):
    from openpyxl import load_workbook
    from io import BytesIO

    from servicio.cafeteria.importador_bodega import celda_segura, parsear_xlsx

    adm = clientes["administra"]
    r = adm.get(f"/bodega/plantilla-xlsx/stock?sucursal_id={SUC}")
    assert r.status_code == 200, r.text
    assert "spreadsheetml" in r.headers["content-type"]
    assert "fadwa-plantilla-stock.xlsx" in r.headers.get("content-disposition", "")
    wb = load_workbook(BytesIO(r.content))
    assert "Datos" in wb.sheetnames and "Instrucciones" in wb.sheetnames
    ws = wb["Datos"]
    assert "FADWA" in str(ws["A1"].value).upper()
    assert "76.000.009-7" in str(ws["A2"].value)
    assert ws["A4"].value == "insumo_id"
    cab, filas = parsear_xlsx(r.content)
    assert "insumo_id" in cab and any(f.get("nombre") == "Leche" for f in filas)
    assert celda_segura("=CMD()") == "'=CMD()"

    # Round-trip: subir el mismo xlsx (dry_run) sin romper por el banner.
    up = adm.post(
        "/bodega/importar-csv/stock",
        files={"archivo": ("fadwa-plantilla-stock.xlsx", r.content,
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sucursal_id": SUC, "dry_run": "true"},
    )
    assert up.status_code == 200, up.text
    assert up.json()["validas"] >= 1
    assert up.json()["errores"] == []


def test_importar_stock_dry_run_y_aplicar(clientes):
    adm = clientes["administra"]
    csv_txt = (
        "insumo_id;nombre;unidad;stock_actual;stock_minimo\n"
        "leche;Leche;ml;5000;1000\n"
        "cafe;Café;g;2000;200\n"
    )
    dry = adm.post(
        "/bodega/importar-csv/stock",
        json={"csv_texto": csv_txt, "dry_run": True, "sucursal_id": SUC},
    )
    assert dry.status_code == 200, dry.text
    body = dry.json()
    assert body["dry_run"] is True and body["validas"] == 2 and body["aplicados"] == 0
    assert body["errores"] == []

    ok = adm.post(
        "/bodega/importar-csv/stock",
        json={"csv_texto": csv_txt, "dry_run": False, "sucursal_id": SUC},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["aplicados"] == 2 and ok.json()["dry_run"] is False
    ex = adm.get(f"/cafeteria/abastecimiento/{SUC}/existencias").json()
    saldos = {e["insumo_id"]: float(e["saldo"]) for e in ex}
    assert saldos["leche"] == 5000 and saldos["cafe"] == 2000
    with psycopg.connect(clientes["url"]) as c:
        mins = dict(c.execute(
            "SELECT insumo_id, minimo FROM cafeteria_reposicion WHERE empresa_id = %s AND sucursal_id = %s",
            (EMP, SUC),
        ).fetchall())
        assert mins["leche"] == Decimal(1000) and mins["cafe"] == Decimal(200)
        assert c.execute(
            "SELECT count(*) FROM auditoria_operaciones WHERE accion = 'importar_csv_bodega' AND motivo = 'stock'",
        ).fetchone()[0] >= 1


def test_importar_acepta_coma_y_rechaza_sobre_limite(clientes):
    from servicio.cafeteria.importador_bodega import MAX_FILAS, ImportacionInvalida, parsear_csv

    csv_coma = "insumo_id,nombre,unidad,stock_actual,stock_minimo\nleche,Leche,ml,10,1\n"
    cab, filas, delim = parsear_csv(csv_coma)
    assert delim == "," and len(filas) == 1 and filas[0]["insumo_id"] == "leche"
    enorme = "a;b\n" + "\n".join(["x;y"] * (MAX_FILAS + 1))
    with pytest.raises(ImportacionInvalida, match="500"):
        parsear_csv(enorme)
    # 1 MB + 1
    with pytest.raises(ImportacionInvalida, match="1 MB"):
        parsear_csv("x" * (1_048_576 + 1))


def test_importar_proveedores_y_recetas(clientes):
    adm, ger = clientes["administra"], clientes["gerente"]
    # Stock mínimo ya importado en test anterior o lo fijamos aquí si corre aislado.
    csv_prov = (
        "proveedor;rut;telefono;rubro;insumo_nombre;precio_unitario;unidad_compra\n"
        "Lácteos del Sur;76.543.210-3;912345678;lácteos;Leche;1200;caja\n"
    )
    dry = adm.post(
        "/bodega/importar-csv/proveedores",
        json={"csv_texto": csv_prov, "dry_run": True, "sucursal_id": SUC},
    )
    assert dry.status_code == 200 and dry.json()["validas"] == 1
    ok = adm.post(
        "/bodega/importar-csv/proveedores",
        json={"csv_texto": csv_prov, "dry_run": False, "sucursal_id": SUC},
    )
    assert ok.status_code == 200 and ok.json()["aplicados"] == 1, ok.text
    with psycopg.connect(clientes["url"]) as c:
        prv = c.execute(
            "SELECT id, razon_social FROM proveedores WHERE empresa_id = %s AND rut = %s",
            (EMP, "76.543.210-3"),
        ).fetchone()
        assert prv and prv[1] == "Lácteos del Sur"
        precio = c.execute(
            "SELECT costo_unitario_clp FROM precios_compra WHERE empresa_id = %s AND insumo_id = 'leche' "
            "AND proveedor_id = %s ORDER BY id DESC LIMIT 1",
            (EMP, prv[0]),
        ).fetchone()
        assert precio and precio[0] == Decimal(1200)

    csv_rec = "producto_nombre;insumo_nombre;cantidad;unidad\nLatte;Café;18;g\nLatte;Leche;150;ml\n"
    dry_r = ger.post(
        "/bodega/importar-csv/recetas",
        json={"csv_texto": csv_rec, "dry_run": True, "sucursal_id": SUC},
    )
    assert dry_r.status_code == 200 and dry_r.json()["validas"] == 2
    ok_r = ger.post(
        "/bodega/importar-csv/recetas",
        json={"csv_texto": csv_rec, "dry_run": False, "sucursal_id": SUC},
    )
    assert ok_r.status_code == 200 and ok_r.json()["aplicados"] == 1, ok_r.text
    with psycopg.connect(clientes["url"]) as c:
        ver = c.execute(
            "SELECT version FROM carta_sucursal WHERE empresa_id = %s AND sucursal_id = %s AND producto_id = 'latte'",
            (EMP, SUC),
        ).fetchone()[0]
        lineas = dict(c.execute(
            "SELECT insumo_id, cantidad FROM receta_lineas WHERE empresa_id = %s AND producto_id = 'latte' AND version = %s",
            (EMP, ver),
        ).fetchall())
        assert lineas == {"cafe": Decimal(18), "leche": Decimal(150)}


def test_caja_no_puede_importar(clientes):
    r = clientes["cajera"].post(
        "/bodega/importar-csv/stock",
        json={"csv_texto": "insumo_id;nombre;unidad;stock_actual;stock_minimo\nleche;Leche;ml;1;1\n",
              "dry_run": True, "sucursal_id": SUC},
    )
    assert r.status_code == 403
