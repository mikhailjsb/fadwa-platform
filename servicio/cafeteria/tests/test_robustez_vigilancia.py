"""Robustez de la vigilancia de mercado: candado, corridas colgadas, retención, avisos por fuente y verificación de staging."""
from __future__ import annotations

import importlib.util
import json
import uuid
from datetime import date, timedelta
from pathlib import Path

import psycopg
import pytest

from servicio.cafeteria import vigilancia_mercado as vm
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.cafeteria.vistas_mercado import VistasMercado

db = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_el_candado_es_exclusivo_entre_conexiones_y_se_libera(c, url, sucursal):  # noqa: F811
    with psycopg.connect(url[0], autocommit=True) as otra:
        with vm.candado(c) as primero:
            assert primero is True
            with vm.candado(otra) as segundo:
                assert segundo is False, "una segunda revisión (manual o de otra instancia) no debe correr a la vez"
        with vm.candado(otra) as despues:
            assert despues is True, "al terminar, el candado queda libre"


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_una_corrida_en_curso_de_hace_horas_se_cierra_como_interrumpida(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    viejo, reciente = f"VIG-{uuid.uuid4().hex[:8]}", f"VIG-{uuid.uuid4().hex[:8]}"
    c.execute("INSERT INTO mi_vigilancia_corridas (empresa_id, id, iniciada_en, disparada_por, estado) VALUES (%s, %s, now() - interval '3 hours', 'x', 'en_curso')", (EMP, viejo))
    c.execute("INSERT INTO mi_vigilancia_corridas (empresa_id, id, iniciada_en, disparada_por, estado) VALUES (%s, %s, now() - interval '2 minutes', 'x', 'en_curso')", (EMP, reciente))
    assert vm.cerrar_corridas_colgadas(mi, EMP) >= 1
    est = dict(c.execute("SELECT id, estado FROM mi_vigilancia_corridas WHERE id = ANY(%s)", ([viejo, reciente],)).fetchall())
    assert est[viejo] == "fallida" and est[reciente] == "en_curso", "solo la colgada se cierra; la reciente puede seguir corriendo"
    assert c.execute("SELECT resumen->>'interrumpida', terminada_en IS NOT NULL FROM mi_vigilancia_corridas WHERE id = %s", (viejo,)).fetchone() == ("true", True)


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_la_retencion_borra_el_texto_vencido_y_conserva_hash_enlace_y_senal(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    comp = mi.registrar_competidor(admin, EMP, f"Retención {uuid.uuid4().hex[:6]}", "cafeteria", "Chillán", clave=k())
    f = mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://ret-{uuid.uuid4().hex[:6]}.example/c", "api_oficial", "Equipo", "Carta pública",
                            retencion_dias=30, uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=90), clave=k())
    mi.aprobar_fuente(ger, EMP, f["fuente_id"], "carta pública aprobada")
    r = mi.ejecutar_recoleccion(admin, EMP, f["fuente_id"], items=[{"referencia_externa": "a", "texto": "Latte grande $3500", "enlace": "https://x.example/a"},
                                                                     {"referencia_externa": "b", "texto": "Kuchen $3700", "enlace": "https://x.example/b"}], http_status=200)
    mi.registrar_senal(admin, EMP, r["observaciones"][0], {"categoria": "Cafés", "producto_nombre": "Latte", "canal": "web_publica", "tipo_precio": "regular",
                                                          "precio_clp": 3500, "variante_tamano": "grande", "extractor_version": "t", "confianza": 0.9})
    c.execute("UPDATE mi_observaciones SET capturado_en = now() - interval '31 days' WHERE id = %s", (r["observaciones"][0],))   # vencida
    c.execute("UPDATE mi_observaciones SET capturado_en = now() - interval '5 days' WHERE id = %s", (r["observaciones"][1],))    # vigente
    assert vm.purgar_retencion(mi, EMP) >= 1
    vieja = c.execute("SELECT texto_minimo, enlace, contenido_sha256 FROM mi_observaciones WHERE id = %s", (r["observaciones"][0],)).fetchone()
    nueva = c.execute("SELECT texto_minimo FROM mi_observaciones WHERE id = %s", (r["observaciones"][1],)).fetchone()
    assert vieja[0] is None and vieja[1] == "https://x.example/a" and len(vieja[2]) == 64, "se borra el texto; quedan enlace y hash"
    assert nueva[0] == "Kuchen $3700", "dentro del plazo no se toca"
    assert c.execute("SELECT precio_clp FROM mi_senales WHERE observacion_id = %s", (r["observaciones"][0],)).fetchone() == (3500,), "la historia de precios se conserva"
    assert vm.purgar_retencion(mi, EMP) == 0, "idempotente"


@pytest.mark.postgres
@pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")
def test_la_certificacion_muestra_por_que_fallo_cada_fuente(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    comp = mi.registrar_competidor(admin, EMP, f"Aviso {uuid.uuid4().hex[:6]}", "cafeteria", "Chillán", clave=k())
    f = mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://aviso-{uuid.uuid4().hex[:6]}.example/c", "web_publica", "Equipo", "Carta pública",
                            uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=90), clave=k())
    mi.aprobar_fuente(ger, EMP, f["fuente_id"], "carta pública aprobada")
    c.execute("INSERT INTO mi_vigilancia_corridas (empresa_id, id, disparada_por, estado, resumen, iniciada_en) VALUES (%s, %s, 'x', 'parcial', %s::jsonb, now() + interval '1 minute')",
              (EMP, f"VIG-{uuid.uuid4().hex[:8]}", json.dumps({"errores": [f"fuente {f['fuente_id']}: robots.txt de la fuente no permite la consulta automática", "descubrimiento cafeteria: x"]})))
    fila = [x for x in VistasMercado(c).posicion_mercado(actor(c, "u-ger"), EMP, sucursal)["fuentes"] if x["fuente_id"] == f["fuente_id"]][0]
    assert fila["nota"] == "sin_datos" and "robots.txt" in fila["ultimo_aviso"]


def _cargar_script():
    spec = importlib.util.spec_from_file_location("verificar_staging", Path(__file__).resolve().parents[3] / "scripts" / "verificar_staging.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_verificar_staging_detecta_version_equivocada_y_rutas_no_desplegadas(capsys):
    vs = _cargar_script()

    def despliegue(version, rutas_faltantes=()):
        def consulta(url, metodo="GET", espera=15.0):
            if url.endswith("/version"):
                return 200, json.dumps({"version": version}).encode()
            if any(url.endswith(r) for r in rutas_faltantes):
                return 404, b""
            return (200 if url.endswith(("/readiness", "/login")) else 401), b""
        return consulta

    ok = vs.verificar("https://api.x", "https://front.x", "0.12.0", despliegue("0.12.0"))
    assert all(v for v, _ in ok) and len(ok) == len(vs.RUTAS_API) + 2
    mala = vs.verificar("https://api.x", "https://front.x", "0.12.0", despliegue("0.11.0", ("/posicion",)))
    fallas = [t for v, t in mala if not v]
    assert any("versión de la API: 0.11.0" in t for t in fallas) and any("/posicion" in t for t in fallas) and len(fallas) == 2
    caida = vs.verificar("https://api.x", None, "0.12.0", lambda u, m="GET", e=15.0: (0, b""))
    assert not any(v for v, _ in caida), "sin respuesta no es correcto"
