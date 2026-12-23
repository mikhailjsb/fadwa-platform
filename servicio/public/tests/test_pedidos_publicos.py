"""Pedidos públicos (RF-050, RF-004): idempotencia, precio de la revisión publicada, cocina real.

Reutiliza la base y la app de test_api_publica. Con pago online obligatorio (#221) el QR y la
comanda solo aparecen tras confirmar el pago.
"""
from __future__ import annotations

import json
import uuid

import psycopg
import pytest

from servicio.public.tests.test_api_publica import (  # noqa: F401  (fixture reutilizada)
    EMP, TOKEN, _assert_sin_secretos, _auth, _publicar_revision, clientes,
)

pytestmark = [pytest.mark.postgres]

TELEFONO = "+56912345678"


def _post(clientes, cuerpo, clave=None, auth=True):
    cuerpo = dict(cuerpo)
    if isinstance(cuerpo.get("items"), list):
        cuerpo.setdefault("name", "Cliente")
        cuerpo.setdefault("phone", TELEFONO)
    headers = _auth() if auth else {}
    if clave is not False:
        headers["Idempotency-Key"] = clave or uuid.uuid4().hex
    return clientes["cliente"].post("/api/v1/public/orders", json=cuerpo, headers=headers)


def _liberar(clientes, token: str) -> dict:
    from servicio.public.pedidos import PedidosPublicos
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        cuenta = c.execute(
            "SELECT cuenta_id FROM pedidos_publicos WHERE empresa_id = %s AND token = %s",
            (EMP, token),
        ).fetchone()[0]
        return PedidosPublicos(c).liberar_tras_pago(EMP, cuenta)


def _codigo_tras_pago(clientes, token: str) -> str:
    _liberar(clientes, token)
    return clientes["cliente"].get(f"/api/v1/public/orders/{token}", headers=_auth()).json()["pickupCode"]


@pytest.fixture(scope="module", autouse=True)
def _revision(clientes):
    _publicar_revision(clientes, motivo="carta para pedidos")


@pytest.mark.rf("RF-050", "RF-004")
def test_pedido_exige_bearer_y_clave(clientes):
    assert _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}, auth=False).status_code == 401
    assert _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}, clave=False).status_code == 400


@pytest.mark.rf("RF-050", "RF-004")
def test_misma_clave_no_duplica_y_distinto_cuerpo_da_409(clientes):
    cuerpo = {"items": [{"id": "espresso", "quantity": 2}], "name": "Ana"}
    r1 = _post(clientes, cuerpo, clave="orden-1")
    assert r1.status_code == 202, r1.text
    r2 = _post(clientes, cuerpo, clave="orden-1")
    assert r2.status_code == 202 and r2.json() == r1.json()
    r3 = _post(clientes, {"items": [{"id": "espresso", "quantity": 3}]}, clave="orden-1")
    assert r3.status_code == 409
    with psycopg.connect(clientes["url"]) as c:
        assert c.execute("SELECT count(*) FROM pedidos_publicos").fetchone()[0] == 1
        assert c.execute("SELECT count(*) FROM cuentas WHERE abierta_por = 'servicio:landing'").fetchone()[0] == 1
    body = r1.json()
    _assert_sin_secretos(body)
    assert body["status"] == "pendiente_pago" and body["total"] == 4400
    assert "pickupCode" not in body


@pytest.mark.rf("RF-050", "RF-010")
def test_precio_sale_de_la_revision_publicada_no_de_la_carta_operativa(clientes):
    from servicio.cafeteria.operacion import Nucleo
    from servicio.core.permisos import cargar_actor

    antes = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        n = Nucleo(c)
        n.publicar_producto(cargar_actor(c, clientes["ger_id"]), EMP, "espresso", "Espresso", 9900, "barra",
                            {"cafe": 9}, ["CENTRO"])
    despues = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()
    assert despues["total"] == antes["total"] != 9900  # operativo subió, el público sigue en su revisión
    _publicar_revision(clientes, motivo="publica 9900")
    ultimo = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()
    assert ultimo["total"] == 9900 and ultimo["catalogRevision"] > despues["catalogRevision"]


