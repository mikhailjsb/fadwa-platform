"""Eliminar mesas creadas por error (salón): solo las sin uso; con cuenta abierta, juntadas o con historial se rechaza y se explica."""
from __future__ import annotations

import psycopg
import pytest

from servicio.cafeteria.tests.test_api_cortes_kardex import EMP, URL_SERVIDOR, clientes, h  # noqa: F401

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]

S = "/cafeteria/sucursales/A/salon"


def _crear(clientes, n=3):  # noqa: F811
    r = clientes["gerente"].post(f"{S}/mesas/lote", json={"mesas": [{"pos_x": 100 + 90 * i, "pos_y": 100} for i in range(n)]})
    assert r.status_code == 200, r.text
    return [m["mesa_id"] for m in r.json()["creadas"]]


def _ids_caja(clientes):  # noqa: F811
    return {m["mesa_id"] for m in clientes["cajera-a"].get("/cafeteria/sucursales/A/mesas").json()}


def test_se_elimina_una_mesa_sin_uso_y_desaparece_de_la_caja(clientes):  # noqa: F811
    a, b, c = _crear(clientes)
    assert {a, b, c} <= _ids_caja(clientes)
    r = clientes["gerente"].delete(f"{S}/mesas/{b}")
    assert r.status_code == 200 and r.json()["eliminadas"] == [b]
    assert b not in {m["mesa_id"] for m in r.json()["mesas"]}
    assert b not in _ids_caja(clientes) and {a, c} <= _ids_caja(clientes), "solo se quitó la elegida"
    clientes["gerente"].post(f"{S}/mesas/eliminar", json={"mesa_ids": [a, c]})


def test_se_eliminan_varias_de_una_vez_las_tres_mesas_al_azar(clientes):  # noqa: F811
    ids = _crear(clientes, 3)
    r = clientes["gerente"].post(f"{S}/mesas/eliminar", json={"mesa_ids": ids})
    assert r.status_code == 200, r.text
    assert sorted(r.json()["eliminadas"]) == sorted(ids)
    assert not (set(ids) & _ids_caja(clientes)), "ya no aparecen en la caja"
    assert clientes["gerente"].post(f"{S}/mesas/eliminar", json={"mesa_ids": ids}).status_code == 404, "ya no existen"


def test_el_cajero_no_puede_eliminar_mesas(clientes):  # noqa: F811
    (a,) = _crear(clientes, 1)
    assert clientes["cajera-a"].delete(f"{S}/mesas/{a}").status_code == 403
    assert clientes["cajera-a"].post(f"{S}/mesas/eliminar", json={"mesa_ids": [a]}).status_code == 403
    assert a in _ids_caja(clientes)
    assert clientes["gerente"].delete(f"{S}/mesas/{a}").status_code == 200


def test_con_cuenta_abierta_no_se_elimina_nada_y_se_explica(clientes):  # noqa: F811
    libre, ocupada = _crear(clientes, 2)
    cta = clientes["cajera-a"].post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": ocupada}, headers=h())
    assert cta.status_code == 200, cta.text
    r = clientes["gerente"].post(f"{S}/mesas/eliminar", json={"mesa_ids": [libre, ocupada]})
    assert r.status_code == 409 and "cuenta abierta" in r.json()["detail"] and "No se eliminó nada" in r.json()["detail"]
    assert {libre, ocupada} <= _ids_caja(clientes), "todo o nada: la libre tampoco se eliminó"
    assert clientes["gerente"].delete(f"{S}/mesas/{ocupada}").status_code == 409


def test_con_historial_se_rechaza_y_se_sugiere_guardarla_fuera_del_salon(clientes):  # noqa: F811
    libre, usada = _crear(clientes, 2)
    cta = clientes["cajera-a"].post("/cafeteria/cuentas", json={"sucursal_id": "A", "modalidad": "ordinaria", "mesa_id": usada}, headers=h())
    assert cta.status_code == 200, cta.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:   # la cuenta ya se cerró: queda el historial
        c.execute("UPDATE cuentas SET estado = 'anulada' WHERE empresa_id = %s AND id = %s", (EMP, cta.json()["cuenta_id"]))
    r = clientes["gerente"].post(f"{S}/mesas/eliminar", json={"mesa_ids": [libre, usada]})
    assert r.status_code == 409 and "historial" in r.json()["detail"] and "inactiva" in r.json()["detail"]
    assert {libre, usada} <= _ids_caja(clientes), "con historial no se borra y no arrastra a las demás"
    # lo que sí se puede: guardarla fuera del salón (inactiva) y se oculta de la caja
    ok = clientes["gerente"].put(f"{S}/mesas", json={"mesas": [{"mesa_id": usada, "activa": False}]})
    assert ok.status_code == 200, ok.text
    assert usada not in _ids_caja(clientes)
    assert clientes["gerente"].delete(f"{S}/mesas/{libre}").status_code == 200


def test_validaciones_del_cuerpo(clientes):  # noqa: F811
    g = clientes["gerente"]
    assert g.post(f"{S}/mesas/eliminar", json={"mesa_ids": []}).status_code == 422
    assert g.post(f"{S}/mesas/eliminar", json={"mesa_ids": ["M1"], "otro": 1}).status_code == 422
    assert g.post(f"{S}/mesas/eliminar", json={"mesa_ids": ["M" + str(i) for i in range(41)]}).status_code == 422
    assert g.delete(f"{S}/mesas/NO-EXISTE").status_code == 404
