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


@pytest.mark.rf("RF-010", "RF-050")
def test_importar_carta_desde_el_mantenedor_carga_la_carta_operativa_sin_publicar_y_respeta_permisos(clientes):
    gerente, cajera = clientes["gerente"], clientes["cajera-a"]
    with conexion(clientes) as c:  # el rol gerencia solo opera con segundo factor activo
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (clientes["ids"]["gerente"],))
    # la caja no administra la carta
    assert cajera.post("/cafeteria/sucursales/A/carta/importar").status_code == 403
    # un local ajeno al ámbito no existe para quien no lo tiene
    assert clientes["cajera-b"].post("/cafeteria/sucursales/A/carta/importar").status_code == 404
    r = gerente.post("/cafeteria/sucursales/A/carta/importar")
    assert r.status_code == 200, r.text
    inf = r.json()
    assert inf["publicado"] is False and inf["categorias"] >= 6 and inf["items_activos"] >= 90
    assert inf["creados"]["productos"] >= inf["items_activos"] and inf["creados"]["categorias"] == inf["categorias"]   # los inactivos del snapshot también se cargan (activo = false)
    # la caja del local ya ve los productos con su precio y categoría comercial
    carta = cajera.get("/cafeteria/sucursales/A/carta").json()
    assert len(carta) >= inf["items_activos"] and all(p["precio_clp"] > 0 for p in carta)
    assert all("categoria_id" in p and "categoria" in p for p in carta)
    cats = {p["categoria_id"] for p in carta if p.get("categoria_id")}
    assert len(cats) >= 6
    # idempotente: repetir no duplica ni cambia nada
    otra = gerente.post("/cafeteria/sucursales/A/carta/importar").json()
    assert otra["creados"] == {"categorias": 0, "productos": 0, "variantes": 0} and otra["sin_cambio"]["productos"] == inf["creados"]["productos"]
    assert len(cajera.get("/cafeteria/sucursales/A/carta").json()) == len(carta)


@pytest.mark.rf("RF-050")
def test_mesas_se_crean_desde_el_mantenedor_sin_tocar_las_existentes(clientes):
    gerente, cajera = clientes["gerente"], clientes["cajera-a"]
    with conexion(clientes) as c:
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (clientes["ids"]["gerente"],))
        c.execute("UPDATE mesas SET nombre = 'Terraza' WHERE sucursal_id = 'A' AND id = 'A1'")       # una mesa previa con su propio id y nombre
    assert cajera.post("/cafeteria/sucursales/A/mesas/asegurar", json={"cantidad": 3}).status_code == 403
    assert clientes["cajera-b"].post("/cafeteria/sucursales/A/mesas/asegurar", json={"cantidad": 3}).status_code == 404
    for malo in ({"cantidad": 0}, {"cantidad": 101}, {"cantidad": "3"}, {"cantidad": 3, "x": 1}, {}):
        assert gerente.post("/cafeteria/sucursales/A/mesas/asegurar", json=malo).status_code == 422, malo
    r = gerente.post("/cafeteria/sucursales/A/mesas/asegurar", json={"cantidad": 4})
    assert r.status_code == 200 and r.json()["creadas"] == ["M1", "M2", "M3", "M4"] and r.json()["total"] == 5   # A1 previa + 4
    assert gerente.post("/cafeteria/sucursales/A/mesas/asegurar", json={"cantidad": 4}).json()["creadas"] == []   # idempotente
    nombres = {m["mesa_id"]: m["nombre"] for m in cajera.get("/cafeteria/sucursales/A/mesas").json()}
    assert nombres["A1"] == "Terraza" and nombres["M3"] == "Mesa 3"                                                  # no renombra ni pisa
    assert gerente.post("/cafeteria/sucursales/A/mesas/asegurar", json={"cantidad": 6}).json()["creadas"] == ["M5", "M6"]