@pytest.mark.rf("RF-050")
def test_pedido_llega_a_la_comanda_real_y_se_sigue_por_token(clientes):
    r = _post(clientes, {"items": [{"id": "espresso", "quantity": 2}]})
    token = r.json()["orderToken"]
    with psycopg.connect(clientes["url"]) as c:
        fila = c.execute(
            "SELECT cu.id, cu.total_clp, cu.pagado_clp FROM pedidos_publicos p JOIN cuentas cu "
            "ON cu.empresa_id = p.empresa_id AND cu.id = p.cuenta_id WHERE p.token = %s", (token,)).fetchone()
        cuenta, total, pagado = fila
        assert pagado == 0 and total == r.json()["total"]
        # Sin pago: no entra a cocina.
        assert c.execute("SELECT count(*) FROM comandas WHERE cuenta_id = %s AND estacion = 'barra'", (cuenta,)).fetchone()[0] == 0
        assert c.execute("SELECT count(*) FROM unidades_consumo WHERE cuenta_id = %s AND estado = 'registrada'", (cuenta,)).fetchone()[0] == 2
        assert c.execute("SELECT count(*) FROM outbox_eventos WHERE agregado_id = %s AND tipo = 'PedidoPublicoRecibido'", (cuenta,)).fetchone()[0] == 1
    seg = clientes["cliente"].get(f"/api/v1/public/orders/{token}", headers=_auth())
    assert seg.status_code == 200
    assert seg.json()["status"] == "pendiente_pago"
    assert "pickupCode" not in seg.json()
    assert seg.json()["items"] == [{"id": "espresso", "title": "Espresso", "quantity": 2}]
    _assert_sin_secretos(seg.json())
    assert "cuenta" not in json.dumps(seg.json()).lower()
    _liberar(clientes, token)
    with psycopg.connect(clientes["url"]) as c:
        assert c.execute("SELECT count(*) FROM comandas WHERE cuenta_id = %s AND estacion = 'barra'", (cuenta,)).fetchone()[0] == 1
        assert c.execute("SELECT count(*) FROM unidades_consumo WHERE cuenta_id = %s AND estado = 'enviada'", (cuenta,)).fetchone()[0] == 2
    assert clientes["cliente"].get(f"/api/v1/public/orders/{token}", headers=_auth()).json()["status"] == "en_preparacion"
    # Avanza la cocina: preparada → listo.
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE unidades_consumo SET estado = 'preparada' WHERE cuenta_id = %s", (cuenta,))
    assert clientes["cliente"].get(f"/api/v1/public/orders/{token}", headers=_auth()).json()["status"] == "listo"


@pytest.mark.rf("RF-050", "RF-002")
def test_token_desconocido_o_sin_bearer(clientes):
    assert clientes["cliente"].get("/api/v1/public/orders/inventado", headers=_auth()).status_code == 404
    assert clientes["cliente"].get("/api/v1/public/orders/inventado").status_code == 401


@pytest.mark.rf("RF-050")
def test_pedidos_invalidos_no_crean_nada(clientes):
    with psycopg.connect(clientes["url"]) as c:
        antes = c.execute("SELECT count(*) FROM cuentas").fetchone()[0]
    malos = [
        {"items": []},
        {"items": [{"id": "no-existe", "quantity": 1}]},
        {"items": [{"id": "espresso", "quantity": 0}]},
        {"items": [{"id": "espresso", "quantity": 99}]},
        {"items": [{"id": "espresso", "quantity": 1}], "email": "a@b.cl"},   # PII no admitida
        {"items": [{"id": "espresso", "quantity": 1}], "total": 1},          # el cliente no manda montos
    ]
    for cuerpo in malos:
        assert _post(clientes, cuerpo).status_code == 422, cuerpo
    with psycopg.connect(clientes["url"]) as c:
        assert c.execute("SELECT count(*) FROM cuentas").fetchone()[0] == antes


