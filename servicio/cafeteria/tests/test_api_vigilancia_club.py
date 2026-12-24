"""Rutas HTTP de la vigilancia de mercado, la actividad de competidores y el CSV de socios (#249).
Comprueba lo que la lógica sola no cubre: permisos por rol, cuerpo inválido, cabeceras y datos enmascarados."""
from __future__ import annotations

import psycopg
import pytest

from servicio.cafeteria.tests.test_api_cortes_kardex import EMP, URL_SERVIDOR, clientes  # noqa: F401

pytestmark = [pytest.mark.postgres,
              pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]

M = "/cafeteria/mercado"


def test_vigilancia_ejecutar_exige_permiso_y_valida_el_cuerpo(clientes):  # noqa: F811
    caja, ger = clientes["cajera-a"], clientes["gerente"]
    assert caja.post(f"{M}/vigilancia/ejecutar", json={"descubrir": False}).status_code == 403
    assert ger.post(f"{M}/vigilancia/ejecutar", json={"descubrir": False, "otro": 1}).status_code == 422, "campos desconocidos se rechazan"
    assert ger.post(f"{M}/vigilancia/ejecutar", json={"descubrir": "si"}).status_code == 422, "descubrir es booleano estricto"
    r = ger.post(f"{M}/vigilancia/ejecutar", json={"descubrir": False})
    assert r.status_code in (200, 202), r.text
    d = r.json()
    if r.status_code == 202:
        assert d.get("job_id") and d.get("aceptado") is True
        job = None
        for _ in range(80):
            j = ger.get(f"{M}/jobs/{d['job_id']}")
            assert j.status_code == 200, j.text
            job = j.json()
            if job["estado"] in ("ok", "parcial", "fallida"):
                break
            import time
            time.sleep(0.05)
        assert job and job["estado"] in ("ok", "parcial", "fallida"), job
    else:
        assert d["fuentes_sincronizadas"] == 0 and d["errores"] == [] and "fuentes_pendientes_de_aprobacion" in d


def test_aprobar_descubiertas_exige_permiso_y_motivo(clientes):  # noqa: F811
    caja, ger = clientes["cajera-a"], clientes["gerente"]
    assert caja.post(f"{M}/fuentes/aprobar-descubiertas", json={"motivo": "motivo suficiente"}).status_code == 403
    assert ger.post(f"{M}/fuentes/aprobar-descubiertas", json={"motivo": "corto"[:4]}).status_code == 422
    assert ger.post(f"{M}/fuentes/aprobar-descubiertas", json={"motivo": "motivo suficiente", "x": 1}).status_code == 422
    r = ger.post(f"{M}/fuentes/aprobar-descubiertas", json={"motivo": "sitios comerciales públicos revisados"})
    assert r.status_code == 200 and r.json() == {"aprobadas": 0, "rechazadas": [], "fuente_ids": []}


def test_actividad_del_competidor_permisos_y_404(clientes):  # noqa: F811
    assert clientes["cajera-a"].get(f"{M}/competidores/COMP-X/actividad").status_code == 403
    assert clientes["gerente"].get(f"{M}/competidores/COMP-NO-EXISTE/actividad").status_code == 404


def test_csv_de_socios_permisos_cabeceras_y_datos_enmascarados(clientes):  # noqa: F811
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE fidelizacion_socios SET telefono_e164 = '+56912345678', run_normalizado = '12345678-5' "
                  "WHERE empresa_id = %s AND id = 'SOC-1'", (EMP,))
    url = "/cafeteria/fidelizacion/socios/exportar.csv"
    assert clientes["cajera-a"].get(url).status_code == 403
    r = clientes["gerente"].get(url)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"] and "socios_club_fadwa" in r.headers["content-disposition"]
    assert r.headers["cache-control"] == "no-store" and r.headers["x-content-type-options"] == "nosniff"
    texto = r.content.decode("utf-8")
    assert texto.startswith("﻿"), "BOM para que Excel lea los acentos"
    assert "puntos vigentes" in texto and "Dalal Prueba" in texto
    assert "12345678" not in texto and "+56912345678" not in texto, "ni el teléfono ni el RUN completos"
    assert "****5678" in texto and "****6785" in texto





def test_estado_de_vigilancia_y_de_vencimientos_por_http(clientes):  # noqa: F811
    caja, ger = clientes["cajera-a"], clientes["gerente"]
    assert caja.get(f"{M}/vigilancia/estado").status_code == 403
    r = ger.get(f"{M}/vigilancia/estado")
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) >= {"habilitada", "horarios", "proxima_franja", "ultima_recoleccion", "fuentes", "recolecciones_24h", "senales", "ultimo_error"}
    assert d["horarios"] == ["09:00", "16:00"] and set(d["recolecciones_24h"]) == {"ejecutada", "diferida", "fallida", "suspendida"}
    url = "/cafeteria/fidelizacion/vencimientos/estado"
    assert caja.get(url).status_code == 403
    v = ger.get(url)
    assert v.status_code == 200, v.text
    assert set(v.json()) >= {"habilitado", "hora", "proxima", "ultimo_vencimiento", "puntos_vencidos_24h", "puntos_vencidos_sin_descontar"}


def test_posicion_de_mercado_por_http(clientes):  # noqa: F811
    caja, ger = clientes["cajera-a"], clientes["gerente"]
    assert caja.get(f"{M}/posicion?sucursal_id=A").status_code == 403
    r = ger.get(f"{M}/posicion?sucursal_id=A")
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) >= {"filas", "hallazgos", "cobertura", "fuentes", "regla", "excluidos_por_atipicos", "modifica_precios"}
    assert d["modifica_precios"] is False and d["regla"] == {"en_rango_pct": 7.0, "minimo_competidores_para_afirmar": 3}
    assert set(d["cobertura"]["sin_precios_por_motivo"]) == {"sin_sitio_web", "solo_red_social_o_delivery", "fuente_pendiente_de_aprobacion",
                                                              "fuente_sin_precios_legibles", "fuente_suspendida_o_revocada"}
    assert ger.get(f"{M}/posicion?sucursal_id=" + "x" * 81).status_code == 422, "sucursal acotada a 80 caracteres"


def test_revisar_ahora_responde_409_si_ya_hay_una_revision_en_curso(clientes):  # noqa: F811
    from servicio.cafeteria import vigilancia_mercado as vm
    ger = clientes["gerente"]
    with psycopg.connect(clientes["url"], autocommit=True) as otra:
        assert otra.execute("SELECT pg_try_advisory_lock(%s)", (vm._CANDADO,)).fetchone()[0]   # el hilo o una persona ya está revisando
        try:
            r = ger.post(f"{M}/vigilancia/ejecutar", json={"descubrir": False})
            assert r.status_code == 409 and "revisión en curso" in r.json()["detail"]
        finally:
            otra.execute("SELECT pg_advisory_unlock(%s)", (vm._CANDADO,))
    r2 = ger.post(f"{M}/vigilancia/ejecutar", json={"descubrir": False})
    assert r2.status_code in (200, 202), "liberado el candado, vuelve a funcionar"


def test_vista_previa_de_fuente_por_http(clientes):  # noqa: F811
    assert clientes["cajera-a"].get(f"{M}/fuentes/FNT-X/vista-previa").status_code == 403
    assert clientes["gerente"].get(f"{M}/fuentes/FNT-NO-EXISTE/vista-previa").status_code == 404

