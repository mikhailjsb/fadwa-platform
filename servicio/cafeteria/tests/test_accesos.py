"""Accesos a la cafetería: el súper administrador alcanza toda la funcionalidad y la administración asigna roles por local.
PostgreSQL desechable; datos sintéticos."""
from __future__ import annotations

import pytest

from servicio import accesos
from servicio.cafeteria.tests.test_api import EMP, URL_SERVIDOR, clientes, h  # noqa: F401 - fixtures compartidas
from servicio.core.permisos import Denegado, cargar_actor

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def conexion(clientes):
    import psycopg
    return psycopg.connect(clientes["url"], autocommit=True)


def entrar(clientes, usuario, clave):
    from fastapi.testclient import TestClient
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno
    cliente = TestClient(crear_app(configuracion=cargar_desde_entorno()))
    assert cliente.post("/sesion", json={"usuario": usuario, "clave": clave}).status_code == 200
    return cliente


@pytest.mark.rf("RF-060", "RF-063")
def test_super_admin_recibe_todos_los_roles_en_toda_la_empresa_y_es_idempotente(clientes):
    from servicio import seguridad
    with conexion(clientes) as c:
        uid = seguridad.crear_usuario(c, EMP, "super", "super_admin", "clave-de-prueba-larga-3")
        otro = seguridad.crear_usuario(c, EMP, "otra-caja", "caja", "clave-de-prueba-larga-3")
        assert cargar_actor(c, uid).membresias == ()                     # antes: entra y no ve nada
        agregados = accesos.asegurar_acceso_super_admin(c, EMP)
        assert agregados == len(accesos.ROLES_CAFETERIA) == 9
        actor = cargar_actor(c, uid)
        assert {m.rol for m in actor.membresias} == set(accesos.ROLES_CAFETERIA) and all(m.sucursal_id is None for m in actor.membresias)
        actor.exigir("ver", EMP, "A") and None                            # alcanza cualquier local
        actor.exigir("registrar_pago", EMP, "B")
        assert accesos.asegurar_acceso_super_admin(c, EMP) == 0           # idempotente
        assert cargar_actor(c, otro).membresias == ()                     # nadie más recibe nada
        c.execute("DELETE FROM membresias WHERE usuario_id = %s", (uid,))
        c.execute("DELETE FROM sesiones WHERE usuario_id = %s", (uid,))
        c.execute("DELETE FROM usuarios WHERE id IN (%s, %s)", (uid, otro))


@pytest.mark.rf("RF-060")
def test_administracion_asigna_y_retira_roles_por_local(clientes):
    adm = entrar(clientes, "admin", "clave-de-prueba-larga-1")
    ids = clientes["ids"]
    base = {"usuario_id": ids["cajera-a"], "rol": "bodega", "sucursal_id": "A"}
    r = adm.post("/accesos", json=base)
    assert r.status_code == 200 and r.json()["cambio"] is True and r.json()["exige_segundo_factor"] is False
    assert adm.post("/accesos", json=base).json()["cambio"] is False       # repetir no duplica
    vista = adm.get("/accesos").json()
    cuenta = next(x for x in vista["cuentas"] if x["id"] == ids["cajera-a"])
    assert {"sucursal_id": "A", "rol": "bodega"} in cuenta["accesos"]
    assert {x["id"] for x in vista["locales"]} == {"A", "B"} and "gerencia" in [x["rol"] for x in vista["roles"] if x["exige_segundo_factor"]]
    assert "clave_hash" not in str(vista) and "totp" not in str(vista).replace("segundo_factor", "")
    # el rol nuevo se ve en la cafetería de esa persona
    cajera = clientes["cajera-a"]
    assert "bodega" in cajera.get("/cafeteria/yo").json()["roles"]
    assert adm.post("/accesos/retirar", json=base).json()["cambio"] is True
    assert adm.post("/accesos/retirar", json=base).json()["cambio"] is False
    assert "bodega" not in cajera.get("/cafeteria/yo").json()["roles"]