@pytest.mark.rf("RF-050")
def test_producto_agotado_se_rechaza(clientes):
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE carta_sucursal SET disponible = false WHERE producto_id = 'espresso'")
    try:
        assert _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).status_code == 422
    finally:
        with psycopg.connect(clientes["url"], autocommit=True) as c:
            c.execute("UPDATE carta_sucursal SET disponible = true WHERE producto_id = 'espresso'")


@pytest.mark.rf("RF-050", "RF-002")
def test_mesa_en_claro_ya_no_existe_en_el_contrato(clientes):
    """ADR-0020: el id de mesa suelto se rechaza; la mesa solo entra con QR firmado y PIN (ver test_mesa_qr.py)."""
    r = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}], "mesaId": "M1"})
    assert r.status_code == 422
    assert "mesaId" in json.dumps(r.json()) or "solo admite" in json.dumps(r.json())


@pytest.mark.rf("RF-050")
def test_tokens_son_opacos_y_distintos(clientes):
    a = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()["orderToken"]
    b = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()["orderToken"]
    assert a != b and len(a) >= 30


@pytest.mark.rf("RF-052", "SDD-17", "CA-17.02")
def test_ca_17_02_dos_sucursales_con_carta_distinta_enrutan_y_concilian_en_su_local(clientes):
    """SDD-17 CA-17.02: dos sucursales con carta distinta; el pedido web va al local correcto y se concilia."""
    from servicio.cafeteria.operacion import Nucleo
    from servicio.core.permisos import cargar_actor

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) "
            "VALUES (%s, 'NORTE', 'CAFETERIA', 'Local Norte', true) ON CONFLICT DO NOTHING", (EMP,),
        )
        n = Nucleo(c)
        ger = cargar_actor(c, clientes["ger_id"])
        n.publicar_producto(ger, EMP, "matcha-norte", "Matcha Norte", 4800, "barra", {}, ["NORTE"])
        n.publicar_catalogo_publico(ger, EMP, "NORTE", "carta inicial norte", clave=uuid.uuid4().hex)

    # Cada sucursal expone su propia carta publicada.
    cat_centro = clientes["cliente"].get("/api/v1/public/catalog", headers=_auth())
    cat_norte = clientes["cliente"].get("/api/v1/public/catalog?branch=NORTE", headers=_auth())
    assert cat_centro.status_code == 200 and cat_norte.status_code == 200
    ids_centro = {i["id"] for cat in cat_centro.json()["categories"] for i in cat["items"]}
    ids_norte = {i["id"] for cat in cat_norte.json()["categories"] for i in cat["items"]}
    assert "matcha-norte" in ids_norte and "matcha-norte" not in ids_centro
    assert "espresso" in ids_centro and "espresso" not in ids_norte

    # Sucursal inexistente da 404.
    assert clientes["cliente"].get("/api/v1/public/catalog?branch=INEXISTENTE", headers=_auth()).status_code == 404

    # Pedido web con ?branch=NORTE entra en la cuenta y comanda de NORTE, nunca en CENTRO.
    headers = {**_auth(), "Idempotency-Key": uuid.uuid4().hex}
    r_norte = clientes["cliente"].post(
        "/api/v1/public/orders?branch=NORTE",
        json={"items": [{"id": "matcha-norte", "quantity": 2}], "name": "Camila", "phone": "+56912345678"},
        headers=headers,
    )
    assert r_norte.status_code == 202 and r_norte.json()["total"] == 9600
    tok = r_norte.json()["orderToken"]
    with psycopg.connect(clientes["url"]) as c:
        row = c.execute(
            "SELECT p.sucursal_id, cu.sucursal_id, cu.total_clp FROM pedidos_publicos p "
            "JOIN cuentas cu ON cu.empresa_id = p.empresa_id AND cu.id = p.cuenta_id WHERE p.token = %s",
            (tok,),
        ).fetchone()
        assert row == ("NORTE", "NORTE", 9600)
    # Producto exclusivo de NORTE se rechaza al pedirlo en CENTRO.
    assert _post(clientes, {"items": [{"id": "matcha-norte", "quantity": 1}]}).status_code == 422


