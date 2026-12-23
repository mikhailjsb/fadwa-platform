"""Posición de mercado: dónde está Fadwa frente a la competencia, con cobertura y certificación de fuentes (SDD-14, CA-14.03/04)."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest

from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.operacion import Nucleo
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.cafeteria.vistas_mercado import VistasMercado, _es_atipico
from servicio.core.permisos import Denegado

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _competidor(c, mi, nombre, precios, *, estado="aprobada", url_publica=None):  # noqa: F811
    """Un competidor con una fuente y señales aprobadas. `precios`: [(producto, variante, categoria, precio)]."""
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    comp = mi.registrar_competidor(admin, EMP, nombre, "cafeteria", "Chillán", url_publica=url_publica, clave=k())
    f = mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://{uuid.uuid4().hex[:8]}.example/carta", "api_oficial", "Equipo", "Carta pública",
                            uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=90), cuota_diaria_items=400, clave=k())
    if estado == "aprobada":
        mi.aprobar_fuente(ger, EMP, f["fuente_id"], "carta pública aprobada")
    if precios:
        r = mi.ejecutar_recoleccion(admin, EMP, f["fuente_id"], items=[{"referencia_externa": f"p{i}", "texto": f"{p[0]} {p[1] or ''} {p[3]}"} for i, p in enumerate(precios)],
                                    http_status=200)
        for oid, (prod, var, cat, precio) in zip(r["observaciones"], precios):
            s = {"categoria": cat, "producto_nombre": prod, "canal": "web_publica", "tipo_precio": "regular", "precio_clp": precio,
                 "extractor_version": "test", "confianza": 0.9}
            if var:
                s["variante_tamano"] = var
            mi.registrar_senal(admin, EMP, oid, s)
    return comp["competidor_id"], f["fuente_id"]


def _fadwa(c, suc, nombre, precio):  # noqa: F811
    n, ger = Nucleo(c), actor(c, "u-ger")
    pid = f"p-{uuid.uuid4().hex[:8]}"
    c.execute("INSERT INTO insumos (empresa_id, id, nombre, unidad, costo_referencia_clp) VALUES (%s, %s, %s, 'g', 30) ON CONFLICT DO NOTHING", (EMP, f"i-{pid}", "Insumo"))
    n.publicar_producto(ger, EMP, pid, nombre, precio, "barra", {f"i-{pid}": 18}, [suc])


@pytest.mark.rf("RF-079")
def test_posicion_por_producto_y_tamano_con_solidez_y_atipicos(c, sucursal):  # noqa: F811
    mi, v = InteligenciaMercado(c), VistasMercado(c)
    sfx = uuid.uuid4().hex[:5]
    # El esquema de pruebas se comparte entre casos: se usan productos propios de este caso para no mezclar.
    cap, lat = f"Capuccino{sfx}", f"Latte{sfx}"
    for i, precio in enumerate((3600, 4100, 3300, 3900)):
        _competidor(c, mi, f"Café A{i}{sfx}", [(cap, "grande", "Cafés", precio)])
    for i, precio in enumerate((2800, 3000)):
        _competidor(c, mi, f"Café B{i}{sfx}", [(lat, "chico", "Cafés", precio)])
    _competidor(c, mi, f"Pastelería C{sfx}", [(f"Kuchen{sfx}", None, "Pastelería", 3700), (f"Alfajor{sfx}", None, "Pastelería", 30800)])
    r = v.posicion_mercado(actor(c, "u-ger"), EMP, sucursal)
    por = {(f["producto"], f["variante"]): f for f in r["filas"]}

    fila = por[(cap, "grande")]
    assert fila["competidores"] == 4 and fila["solidez"] == "solida" and fila["comparable"]
    assert (fila["minimo_clp"], fila["mediana_clp"], fila["maximo_clp"]) == (3300, 3750, 4100)
    assert [d["precio_clp"] for d in fila["detalle"]] == [3300, 3600, 3900, 4100], "cada competidor aparece con su fuente y fecha"
    assert fila["posicion"] == "sin_precio_fadwa"

    assert por[(lat, "chico")]["solidez"] == "baja"
    kuchen = por[(f"Kuchen{sfx}", None)]
    assert kuchen["comparable"] is False and kuchen["solidez"] == "insuficiente", "sin tamaño no entra al benchmark equivalente (CA-14.03)"
    assert (f"Alfajor{sfx}", None) not in por and r["excluidos_por_atipicos"] >= 1, "una torta entera de $30.800 no se mezcla con porciones"
    # lo comparable y sólido va primero
    assert r["filas"][0]["comparable"] and r["filas"][0]["solidez"] in ("solida", "baja")


@pytest.mark.rf("RF-079")
def test_posicion_contra_la_carta_de_fadwa_y_hallazgos(c, sucursal):  # noqa: F811
    mi, v = InteligenciaMercado(c), VistasMercado(c)
    sfx = uuid.uuid4().hex[:5]
    nombre = f"Capuchino{sfx}"
    for i, precio in enumerate((3600, 4100, 3300, 3900)):
        _competidor(c, mi, f"Café D{i}{sfx}", [("Capuccino", "grande", "Cafés", precio)])
    _fadwa(c, sucursal, "Capuchino Grande", 4500)         # = Capuccino, grande (equivalente aunque se escriba distinto)
    _fadwa(c, sucursal, "Latte Chico", 2500)
    r = v.posicion_mercado(actor(c, "u-ger"), EMP, sucursal)
    fila = [f for f in r["filas"] if f["producto"] == "Capuccino" and f["variante"] == "grande"][0]
    assert fila["fadwa_precio_clp"] == 4500 and fila["diferencia_vs_mediana_pct"] > 7 and fila["posicion"] == "sobre"
    h = [x for x in r["hallazgos"] if x["producto"] == "Capuccino"]
    assert h and h[0]["tipo"] == "sobre" and "Fadwa cobra $4.500" in h[0]["texto"] and "3 o más" not in h[0]["texto"]
    assert r["informativo"] is True and r["modifica_precios"] is False


@pytest.mark.rf("RF-079")
def test_cobertura_dice_por_que_faltan_competidores_y_certifica_las_fuentes(c, sucursal):  # noqa: F811
    mi, v = InteligenciaMercado(c), VistasMercado(c)
    sfx = uuid.uuid4().hex[:5]
    _competidor(c, mi, f"Con precios {sfx}", [("Latte", "grande", "Cafés", 3500)])
    _competidor(c, mi, f"Aprobada sin precios {sfx}", [])
    _competidor(c, mi, f"Pendiente {sfx}", [], estado="pendiente")
    mi.registrar_competidor(actor(c, "u-admin"), EMP, f"Solo Facebook {sfx}", "cafeteria", "Chillán", url_publica="https://facebook.com/solo", clave=k())
    mi.registrar_competidor(actor(c, "u-admin"), EMP, f"Sin web {sfx}", "cafeteria", "Chillán", clave=k())
    r = v.posicion_mercado(actor(c, "u-ger"), EMP, sucursal)
    cob, m = r["cobertura"], r["cobertura"]["sin_precios_por_motivo"]
    assert cob["con_precios"] >= 1 and cob["competidores_conocidos"] >= 5 and 0 < cob["cobertura_pct"] < 100
    assert m["fuente_sin_precios_legibles"] >= 1 and m["fuente_pendiente_de_aprobacion"] >= 1
    assert m["solo_red_social_o_delivery"] >= 1 and m["sin_sitio_web"] >= 1
    notas = {f["competidor"]: f["nota"] for f in r["fuentes"]}
    assert notas[f"Aprobada sin precios {sfx}"] == "sin_datos" and notas[f"Pendiente {sfx}"] == "sin_aprobar"
    assert notas[f"Con precios {sfx}"] == "C", "1 solo precio: nota C, no certifica una fuente pobre"


def test_atipicos_y_permiso(c, sucursal):  # noqa: F811
    base = {"variante": None, "categoria": "Cafés", "precio_clp": 3500}
    assert not _es_atipico(base)
    assert _es_atipico({**base, "precio_clp": 12_800}), "una bolsa de café no es una taza"
    assert _es_atipico({**base, "categoria": "Venta de café", "precio_clp": 9_900})
    assert not _es_atipico({**base, "categoria": "Pastelería", "variante": "12 porciones", "precio_clp": 26_400}), "con tamaño explícito se compara"
    assert _es_atipico({**base, "categoria": "Pastelería", "precio_clp": 30_800})
    with pytest.raises(Denegado):
        VistasMercado(c).posicion_mercado(actor(c, "u-caja"), EMP, sucursal)
