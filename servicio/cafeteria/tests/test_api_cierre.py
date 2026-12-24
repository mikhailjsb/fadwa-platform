"""Rutas del cierre estructurado: roles, cuerpos inválidos, subida de evidencia (multipart) y descarga sin tocar, CSV de propinas."""
from __future__ import annotations

import uuid

import pytest

from servicio.cafeteria.tests.test_api_cortes_kardex import EMP, clientes, h  # noqa: F401
from servicio.cafeteria.tests.test_api_cortes_kardex import URL_SERVIDOR

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]

PNG = b"\x89PNG\r\n\x1a\n" + b"voucher" * 50


def _turno(caja):
    return caja.post("/cafeteria/caja/A/turnos", json={"fondo_inicial_clp": 10000}, headers=h()).json()["turno_id"]


def test_las_rutas_del_cierre_por_rol_y_con_validacion(clientes):  # noqa: F811
    caja, ger = clientes["cajera-a"], clientes["gerente"]
    turno = _turno(caja)
    base = f"/cafeteria/cierre/turnos/{turno}"
    e = caja.get(base)
    assert e.status_code == 200 and e.json()["efectivo"]["fondo_inicial_clp"] == 10000
    assert [c["nombre"] for c in caja.get("/cafeteria/cierre/A/conceptos").json()][:3] == ["Crédito", "Débito", "Prepago"]
    # Montos: la cajera anota; una corrección sin motivo se rechaza con 422.
    r = caja.put(f"{base}/partidas", json={"partidas": [{"concepto_id": "propina_efectivo", "monto_clp": 1500}]})
    assert r.status_code == 200, r.text
    assert caja.put(f"{base}/partidas", json={"partidas": [{"concepto_id": "propina_efectivo", "monto_clp": 1800}]}).status_code == 422
    assert caja.put(f"{base}/partidas", json={"partidas": [{"concepto_id": "propina_efectivo", "monto_clp": 1800}], "nota": "recuento"}).status_code == 200
    assert caja.put(f"{base}/partidas", json={"partidas": []}).status_code == 422
    assert caja.put(f"{base}/partidas", json={"partidas": [{"concepto_id": "propina_efectivo", "monto_clp": 1}], "otra": 1}).status_code == 422
    # Mantenedor: la cajera no lo toca; gerencia sí.
    assert caja.put("/cafeteria/cierre/conceptos/fundacion", json={"nombre": "X"}).status_code == 403
    assert ger.put("/cafeteria/cierre/conceptos/fundacion", json={"nombre": "La Fundación"}).json()["nombre"] == "La Fundación"
    assert ger.put("/cafeteria/cierre/conceptos/Mal Id", json={"nombre": "X"}).status_code in (404, 422)
    assert caja.put("/cafeteria/cierre/plantillas/cierre", json={"papel": "a4"}).status_code == 403
    p = ger.put("/cafeteria/cierre/plantillas/cierre", json={"papel": "termico58", "pie": ["Gracias"]})
    assert p.status_code == 200 and p.json()["papel"] == "termico58"
    assert caja.get("/cafeteria/cierre/A/plantillas/cierre").json()["pie"] == ["Gracias"]
    assert ger.put("/cafeteria/cierre/plantillas/cierre", json={"papel": "carta"}).status_code == 422
    # Personas y propinas del mes.
    personal = caja.get("/cafeteria/cierre/A/personal").json()
    ids = [x["usuario_id"] for x in personal]
    assert ids and caja.put(f"{base}/personas", json={"usuario_ids": ids[:1]}).status_code == 200
    mes = e.json()["turno"]["fecha_negocio"][:7]
    csv = ger.get(f"/cafeteria/cierre/A/propinas?mes={mes}&formato=csv")
    assert csv.status_code == 200 and csv.text.startswith("﻿") and "1800" in csv.text and "attachment" in csv.headers["content-disposition"]
    assert ger.get("/cafeteria/cierre/A/propinas?mes=2026-13").status_code == 422
    assert ger.get(f"/cafeteria/cierre/A/propinas?mes={mes}").json()["total_clp"] == 1800


def test_la_evidencia_sube_y_baja_identica_por_http(clientes):  # noqa: F811
    caja, ger = clientes["cajera-a"], clientes["gerente"]
    r = caja.get("/cafeteria/caja/A/estado").json()
    turno = (r.get("turno") or {}).get("turno_id") or _turno(caja)
    ruta = f"/cafeteria/cierre/turnos/{turno}/evidencias"
    ok = caja.post(ruta, files={"archivo": ("cierre.png", PNG, "image/png")}, data={"tipo": "voucher_resumen", "nota": "tal como salió"})
    assert ok.status_code == 200, ok.text
    eid = ok.json()["evidencia_id"]
    bajada = ger.get(f"{ruta}/{eid}")
    assert bajada.status_code == 200 and bajada.content == PNG and bajada.headers["content-type"] == "image/png"
    assert bajada.headers["cache-control"] == "no-store" and bajada.headers["x-content-type-options"] == "nosniff"
    assert caja.post(ruta, files={"archivo": ("a.exe", b"MZ", "application/x-msdownload")}, data={"tipo": "voucher_resumen"}).status_code == 422
    assert caja.post(ruta, files={"archivo": ("a.png", PNG, "image/png")}, data={"tipo": "inventado"}).status_code == 422
    assert caja.get(f"{ruta}/{uuid.uuid4().hex}").status_code == 404


def test_leer_voucher_por_http_guarda_la_foto_aunque_la_lectura_este_apagada(clientes, monkeypatch):  # noqa: F811
    from servicio import vision
    monkeypatch.setattr(vision, "proveedor_configurado", lambda *a, **k: None)
    caja, ger = clientes["cajera-a"], clientes["gerente"]
    turno = (caja.get("/cafeteria/caja/A/estado").json().get("turno") or {}).get("turno_id") or _turno(caja)
    r = caja.post(f"/cafeteria/cierre/turnos/{turno}/leer-voucher", files={"archivo": ("v.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["leido"] is False and cuerpo["partidas"] == [] and "no está activa" in cuerpo["avisos"][0]
    bajada = ger.get(f"/cafeteria/cierre/turnos/{turno}/evidencias/{cuerpo['evidencia_id']}")
    assert bajada.status_code == 200 and bajada.content == PNG, "la foto quedó guardada tal cual aunque no se pudo leer"
    assert caja.post(f"/cafeteria/cierre/turnos/{turno}/leer-voucher", files={"archivo": ("v.exe", b"MZ", "application/x-msdownload")}).status_code == 422
    assert caja.get("/cafeteria/cierre/lectura-voucher").json()["activa"] is False