# ---------------------------------------------------------------- código de retiro y QR (contrato 0.6.0)
def _caja(clientes, usuario="cajera"):
    from fastapi.testclient import TestClient
    c = TestClient(clientes["app"])
    assert c.post("/sesion", json={"usuario": usuario, "clave": "clave-de-prueba-larga-2"}).status_code == 200
    return c


@pytest.mark.rf("RF-050", "RF-004")
def test_el_pedido_trae_un_codigo_de_retiro_corto_sin_letras_ambiguas_y_distinto_del_token(clientes):
    import re
    r = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]})
    cuerpo = r.json()
    assert "pickupCode" not in cuerpo and cuerpo["status"] == "pendiente_pago"
    codigo = _codigo_tras_pago(clientes, cuerpo["orderToken"])
    assert re.fullmatch(r"[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{5}", codigo), codigo
    assert len(codigo) == 5 and len(cuerpo["orderToken"]) >= 32 and codigo != cuerpo["orderToken"]
    seg = clientes["cliente"].get(f"/api/v1/public/orders/{cuerpo['orderToken']}", headers=_auth()).json()
    assert seg["pickupCode"] == codigo


@pytest.mark.rf("RF-050", "RF-004")
def test_los_codigos_de_un_local_no_se_repiten_y_el_mismo_pedido_no_cambia_de_codigo(clientes):
    clave = uuid.uuid4().hex
    a = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}, clave=clave).json()
    b = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}, clave=clave).json()
    assert a == b
    tokens = [_post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()["orderToken"] for _ in range(25)]
    codigos = {_codigo_tras_pago(clientes, t) for t in tokens}
    assert len(codigos) == 25
    with psycopg.connect(clientes["url"]) as c:
        assert c.execute("SELECT count(*) - count(DISTINCT codigo_retiro) FROM pedidos_publicos WHERE codigo_retiro IS NOT NULL").fetchone()[0] == 0


@pytest.mark.rf("RF-050")
def test_una_colision_de_codigo_se_resuelve_con_otro_codigo(clientes, monkeypatch):
    from servicio.public import pedidos
    primero = _codigo_tras_pago(clientes, _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()["orderToken"])
    secuencia = iter([primero, primero, "ZZZZ2"])
    monkeypatch.setattr(pedidos, "nuevo_codigo_retiro", lambda: next(secuencia))
    token = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()["orderToken"]
    assert _codigo_tras_pago(clientes, token) == "ZZZZ2"


@pytest.mark.rf("RF-050")
def test_el_qr_del_retiro_solo_lo_entrega_a_quien_tiene_el_token_y_es_un_svg(clientes):
    token = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()["orderToken"]
    cl = clientes["cliente"]
    bloqueado = cl.get(f"/api/v1/public/orders/{token}/pickup-qr", headers=_auth())
    assert bloqueado.status_code == 409
    assert bloqueado.json()["detail"]["codigo"] == "pago_pendiente"
    _liberar(clientes, token)
    r = cl.get(f"/api/v1/public/orders/{token}/pickup-qr", headers=_auth())
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg+xml") and r.text.lstrip().startswith(("<?xml", "<svg"))
    assert r.headers["cache-control"] == "no-store"
    assert cl.get(f"/api/v1/public/orders/{token}/pickup-qr").status_code == 401
    assert cl.get("/api/v1/public/orders/token-que-no-existe/pickup-qr", headers=_auth()).status_code == 404


