"""Orden numérico natural de mesas y tope acumulado seguro por diseño (MAX_MESAS_POR_SUCURSAL)."""
from __future__ import annotations

import os
import uuid
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

from servicio.cafeteria.mesas_constantes import MAX_MESAS_POR_SUCURSAL

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]

EMP = "EMP-FADWA-MESAS-ORDEN"
CLAVE = "clave-de-prueba-larga-2"
S = "/cafeteria/sucursales/A/salon"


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

    nombre = f"fadwa_mesas_orden_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    claves = ("DATABASE_URL", "ADMIN_USUARIO", "ADMIN_CLAVE", "EMPRESA_ID", "EMPRESA_NOMBRE", "EMPRESA_ES_SINTETICA")
    previo = {k: os.environ.get(k) for k in claves}
    os.environ.update(
        DATABASE_URL=_url(nombre),
        ADMIN_USUARIO="admin",
        ADMIN_CLAVE="clave-de-prueba-larga-1",
        EMPRESA_ID=EMP,
        EMPRESA_NOMBRE="Fadwa mesas orden",
        EMPRESA_ES_SINTETICA="1",
    )
    try:
        app = crear_app(configuracion=cargar_desde_entorno())
        TestClient(app).get("/salud")
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            c.execute(
                "INSERT INTO empresas VALUES (%s, '76000029-7', 'Herencia SpA (sintética)') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Cafetería Fadwa') ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute(
                "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES "
                "(%s, 'A', 'CAFETERIA', 'Local A', true) ON CONFLICT DO NOTHING",
                (EMP,),
            )
            c.execute("INSERT INTO insumos VALUES (%s, 'cafe', 'Café', 'g', 30)", (EMP,))
            ids = {}
            for usuario, sucursal, rol in (("cajera-a", "A", "caja"), ("gerente", None, "gerencia")):
                ids[usuario] = seguridad.crear_usuario(c, EMP, usuario, "caja", CLAVE)
                c.execute(
                    "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, %s)",
                    (ids[usuario], EMP, sucursal, rol),
                )
            Nucleo(c).publicar_producto(
                cargar_actor(c, ids["gerente"]), EMP, "cafe", "Café", 4000, "barra", {"cafe": 18}, ["A"],
            )
        sesiones = {"url": _url(nombre), "ids": ids}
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


def _llenar_hasta(clientes, total: int) -> int:
    """Deja exactamente `total` mesas en sucursal A (borra el resto). Devuelve el total."""
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("DELETE FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,))
        for i in range(1, total + 1):
            c.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, activa) VALUES (%s, 'A', %s, %s, 100, 100, true)",
                (EMP, f"M{i}", f"Mesa {i}"),   # ya puestas en el plano: sin mesas pendientes que sumar, el tope aplica a las que se crean
            )
        return c.execute(
            "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,),
        ).fetchone()[0]


def _plano(gerente):
    r = gerente.put(f"{S}/plano", json={"ancho_cm": 2000, "alto_cm": 2000})
    assert r.status_code == 200, r.text


@pytest.mark.rf("RF-050")
def test_orden_numerico_natural_de_mesas(clientes):
    """Mesa 1, 2, 10, 22 en ese orden (no lexicográfico 1, 10, 2, 22)."""
    gerente, caja = clientes["gerente"], clientes["cajera-a"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("DELETE FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,))
        for mid, nom in (("M22", "Mesa 22"), ("M10", "Mesa 10"), ("M2", "Mesa 2"), ("M1", "Mesa 1")):
            c.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre) VALUES (%s, 'A', %s, %s)",
                (EMP, mid, nom),
            )
    salon = gerente.get(S)
    assert salon.status_code == 200, salon.text
    nombres = [m["nombre"] for m in salon.json()["mesas"]]
    assert nombres == ["Mesa 1", "Mesa 2", "Mesa 10", "Mesa 22"]
    caja_lista = caja.get("/cafeteria/sucursales/A/mesas")
    assert caja_lista.status_code == 200, caja_lista.text
    assert [m["nombre"] for m in caja_lista.json()] == ["Mesa 1", "Mesa 2", "Mesa 10", "Mesa 22"]