@pytest.mark.rf("RF-060", "SEC-A04")
def test_validaciones_permisos_y_jerarquia(clientes):
    adm = entrar(clientes, "admin", "clave-de-prueba-larga-1")
    ids = clientes["ids"]
    ok = {"usuario_id": ids["cajera-a"], "sucursal_id": "A"}
    assert adm.post("/accesos", json={**ok, "rol": "dios"}).status_code == 422                        # rol inexistente
    assert adm.post("/accesos", json={**ok, "rol": "caja", "sucursal_id": "ZZ"}).status_code == 422     # local inexistente
    assert adm.post("/accesos", json={**ok, "rol": "caja", "extra": 1}).status_code == 422              # cuerpo cerrado
    assert adm.post("/accesos", json={"usuario_id": "USR-NO-EXISTE", "rol": "caja"}).status_code == 404
    # quien no es administración de plataforma no ve ni cambia accesos
    cajera = clientes["cajera-a"]
    assert cajera.get("/accesos").status_code == 403
    assert cajera.post("/accesos", json={**ok, "rol": "gerencia"}).status_code == 403
    # sin sesión
    from fastapi.testclient import TestClient
    from servicio.aplicacion import crear_app
    from servicio.configuracion import cargar_desde_entorno
    assert TestClient(crear_app(configuracion=cargar_desde_entorno())).get("/accesos").status_code == 401
    # un administrador no se da accesos a sí mismo ni administra a un súper administrador
    with conexion(clientes) as c:
        yo = c.execute("SELECT id FROM usuarios WHERE nombre = 'admin'").fetchone()[0]
        from servicio import seguridad
        sup = seguridad.crear_usuario(c, EMP, "super-j", "super_admin", "clave-de-prueba-larga-3")
    assert adm.post("/accesos", json={"usuario_id": yo, "rol": "gerencia"}).status_code == 403
    assert adm.post("/accesos", json={"usuario_id": sup, "rol": "caja"}).status_code == 403
    with conexion(clientes) as c:
        c.execute("DELETE FROM usuarios WHERE id = %s", (sup,))


@pytest.mark.rf("RF-060")
def test_los_cambios_de_acceso_quedan_en_la_auditoria(clientes):
    adm = entrar(clientes, "admin", "clave-de-prueba-larga-1")
    ids = clientes["ids"]
    adm.post("/accesos", json={"usuario_id": ids["cajera-b"], "rol": "auditoria", "sucursal_id": "B"})
    adm.post("/accesos/retirar", json={"usuario_id": ids["cajera-b"], "rol": "auditoria", "sucursal_id": "B"})
    with conexion(clientes) as c:
        filas = c.execute("SELECT accion, resultado FROM auditoria WHERE recurso LIKE %s ORDER BY creado_en", (f"{ids['cajera-b']}/auditoria/B",)).fetchall()
    assert [f[0] for f in filas] == ["acceso-concedido", "acceso-retirado"]


@pytest.mark.rf("RF-001", "RF-063")
def test_estructura_inicial_crea_empresa_unidad_y_local_sin_inventar_datos_y_es_idempotente(clientes):
    from servicio import estructura
    from servicio.accesos import asegurar_acceso_super_admin
    nueva = "EMP-ARRANQUE-001"
    with conexion(clientes) as c:
        # sin RUT no se inventa nada y el arranque no se rompe
        assert estructura.asegurar_estructura_inicial(c, empresa_id=nueva, nombre="Cafetería X", rut=None, sucursal_id="CENTRO")["estado"] == "omitida"
        assert c.execute("SELECT count(*) FROM empresas WHERE id = %s", (nueva,)).fetchone()[0] == 0
        assert asegurar_acceso_super_admin(c, nueva) == 0                       # antes fallaba con ForeignKeyViolation
        r = estructura.asegurar_estructura_inicial(c, empresa_id=nueva, nombre="Cafetería X", rut="76111222-3", sucursal_id="CENTRO", sucursal_nombre="Centro")
        assert r == {"estado": "ok", "empresa_creada": True, "unidad_creada": True, "sucursal_creada": True}
        assert c.execute("SELECT razon_social FROM empresas WHERE id = %s", (nueva,)).fetchone()[0] == "Cafetería X"
        assert c.execute("SELECT unidad_id, pos_habilitado FROM sucursales WHERE empresa_id = %s AND id = 'CENTRO'", (nueva,)).fetchone() == ("CAFETERIA", True)
        # repetir no cambia ni duplica
        assert estructura.asegurar_estructura_inicial(c, empresa_id=nueva, nombre="OTRO NOMBRE", rut="76111222-3", sucursal_id="CENTRO") == {
            "estado": "ok", "empresa_creada": False, "unidad_creada": False, "sucursal_creada": False}
        assert c.execute("SELECT razon_social FROM empresas WHERE id = %s", (nueva,)).fetchone()[0] == "Cafetería X"
        # un RUT ya usado por otra empresa no se pisa
        assert estructura.asegurar_estructura_inicial(c, empresa_id="EMP-OTRA", nombre="Y", rut="76111222-3", sucursal_id="CENTRO")["estado"] == "omitida"
        # una empresa que ya tiene locales no recibe otro por defecto
        assert estructura.asegurar_estructura_inicial(c, empresa_id=nueva, nombre="X", rut="76111222-3", sucursal_id="OTRO")["sucursal_creada"] is False
        assert c.execute("SELECT count(*) FROM sucursales WHERE empresa_id = %s", (nueva,)).fetchone()[0] == 1
        for t in ("ubicaciones", "sucursales", "unidades_negocio"):
            c.execute(f"DELETE FROM {t} WHERE empresa_id = %s", (nueva,))
        c.execute("DELETE FROM empresas WHERE id = %s", (nueva,))