@pytest.mark.rf("RF-050", "RF-002")
def test_el_mostrador_encuentra_el_pedido_por_codigo_en_su_local_y_acepta_como_se_escribe_o_escanea(clientes):
    pedido = _post(clientes, {"items": [{"id": "espresso", "quantity": 2}], "name": "Ana"}).json()
    codigo = _codigo_tras_pago(clientes, pedido["orderToken"])
    caja = _caja(clientes)
    for escrito in (codigo, codigo.lower(), f" {codigo[:2]}-{codigo[2:]} ", f"FADWA:{codigo}"):
        r = caja.get(f"/cafeteria/sucursales/CENTRO/pedidos-web/{escrito}")
        assert r.status_code == 200, (escrito, r.text)
    d = r.json()
    assert d["codigo"] == codigo and d["items"] == [{"title": "Espresso", "quantity": 2}] and d["total_clp"] == pedido["total"] == d["por_cobrar_clp"]
    assert d["estado"] == "en_preparacion" and d["nombre"].startswith("Pedido web") and d["cuenta_id"].startswith("CTA")
    assert pedido["orderToken"] not in json.dumps(d)


@pytest.mark.rf("RF-050", "RF-002")
def test_busqueda_por_codigo_validaciones_permisos_y_aislamiento(clientes):
    codigo = _codigo_tras_pago(clientes, _post(clientes, {"items": [{"id": "espresso", "quantity": 1}]}).json()["orderToken"])
    caja = _caja(clientes)
    assert caja.get("/cafeteria/sucursales/CENTRO/pedidos-web/ZZZZ9").status_code == 404
    for mal in ("ABC", "ABCDEF1", "OI01L", "%20%20"):
        assert caja.get(f"/cafeteria/sucursales/CENTRO/pedidos-web/{mal}").status_code == 422, mal
    assert caja.get("/cafeteria/sucursales/OTRO/pedidos-web/" + codigo).status_code == 404
    from fastapi.testclient import TestClient
    assert TestClient(clientes["app"]).get(f"/cafeteria/sucursales/CENTRO/pedidos-web/{codigo}").status_code == 401


@pytest.mark.rf("RF-050", "RF-002")
def test_panel_de_pedidos_web_lista_los_abiertos_del_local_sin_token_y_alimenta_el_contador(clientes):
    caja = _caja(clientes)
    antes = caja.get("/cafeteria/sucursales/CENTRO/estaciones/resumen").json()["web"]
    pedido = _post(clientes, {"items": [{"id": "espresso", "quantity": 1}], "name": "Luz"}).json()
    lista = caja.get("/cafeteria/sucursales/CENTRO/pedidos-web")
    assert lista.status_code == 200
    mio = [p for p in lista.json() if p["cuenta_id"] and p["nombre"].startswith("Pedido web Luz")]
    assert len(mio) >= 1
    assert mio[-1]["estado"] == "pendiente_pago" and mio[-1]["codigo"] is None and mio[-1]["por_cobrar_clp"] == pedido["total"]
    assert pedido["orderToken"] not in lista.text and "token" not in mio[-1]
    # Sin pago no alimenta el contador de cocina.
    medio = caja.get("/cafeteria/sucursales/CENTRO/estaciones/resumen").json()["web"]
    assert medio["por_preparar"] == antes["por_preparar"]
    _liberar(clientes, pedido["orderToken"])
    despues = caja.get("/cafeteria/sucursales/CENTRO/estaciones/resumen").json()["web"]
    assert despues["por_preparar"] == antes["por_preparar"] + 1
    assert caja.get("/cafeteria/sucursales/OTRO/pedidos-web").status_code == 404
    from fastapi.testclient import TestClient
    assert TestClient(clientes["app"]).get("/cafeteria/sucursales/CENTRO/pedidos-web").status_code == 401