@pytest.mark.rf("RF-050")
def test_tope_rechaza_agregar_mesa_con_409(clientes):
    gerente = clientes["gerente"]
    _plano(gerente)
    assert _llenar_hasta(clientes, MAX_MESAS_POR_SUCURSAL) == MAX_MESAS_POR_SUCURSAL
    r = gerente.post(f"{S}/mesas", json={"pos_x": 100, "pos_y": 100})
    assert r.status_code == 409, r.text
    assert "máximo" in r.json()["detail"].lower() or "maximo" in r.json()["detail"].lower()
    assert "No se agregó ninguna" in r.json()["detail"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,),
        ).fetchone()[0] == MAX_MESAS_POR_SUCURSAL


@pytest.mark.rf("RF-050")
def test_tope_rechaza_lote_con_409(clientes):
    gerente = clientes["gerente"]
    _plano(gerente)
    assert _llenar_hasta(clientes, MAX_MESAS_POR_SUCURSAL - 1) == MAX_MESAS_POR_SUCURSAL - 1
    r = gerente.post(
        f"{S}/mesas/lote",
        json={"mesas": [{"pos_x": 100, "pos_y": 100}, {"pos_x": 200, "pos_y": 100}]},
    )
    assert r.status_code == 409, r.text
    assert "No se agregó ninguna" in r.json()["detail"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,),
        ).fetchone()[0] == MAX_MESAS_POR_SUCURSAL - 1


@pytest.mark.rf("RF-050")
def test_tope_rechaza_fusionar_con_409(clientes):
    gerente = clientes["gerente"]
    _plano(gerente)
    assert _llenar_hasta(clientes, MAX_MESAS_POR_SUCURSAL) == MAX_MESAS_POR_SUCURSAL
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE mesas SET pos_x = 100, pos_y = 100, ancho_cm = 80, alto_cm = 80, activa = true "
            "WHERE empresa_id = %s AND sucursal_id = 'A' AND id IN ('M1', 'M2')",
            (EMP,),
        )
    r = gerente.post(f"{S}/mesas/fusionar", json={"mesa_ids": ["M1", "M2"]})
    assert r.status_code == 409, r.text
    assert "No se agregó ninguna" in r.json()["detail"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,),
        ).fetchone()[0] == MAX_MESAS_POR_SUCURSAL
        assert c.execute(
            "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A' AND cardinality(fusion_de) > 0",
            (EMP,),
        ).fetchone()[0] == 0


@pytest.mark.rf("RF-050")
def test_tope_rechaza_asegurar_con_409(clientes):
    gerente = clientes["gerente"]
    # 100 mesas con ids que no son M1..M100 → asegurar intentaría crear M1..Mn y superar el tope
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("DELETE FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,))
        for i in range(1, MAX_MESAS_POR_SUCURSAL + 1):
            c.execute(
                "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre) VALUES (%s, 'A', %s, %s)",
                (EMP, f"X{i}", f"Extra {i}"),
            )
    r = gerente.post("/cafeteria/sucursales/A/mesas/asegurar", json={"cantidad": 3})
    assert r.status_code == 409, r.text
    assert "No se agregó ninguna" in r.json()["detail"]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        assert c.execute(
            "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,),
        ).fetchone()[0] == MAX_MESAS_POR_SUCURSAL
        assert c.execute(
            "SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A' AND id LIKE 'M%%'",
            (EMP,),
        ).fetchone()[0] == 0


@pytest.mark.rf("RF-050")
def test_sin_configurar_estructura_responde_403(clientes):
    caja = clientes["cajera-a"]
    _plano(clientes["gerente"])
    _llenar_hasta(clientes, 2)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE mesas SET pos_x = 100, pos_y = 100, ancho_cm = 80, alto_cm = 80, activa = true "
            "WHERE empresa_id = %s AND sucursal_id = 'A' AND id IN ('M1', 'M2')",
            (EMP,),
        )
    assert caja.post(f"{S}/mesas", json={"pos_x": 50, "pos_y": 50}).status_code == 403
    assert caja.post(f"{S}/mesas/lote", json={"mesas": [{"pos_x": 50, "pos_y": 50}]}).status_code == 403
    assert caja.post(f"{S}/mesas/fusionar", json={"mesa_ids": ["M1", "M2"]}).status_code == 403
    assert caja.post("/cafeteria/sucursales/A/mesas/asegurar", json={"cantidad": 3}).status_code == 403