@pytest.mark.rf("RF-010", "RF-015")
def test_importar_inventario_carga_insumos_y_recetas_sin_adivinar_y_versiona_la_receta(clientes):
    gerente, cajera = clientes["gerente"], clientes["cajera-a"]
    with conexion(clientes) as c:
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (clientes["ids"]["gerente"],))
    assert gerente.post("/cafeteria/sucursales/A/carta/importar").status_code == 200
    producto = gerente.get("/cafeteria/sucursales/A/carta").json()[0]
    assert cajera.post("/cafeteria/sucursales/A/inventario/importar", json={}).status_code == 403
    assert clientes["cajera-b"].post("/cafeteria/sucursales/A/inventario/importar", json={}).status_code == 404
    for malo in ({"insumos": [{"nombre": "X", "unidad": "g", "costo_referencia_clp": -1}]}, {"recetas": [{"producto": "P", "lineas": []}]},
                 {"recetas": [{"producto": "P", "lineas": [{"insumo": "X", "cantidad": 0}]}]}, {"otro": 1}):
        assert gerente.post("/cafeteria/sucursales/A/inventario/importar", json=malo).status_code == 422, malo
    cuerpo = {"insumos": [{"nombre": "Palta Hass", "unidad": "g", "costo_referencia_clp": "5.44"}, {"nombre": "Pan pita", "unidad": "u"},
                          {"nombre": "Algo raro", "unidad": "bolsa"}, {"nombre": "palta hass", "unidad": "g"}],
              "recetas": [{"producto": producto["nombre"], "lineas": [{"insumo": "Palta Hass", "cantidad": "80"}, {"insumo": "pan pita", "cantidad": 1}]},
                          {"producto": "Producto que no existe", "lineas": [{"insumo": "Palta Hass", "cantidad": 1}]},
                          {"producto": producto["nombre"] + " ", "lineas": [{"insumo": "Insumo fantasma", "cantidad": 1}]}]}
    r = gerente.post("/cafeteria/sucursales/A/inventario/importar", json=cuerpo)
    assert r.status_code == 200, r.text
    inf = r.json()
    assert inf["insumos"]["creados"] == 2
    assert {x["insumo"] for x in inf["insumos"]["rechazados"]} == {"Algo raro", "palta hass"}            # unidad inválida y repetido: no se adivina
    assert inf["recetas"]["creadas"] == 1
    assert {x["motivo"].split(":")[0] for x in inf["recetas"]["rechazadas"]} == {"no está en la carta", "insumos que no existen"}
    with conexion(clientes) as c:
        assert c.execute("SELECT precio_clp FROM producto_versiones WHERE producto_id = %s ORDER BY version DESC LIMIT 1", (producto["producto_id"],)).fetchone()[0] == producto["precio_clp"]
        assert c.execute("SELECT count(*) FROM receta_lineas rl JOIN carta_sucursal cs ON cs.empresa_id = rl.empresa_id AND cs.producto_id = rl.producto_id AND cs.version = rl.version "
                         "WHERE cs.sucursal_id = 'A' AND cs.producto_id = %s", (producto["producto_id"],)).fetchone()[0] == 2
    # idempotente: la misma receta no crea otra versión
    otra = gerente.post("/cafeteria/sucursales/A/inventario/importar", json=cuerpo).json()
    assert otra["recetas"]["creadas"] == 0 and otra["recetas"]["sin_cambio"] == 1 and otra["insumos"]["creados"] == 0 and otra["insumos"]["sin_cambio"] == 2
    # una unidad distinta para un insumo existente no se cambia sola
    cambio = gerente.post("/cafeteria/sucursales/A/inventario/importar", json={"insumos": [{"nombre": "Palta Hass", "unidad": "ml"}]}).json()
    assert "ya existe con unidad g" in cambio["insumos"]["rechazados"][0]["motivo"]