@pytest.mark.rf("RF-050")
def test_la_migracion_0144_se_revierte_y_se_vuelve_a_aplicar():
    import os
    from pathlib import Path
    from servicio.migracion import DIRECTORIO_MIGRACIONES, aplicar_migraciones
    from servicio.public.tests.test_api_publica import URL_SERVIDOR, _url
    if not URL_SERVIDOR:
        pytest.skip("define DATABASE_URL_TEST (servidor PostgreSQL)")
    nombre = f"fadwa_rev44_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre)) as c:
            assert c.execute("SELECT count(*) FROM information_schema.columns WHERE table_name = 'pedidos_publicos' AND column_name = 'codigo_retiro'").fetchone() == (1,)
            c.execute((Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0144_pedidos_publicos_codigo_retiro.sql").read_text(encoding="utf-8"))
            c.commit()
            assert c.execute("SELECT count(*) FROM information_schema.columns WHERE table_name = 'pedidos_publicos' AND column_name = 'codigo_retiro'").fetchone() == (0,)
        assert aplicar_migraciones(_url(nombre)) == ["0144_pedidos_publicos_codigo_retiro"]
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


@pytest.mark.rf("RF-050")
def test_la_migracion_0145_del_salon_se_revierte_conserva_las_mesas_y_se_vuelve_a_aplicar():
    from pathlib import Path
    from servicio.migracion import DIRECTORIO_MIGRACIONES, aplicar_migraciones
    from servicio.public.tests.test_api_publica import URL_SERVIDOR, _url
    if not URL_SERVIDOR:
        pytest.skip("define DATABASE_URL_TEST (servidor PostgreSQL)")
    nombre = f"fadwa_rev45_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre)) as c:
            tablas = lambda: {t for (t,) in c.execute("SELECT table_name FROM information_schema.tables WHERE table_name IN ('planos_salon', 'distribuciones_salon')").fetchall()}
            assert tablas() == {"planos_salon", "distribuciones_salon"}
            assert c.execute("SELECT count(*) FROM information_schema.columns WHERE table_name = 'mesas' AND column_name IN ('pos_x', 'pos_y', 'activa', 'forma')").fetchone() == (4,)
            c.execute((Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0145_salon_plano_y_distribuciones.sql").read_text(encoding="utf-8"))
            c.commit()
            assert tablas() == set()
            assert c.execute("SELECT count(*) FROM information_schema.columns WHERE table_name = 'mesas' AND column_name IN ('pos_x', 'pos_y', 'activa', 'forma')").fetchone() == (0,)
            assert c.execute("SELECT count(*) FROM information_schema.columns WHERE table_name = 'mesas' AND column_name IN ('id', 'nombre')").fetchone() == (2,)   # la mesa sigue
        assert aplicar_migraciones(_url(nombre)) == ["0145_salon_plano_y_distribuciones"]
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


@pytest.mark.rf("RF-050")
def test_la_migracion_0146_de_fusion_de_mesas_se_revierte_y_se_vuelve_a_aplicar():
    from pathlib import Path
    from servicio.migracion import DIRECTORIO_MIGRACIONES, aplicar_migraciones
    from servicio.public.tests.test_api_publica import URL_SERVIDOR, _url
    if not URL_SERVIDOR:
        pytest.skip("define DATABASE_URL_TEST (servidor PostgreSQL)")
    nombre = f"fadwa_rev46_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre)) as c:
            cols = lambda: c.execute("SELECT count(*) FROM information_schema.columns WHERE table_name = 'mesas' AND column_name IN ('fusion_de', 'fusionada_en')").fetchone()[0]
            assert cols() == 2
            c.execute((Path(DIRECTORIO_MIGRACIONES) / "reversiones" / "0146_mesas_fusion.sql").read_text(encoding="utf-8"))
            c.commit()
            assert cols() == 0
        assert aplicar_migraciones(_url(nombre)) == ["0146_mesas_fusion"]
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def test_normalizar_codigo_de_retiro_unidad():
    from servicio.public.pedidos import normalizar_codigo_retiro as n
    assert n("k7qm2") == "K7QM2" and n(" k7-qm2 ") == "K7QM2" and n("FADWA:K7QM2") == "K7QM2" and n("fadwa k7qm2") == "K7QM2"
    for malo in ("", "K7QM", "K7QM22", "K7QMO", "K7QM1", "K7QML", "K7QMI", None, 12345, "K7Q M!"):
        assert n(malo) is None, malo