@pytest.mark.rf("RF-050")
def test_no_se_repiten_nombres_y_el_salon_lista_cada_mesa_una_vez(clientes):
    gerente = clientes["gerente"]
    _plano(gerente)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("DELETE FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,))
        c.execute(
            "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, activa) VALUES "
            "(%s, 'A', 'M1', 'Mesa 1', 100, 100, true), (%s, 'A', 'M2', 'Mesa 2', 220, 100, true)",
            (EMP, EMP),
        )
    repetida = gerente.post(f"{S}/mesas", json={"pos_x": 340, "pos_y": 100, "nombre": "mesa  1"})
    assert repetida.status_code == 409, repetida.text
    choque = gerente.put(f"{S}/mesas", json={"mesas": [{"mesa_id": "M2", "nombre": "Mesa 1"}]})
    assert choque.status_code == 409, choque.text
    intercambio = gerente.put(
        f"{S}/mesas",
        json={"mesas": [{"mesa_id": "M1", "nombre": "Mesa 2"}, {"mesa_id": "M2", "nombre": "Mesa 1"}]},
    )
    assert intercambio.status_code == 200, intercambio.text
    salon = gerente.get(S)
    assert salon.status_code == 200, salon.text
    mesas = salon.json()["mesas"]
    ids = [m["mesa_id"] for m in mesas]
    nombres = [m["nombre"] for m in mesas]
    assert ids == list(dict.fromkeys(ids))
    assert len({n.casefold() for n in nombres}) == len(nombres)
    assert {m["mesa_id"]: m["nombre"] for m in mesas} == {"M1": "Mesa 2", "M2": "Mesa 1"}


@pytest.mark.rf("RF-050")
def test_agregar_suma_la_siguiente_mesa_en_orden_sin_depender_del_id(clientes):
    """«Agregar» pone UNA mesa más en el salón con el siguiente número libre en orden (Mesa 1, 2, 3…): el nombre no sale del id interno.
    (Distinto de «crear»: `asegurar` deja Mesa 1…N.) Antes, con ids altos (M26) la nueva se llamaba «Mesa 27» aunque faltara la 3."""
    gerente = clientes["gerente"]
    _plano(gerente)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("DELETE FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,))
        c.execute(
            "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, activa) VALUES "
            "(%s, 'A', 'M1', 'Mesa 1', 100, 100, true), (%s, 'A', 'M2', 'Mesa 2', 220, 100, true), (%s, 'A', 'M26', 'Mesa 5', 340, 100, true)",
            (EMP, EMP, EMP),
        )
    una = gerente.post(f"{S}/mesas", json={"pos_x": 100, "pos_y": 300})
    assert una.status_code == 200, una.text
    assert una.json()["nombre"] == "Mesa 3"
    lote = gerente.post(f"{S}/mesas/lote", json={"mesas": [{"pos_x": 220, "pos_y": 300}, {"pos_x": 340, "pos_y": 300}, {"pos_x": 460, "pos_y": 300}]})
    assert lote.status_code == 200, lote.text
    assert [m["nombre"] for m in lote.json()["creadas"]] == ["Mesa 4", "Mesa 6", "Mesa 7"], "salta la 5 que ya existe y sigue en orden"
    # una mesa guardada (inactiva) conserva su número y es la siguiente que «agregar» vuelve a sumar (no se crea otra)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE mesas SET activa = false WHERE empresa_id = %s AND sucursal_id = 'A' AND nombre = 'Mesa 7'", (EMP,))
    otra = gerente.post(f"{S}/mesas", json={"pos_x": 460, "pos_y": 500})
    assert (otra.json()["nombre"], otra.json()["origen"]) == ("Mesa 7", "pendiente")
    siguiente = gerente.post(f"{S}/mesas", json={"pos_x": 580, "pos_y": 500})
    assert (siguiente.json()["nombre"], siguiente.json()["origen"]) == ("Mesa 8", "nueva")


@pytest.mark.rf("RF-050")
def test_agregar_primero_suma_las_pendientes_en_orden_y_solo_despues_crea(clientes):
    """Fadwa tiene pocas mesas: «agregar» pone en el plano las que ya existen y están pendientes (guardadas o sin ubicar), en orden;
    solo cuando no queda ninguna crea una nueva. Antes cada «agregar» creaba una mesa más aunque hubiera otras sin ubicar."""
    gerente = clientes["gerente"]
    _plano(gerente)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("DELETE FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,))
        c.execute(
            "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, activa) VALUES "
            "(%s, 'A', 'M1', 'Mesa 1', 100, 100, true), (%s, 'A', 'M2', 'Mesa 2', NULL, NULL, true), "
            "(%s, 'A', 'M3', 'Mesa 3', 220, 100, false), (%s, 'A', 'M4', 'Mesa 4', NULL, NULL, false)",
            (EMP, EMP, EMP, EMP),
        )
        total0 = c.execute("SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,)).fetchone()[0]
    r1 = gerente.post(f"{S}/mesas", json={"pos_x": 340, "pos_y": 100})
    assert (r1.json()["nombre"], r1.json()["origen"], r1.json()["activa"], r1.json()["pos_x"]) == ("Mesa 2", "pendiente", True, 340)
    r2 = gerente.post(f"{S}/mesas", json={"pos_x": 460, "pos_y": 100})
    assert (r2.json()["nombre"], r2.json()["origen"]) == ("Mesa 3", "pendiente")
    lote = gerente.post(f"{S}/mesas/lote", json={"mesas": [{"pos_x": 100, "pos_y": 300}, {"pos_x": 220, "pos_y": 300}]})
    assert [(m["nombre"], m["origen"]) for m in lote.json()["creadas"]] == [("Mesa 4", "pendiente"), ("Mesa 5", "nueva")]
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        total = c.execute("SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,)).fetchone()[0]
        sin_ubicar = c.execute("SELECT count(*) FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A' AND (NOT activa OR pos_x IS NULL)", (EMP,)).fetchone()[0]
    assert total == total0 + 1, "de 4 mesas, 3 se sumaron y solo 1 se creó"
    assert sin_ubicar == 0
    r3 = gerente.post(f"{S}/mesas", json={"pos_x": 340, "pos_y": 300})
    assert (r3.json()["nombre"], r3.json()["origen"]) == ("Mesa 6", "nueva"), "sin pendientes, crea la siguiente en orden"


@pytest.mark.rf("RF-050")
def test_una_mesa_juntada_no_cuenta_como_pendiente(clientes):
    gerente = clientes["gerente"]
    _plano(gerente)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("DELETE FROM mesas WHERE empresa_id = %s AND sucursal_id = 'A'", (EMP,))
        c.execute(
            "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, pos_x, pos_y, activa, fusionada_en) VALUES "
            "(%s, 'A', 'M1', 'Mesa 1', 100, 100, false, 'M9'), (%s, 'A', 'M9', 'Mesa 1 + 2', 100, 100, true, NULL)",
            (EMP, EMP),
        )
    r = gerente.post(f"{S}/mesas", json={"pos_x": 500, "pos_y": 500})
    assert r.json()["origen"] == "nueva" and r.json()["mesa_id"] not in ("M1", "M9")