@pytest.mark.rf("RF-050", "RF-011")
def test_plano_del_salon_ubicar_mover_y_guardar_distribuciones_con_limites_y_cuentas_abiertas(clientes):
    gerente, cajera = clientes["gerente"], clientes["cajera-a"]
    with conexion(clientes) as c:
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (clientes["ids"]["gerente"],))
    base = "/cafeteria/sucursales/A/salon"
    # quien ve el local ve el plano; cambiarlo es de quien configura; un local ajeno no existe
    assert cajera.get(base).status_code == 200
    assert cajera.put(base + "/plano", json={"ancho_cm": 450, "alto_cm": 900}).status_code == 403
    assert clientes["cajera-b"].get(base).status_code == 404
    for malo in ({"ancho_cm": 100, "alto_cm": 900}, {"ancho_cm": 450}, {"ancho_cm": 450, "alto_cm": 900, "x": 1},
                 {"ancho_cm": 450, "alto_cm": 900, "elementos": [{"tipo": "dragon", "nombre": "x", "x": 0, "y": 0, "ancho": 50, "alto": 50}]},
                 {"ancho_cm": 450, "alto_cm": 900, "elementos": [{"tipo": "zona", "nombre": "Patio", "x": 0, "y": 0, "ancho": 100, "alto": 100, "color": "fucsia"}]}):
        assert gerente.put(base + "/plano", json=malo).status_code == 422, malo
    plano = {
        "ancho_cm": 620, "alto_cm": 1140,
        "elementos": [
            {"tipo": "zona", "nombre": "Rincón cultural y espera", "x": 320, "y": 50, "ancho": 290, "alto": 280, "color": "terracota_suave", "rotacion": 0},
            {"tipo": "meson_l", "nombre": "Mesón tipo L", "x": 310, "y": 360, "ancho": 106, "alto": 280, "rotacion": 0, "color": "menta"},
            {"tipo": "vitrina_dulces", "nombre": "Vitrina dulces árabes", "x": 420, "y": 370, "ancho": 90, "alto": 180},
            {"tipo": "estacion_cafe_turco", "nombre": "Estación café turco", "x": 510, "y": 640, "ancho": 70, "alto": 70},
            {"tipo": "vajillero_cultural", "nombre": "Vajillero cultural", "x": 565, "y": 360, "ancho": 45, "alto": 140},
            {"tipo": "alfombra_kilim", "nombre": "Alfombra kilim", "x": 340, "y": 80, "ancho": 200, "alto": 160, "color": "terracota_suave"},
            {"tipo": "banca_kilim", "nombre": "Banca kilim", "x": 340, "y": 255, "ancho": 160, "alto": 55, "color": "arena"},
            {"tipo": "mesa_baja_arabe", "nombre": "Mesa baja árabe", "x": 390, "y": 120, "ancho": 80, "alto": 80},
            {"tipo": "farol_arabe", "nombre": "Farol árabe", "x": 250, "y": 150, "ancho": 35, "alto": 35, "color": "arena"},
            {"tipo": "olivo_terracota", "nombre": "Olivo", "x": 25, "y": 200, "ancho": 45, "alto": 45, "color": "menta"},
            {"tipo": "samovar_te", "nombre": "Samovar", "x": 512, "y": 720, "ancho": 55, "alto": 55},
            {"tipo": "puerta_acceso", "nombre": "Acceso interior", "x": 40, "y": 0, "ancho": 140, "alto": 20},
            {"tipo": "muro", "nombre": "Muro", "x": 600, "y": 100, "ancho": 20, "alto": 200},
            {"tipo": "cafe_turco", "nombre": "Café turco legado", "x": 100, "y": 800, "ancho": 70, "alto": 70},
            {"tipo": "carro_cafe", "nombre": "Carro de café", "x": 200, "y": 800, "ancho": 60, "alto": 80, "color": "lino"},
        ],
    }
    guardado = gerente.put(base + "/plano", json=plano).json()["elementos"]
    assert guardado[0]["nombre"] == "Rincón cultural y espera" and guardado[0]["color"] == "terracota_suave"
    assert guardado[1]["tipo"] == "meson_l" and guardado[1]["color"] == "menta"
    assert guardado[2]["tipo"] == "vitrina_dulces" and guardado[3]["tipo"] == "estacion_cafe_turco"
    assert guardado[4]["tipo"] == "vajillero_cultural" and guardado[5]["tipo"] == "alfombra_kilim"
    assert guardado[6]["tipo"] == "banca_kilim" and guardado[7]["tipo"] == "mesa_baja_arabe"
    assert guardado[8]["tipo"] == "farol_arabe" and guardado[9]["tipo"] == "olivo_terracota"
    assert guardado[10]["tipo"] == "samovar_te" and guardado[11]["tipo"] == "puerta_acceso"
    assert guardado[12]["tipo"] == "muro" and guardado[13]["tipo"] == "cafe_turco"  # compatibilidad con planos previos
    with conexion(clientes) as c:   # esta prueba cubre CREAR con forma, asientos y nombre propios: sin mesas pendientes que «agregar» sumaría
        c.execute("UPDATE mesas SET activa = true, pos_x = 520, pos_y = 10 WHERE empresa_id = %s AND sucursal_id = 'A' AND (NOT activa OR pos_x IS NULL)", (EMP,))
    # mesas: crear, ubicar y mover; todo o nada
    m1 = gerente.post(base + "/mesas", json={"pos_x": 100, "pos_y": 100, "forma": "redonda", "asientos": 4}).json()
    m2 = gerente.post(base + "/mesas", json={"pos_x": 200, "pos_y": 100, "nombre": "Terraza 1"}).json()
    assert m1["mesa_id"] != m2["mesa_id"] and m1["forma"] == "redonda" and m2["nombre"] == "Terraza 1"
    assert gerente.post(base + "/mesas", json={"pos_x": 600, "pos_y": 100}).status_code == 422        # se sale del local (ancho 620 cm)
    assert cajera.post(base + "/mesas", json={"pos_x": 100, "pos_y": 100}).status_code == 403
    r = gerente.put(base + "/mesas", json={"mesas": [{"mesa_id": m1["mesa_id"], "pos_x": 150, "pos_y": 300, "rotacion": 45}]})
    assert r.status_code == 200 and next(m for m in r.json()["mesas"] if m["mesa_id"] == m1["mesa_id"])["pos_x"] == 150
    malo = gerente.put(base + "/mesas", json={"mesas": [{"mesa_id": m2["mesa_id"], "pos_x": 10, "pos_y": 10}, {"mesa_id": m1["mesa_id"], "pos_x": 9999, "pos_y": 10}]})
    assert malo.status_code == 422                                                                    # una mala invalida el lote: la otra tampoco se movió
    vista = {m["mesa_id"]: m for m in cajera.get(base).json()["mesas"]}
    assert (vista[m2["mesa_id"]]["pos_x"], vista[m2["mesa_id"]]["pos_y"]) == (200, 100)
    for malo in ([{"mesa_id": "NO-EXISTE", "pos_x": 1, "pos_y": 1}], [{"mesa_id": m1["mesa_id"], "pos_x": 1}],
                 [{"mesa_id": m1["mesa_id"]}, {"mesa_id": m1["mesa_id"]}], [{"mesa_id": m1["mesa_id"], "forma": "triangulo"}]):
        assert gerente.put(base + "/mesas", json={"mesas": malo}).status_code in (404, 422), malo
    # una mesa con cuenta abierta no se guarda fuera del salón
    cuenta = cajera.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": m1["mesa_id"]}, headers=h()).json()["cuenta_id"]
    assert gerente.put(base + "/mesas", json={"mesas": [{"mesa_id": m1["mesa_id"], "activa": False}]}).status_code == 409
    # distribuciones: guardar «Normal», cambiar a «Evento», volver
    normal = gerente.post(base + "/distribuciones", json={"nombre": "Normal"}).json()
    assert normal["reemplazo"] is False and normal["mesas"] >= 2
    gerente.put(base + "/mesas", json={"mesas": [{"mesa_id": m2["mesa_id"], "pos_x": 300, "pos_y": 500, "activa": False}, {"mesa_id": m1["mesa_id"], "pos_x": 20, "pos_y": 600}]})
    assert next(m for m in cajera.get("/cafeteria/sucursales/A/mesas").json() if m["mesa_id"] == m1["mesa_id"])      # la caja sigue viendo la mesa con cuenta
    assert m2["mesa_id"] not in [m["mesa_id"] for m in cajera.get("/cafeteria/sucursales/A/mesas").json()]          # y no ve la guardada
    evento = gerente.post(base + "/distribuciones", json={"nombre": "Evento"}).json()
    otra = gerente.post(base + "/distribuciones", json={"nombre": "Normal"}).json()                               # mismo nombre: reemplaza
    assert otra["reemplazo"] is True and otra["id"] == normal["id"]
    gerente.post(base + "/distribuciones", json={"nombre": "Normal"})
    aplicada = gerente.post(base + f"/distribuciones/{evento['id']}/aplicar")
    assert aplicada.status_code == 200 and aplicada.json()["omitidas"] == []
    assert cajera.post(base + f"/distribuciones/{evento['id']}/aplicar").status_code == 403
    assert gerente.post(base + "/distribuciones/NO/aplicar").status_code == 404
    assert gerente.delete(base + f"/distribuciones/{evento['id']}").status_code == 200 and gerente.delete(base + f"/distribuciones/{evento['id']}").status_code == 404
    listado = cajera.get(base).json()
    assert [d["nombre"] for d in listado["distribuciones"]] == ["Normal"] and listado["plano"]["ancho_cm"] == 620
    # aplicar una distribución que guarda fuera una mesa con cuenta abierta: se informa y la deja activa
    import json as _json
    with conexion(clientes) as c:
        foto = c.execute("SELECT mesas FROM distribuciones_salon WHERE id = %s", (normal["id"],)).fetchone()[0]
        for g in foto:
            if g["mesa_id"] == m1["mesa_id"]:
                g["activa"] = False
        c.execute("UPDATE distribuciones_salon SET mesas = %s::jsonb WHERE id = %s", (_json.dumps(foto), normal["id"]))
    r = gerente.post(base + f"/distribuciones/{normal['id']}/aplicar").json()
    assert [o["motivo"] for o in r["omitidas"]] == ["tiene una cuenta abierta"]
    assert next(m for m in r["mesas"] if m["mesa_id"] == m1["mesa_id"])["activa"] is True and cuenta


@pytest.mark.rf("RF-050", "RF-011")
def test_agregar_varias_mesas_juntar_y_separar_sin_tocar_cuentas_abiertas(clientes):
    gerente, cajera = clientes["gerente"], clientes["cajera-a"]
    with conexion(clientes) as c:
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (clientes["ids"]["gerente"],))
    base = "/cafeteria/sucursales/A/salon"
    gerente.put(base + "/plano", json={"ancho_cm": 900, "alto_cm": 900})
    with conexion(clientes) as c:   # esta prueba cubre CREAR con forma, asientos y nombre propios: sin mesas pendientes que «agregar» sumaría
        c.execute("UPDATE mesas SET activa = true, pos_x = 800, pos_y = 10 WHERE empresa_id = %s AND sucursal_id = 'A' AND (NOT activa OR pos_x IS NULL)", (EMP,))
    # varias mesas de una vez, todo o nada
    lote = gerente.post(base + "/mesas/lote", json={"mesas": [{"pos_x": 0, "pos_y": 600, "asientos": 4}, {"pos_x": 100, "pos_y": 600}, {"pos_x": 200, "pos_y": 600, "nombre": "Barra 1"}]})
    assert lote.status_code == 200 and len(lote.json()["creadas"]) == 3
    a, b, c3 = [m["mesa_id"] for m in lote.json()["creadas"]]
    assert len({a, b, c3}) == 3 and lote.json()["creadas"][2]["nombre"] == "Barra 1"
    assert gerente.post(base + "/mesas/lote", json={"mesas": [{"pos_x": 0, "pos_y": 0}, {"pos_x": 9000, "pos_y": 0}]}).status_code == 422
    assert gerente.post(base + "/mesas/lote", json={"mesas": []}).status_code == 422
    assert cajera.post(base + "/mesas/lote", json={"mesas": [{"pos_x": 0, "pos_y": 0}]}).status_code == 403
    antes = len(cajera.get(base).json()["mesas"])
    # juntar: ocupa el rectángulo que cubre a todas, suma asientos y deja guardadas las originales
    r = gerente.post(base + "/mesas/fusionar", json={"mesa_ids": [a, b]})
    assert r.status_code == 200, r.text
    union = r.json()["mesa"]
    assert (union["pos_x"], union["pos_y"], union["ancho_cm"], union["alto_cm"]) == (0, 600, 180, 80) and union["asientos"] == 6 and union["fusion_de"] == [a, b]
    assert union["forma"] == "rectangular" and union["activa"] is True and len(cajera.get(base).json()["mesas"]) == antes + 1
    en_caja = [m["mesa_id"] for m in cajera.get("/cafeteria/sucursales/A/mesas").json()]
    assert union["mesa_id"] in en_caja and a not in en_caja and b not in en_caja            # la caja ve la unida, no las originales
    originales = {m["mesa_id"]: m for m in r.json()["mesas"]}
    assert originales[a]["activa"] is False and originales[a]["fusionada_en"] == union["mesa_id"] and originales[a]["pos_x"] == 0       # recuerdan dónde estaban
    # reglas
    assert gerente.post(base + "/mesas/fusionar", json={"mesa_ids": [a]}).status_code == 422                 # al menos dos
    assert gerente.post(base + "/mesas/fusionar", json={"mesa_ids": [a, c3]}).status_code == 422              # una ya está guardada
    assert gerente.post(base + "/mesas/fusionar", json={"mesa_ids": [c3, c3]}).status_code == 422
    assert gerente.post(base + "/mesas/fusionar", json={"mesa_ids": [c3, "NO"]}).status_code == 404
    assert cajera.post(base + "/mesas/fusionar", json={"mesa_ids": [c3, union["mesa_id"]]}).status_code == 403
    lejos = gerente.post(base + "/mesas", json={"pos_x": 800, "pos_y": 0}).json()["mesa_id"]
    assert gerente.post(base + "/mesas/fusionar", json={"mesa_ids": [c3, lejos]}).status_code == 422          # demasiado separadas
    # una mesa con cuenta abierta no se junta ni se separa
    cuenta = cajera.post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": c3}, headers=h()).json()["cuenta_id"]
    assert gerente.post(base + "/mesas/fusionar", json={"mesa_ids": [c3, union["mesa_id"]]}).status_code == 409
    cajera.post(f"/cafeteria/cuentas/{cuenta}/cancelar", json={"motivo": "prueba"}, headers=h())
    # separar: vuelven las originales y la unida se guarda
    assert gerente.post(base + f"/mesas/{a}/separar").status_code == 422                                      # no es una unión
    s = gerente.post(base + f"/mesas/{union['mesa_id']}/separar")
    assert s.status_code == 200
    m = {x["mesa_id"]: x for x in s.json()["mesas"]}
    assert m[a]["activa"] and m[b]["activa"] and m[a]["fusionada_en"] is None and m[union["mesa_id"]]["activa"] is False
    assert (m[a]["pos_x"], m[b]["pos_x"]) == (0, 100)
    assert gerente.post(base + f"/mesas/{union['mesa_id']}/separar").status_code == 422                       # ya está separada
    assert gerente.post(base + "/mesas/NO/separar").status_code == 404
