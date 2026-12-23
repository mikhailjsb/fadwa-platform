"""Vistas de solo lectura de la inteligencia de mercado (estado de fuentes, comparativa, alertas, informe). Datos sintéticos; solo con DATABASE_URL_TEST."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

_ZONA_CL = ZoneInfo("America/Santiago")


def _hoy_chile() -> date:
    """Fecha civil de Chile (igual que VistasMercado); evita flake UTC 21:00–24:00 CLT."""
    return datetime.now(_ZONA_CL).date()

from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.tests.test_abastecimiento import EMP, URL_SERVIDOR, actor, c, k, sucursal, url  # noqa: F401 - fixtures compartidas
from servicio.cafeteria.vistas_mercado import VistasMercado, informe_a_csv
from servicio.core.permisos import Denegado, NoEncontrado

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _senal(mi, adm, obs, producto, precio, dias_atras, tipo="regular", variante="250ml", enlace=None, vigencia=None, confianza="0.90"):
    return mi.registrar_senal(adm, EMP, obs, {
        "categoria": "cafe", "producto_nombre": producto, "variante_tamano": variante, "precio_clp": precio, "canal": "carta_web", "tipo_precio": tipo,
        "fecha_senal": (_hoy_chile() - timedelta(days=dias_atras)).isoformat(), "extractor_version": "v1", "confianza": confianza,
        **({"enlace": enlace} if enlace else {}), **({"vigencia_texto": vigencia} if vigencia else {})})


@pytest.mark.rf("RF-076", "RF-077", "RF-085", "SDD-14")
def test_panel_de_fuentes_comparativa_alertas_e_informe_solo_leen_y_avisan(c, sucursal):  # noqa: F811
    mi, v = InteligenciaMercado(c), VistasMercado(c)
    adm, ger, caja = actor(c, "u-admin"), actor(c, "u-ger"), actor(c, "u-caja")
    hoy = _hoy_chile()
    comp = mi.registrar_competidor(adm, EMP, f"Café Norte {sucursal}", "cafe", "Chillán", clave=k())["competidor_id"]
    otro = mi.registrar_competidor(adm, EMP, f"Café Sur {sucursal}", "cafe", "Chillán", clave=k())["competidor_id"]
    f1 = mi.registrar_fuente(adm, EMP, comp, f"https://norte-{sucursal}.example/carta", "manual", "analista", "publico-comercial", uso_comercial=True,
                             cuota_diaria_items=4, presupuesto_mensual_clp=1000, vigencia_hasta=hoy + timedelta(days=5), clave=k())["fuente_id"]
    f2 = mi.registrar_fuente(adm, EMP, otro, f"https://sur-{sucursal}.example/carta", "manual", "analista", "publico-comercial", uso_comercial=True,
                             vigencia_hasta=hoy + timedelta(days=90), clave=k())["fuente_id"]
    mi.registrar_fuente(adm, EMP, otro, f"https://sur-{sucursal}.example/ig", "manual", "analista", "sin-comercial", uso_comercial=False, vigencia_hasta=hoy + timedelta(days=90), clave=k())
    mi.aprobar_fuente(ger, EMP, f1)
    mi.aprobar_fuente(ger, EMP, f2)
    # 3 de 4 ítems de la cuota y 900 de 1000 de presupuesto
    r1 = mi.ejecutar_recoleccion(adm, EMP, f1, items=[{"texto": "Latte $3.000"}, {"texto": "Latte $3.600"}, {"texto": "2 cafés $5.000"}], costo_clp=900)
    r2 = mi.ejecutar_recoleccion(adm, EMP, f2, items=[{"texto": "Latte $3.300"}, {"texto": "Té $2.000"}])
    o_ant, o_nue, o_combo = r1["observaciones"]
    o_sur, o_te = r2["observaciones"]

    # --- panel de fuentes
    est = v.estado_fuentes(ger, EMP)
    por_url = {f["url"].split("/")[2].split(".")[0]: f for f in est["fuentes"]}
    norte = next(f for f in est["fuentes"] if "norte-" in f["url"])
    textos = " | ".join(a["texto"] for a in norte["alertas"])
    assert norte["items_hoy"] == 3 and "Cuota diaria al 75" not in textos and norte["costo_mes_clp"] == 900
    assert "Presupuesto del mes al 90" in textos and "vence en 5 días" in textos and not norte["con_bloqueo"]
    pendientes = [f for f in est["fuentes"] if f["estado"] == "pendiente"]
    assert pendientes and pendientes[0]["con_bloqueo"] is True and any("no permite uso comercial" in a["texto"] for a in pendientes[0]["alertas"])
    assert est["resumen"]["con_bloqueo"] == 1 and est["fuentes"][0]["con_bloqueo"] is True            # lo más grave primero
    with pytest.raises(Denegado):
        v.estado_fuentes(caja, EMP)

    # --- señales: Norte baja el Latte de 3.600 a 3.000 (−16,7 %); hay un combo; Sur cobra 3.300
    _senal(mi, adm, o_ant, "Latte", 3600, 20, enlace="https://norte.example/latte-viejo")
    _senal(mi, adm, o_nue, "Latte", 3000, 2, enlace="https://norte.example/latte")
    _senal(mi, adm, o_combo, "2 cafés", 5000, 3, tipo="combo", variante=None, vigencia="hasta domingo")
    _senal(mi, adm, o_sur, "Latte", 3300, 1)
    s_dudosa = _senal(mi, adm, o_te, "Té", 2000, 1, confianza="0.40")                               # baja confianza: sin revisión no cuenta
    assert s_dudosa["estado_revision"] == "pendiente"

    comp_p = v.comparativa_precios(ger, EMP, categoria="cafe")
    assert comp_p["informativo"] is True and comp_p["modifica_precios"] is False
    lattes = {f["competidor_id"]: f for f in comp_p["filas"] if f["producto"] == "Latte"}
    assert lattes[comp]["precio_actual_clp"] == 3000 and lattes[comp]["precio_anterior_clp"] == 3600 and lattes[comp]["variacion_pct"] == -16.7
    assert lattes[comp]["fuente"] == "https://norte.example/latte" and lattes[otro]["precio_anterior_clp"] is None and lattes[otro]["variacion_pct"] is None
    assert all(f["producto"] != "Té" for f in comp_p["filas"])                                       # la señal dudosa no entra
    assert any(p["producto"] == "2 cafés" for p in comp_p["promociones_sin_precio_regular"])
    # contra la carta propia (solo informativo)
    pid = f"latte-{sucursal}"
    c.execute("INSERT INTO productos_venta (empresa_id, id, nombre) VALUES (%s, %s, 'Latte')", (EMP, pid))
    c.execute("INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) VALUES (%s, %s, 1, 3200, 'barra', 'u-admin')", (EMP, pid))
    c.execute("INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version) VALUES (%s, %s, %s, 1)", (EMP, sucursal, pid))
    con_propio = {f["competidor_id"]: f for f in v.comparativa_precios(ger, EMP, sucursal_id=sucursal, categoria="cafe")["filas"] if f["producto"] == "Latte"}
    assert con_propio[comp]["fadwa_precio_clp"] == 3200 and con_propio[comp]["diferencia_vs_fadwa_pct"] == -6.2       # Norte cobra 6,2 % menos que Fadwa
    assert con_propio[otro]["diferencia_vs_fadwa_pct"] == 3.1

    # --- alertas de cambio y de promoción nueva
    al = v.alertas_precios(ger, EMP, umbral_pct=10, dias=30)
    cambios = [a for a in al["alertas"] if a["tipo"] == "cambio_precio"]
    assert len(cambios) == 1 and (cambios[0]["valor_anterior_clp"], cambios[0]["valor_nuevo_clp"], cambios[0]["variacion_pct"]) == (3600, 3000, -16.7)
    assert cambios[0]["enlace"] == "https://norte.example/latte" and cambios[0]["competidor"].startswith("Café Norte")
    assert [a["producto"] for a in al["alertas"] if a["tipo"] == "nueva_promocion"] == ["2 cafés"]
    assert v.alertas_precios(ger, EMP, umbral_pct=20, dias=30)["alertas"][0]["tipo"] == "nueva_promocion"          # un umbral mayor deja fuera el cambio de 16,7 %
    assert not [a for a in v.alertas_precios(ger, EMP, umbral_pct=10, dias=1)["alertas"] if a["tipo"] == "cambio_precio"]   # el cambio fue hace 2 días

    # --- informe de una página y su exportación
    inf = v.informe_competidor(ger, EMP, comp)
    assert inf["competidor"]["nombre"].startswith("Café Norte") and inf["fecha_corte"] == hoy.isoformat()
    assert inf["precios"][0]["precio_clp"] == 3000 and inf["precios"][0]["variacion_pct"] == -16.7 and inf["promociones_vistas"][0]["producto"] == "2 cafés"
    assert inf["actividad"]["publicaciones_30_dias"] == 3 and inf["calidad"]["senales"] == 3 and inf["calidad"]["pendientes_de_revision"] == 0
    assert inf["hay_datos_sin_licencia_vigente"] is False and inf["fuentes"][0]["datos_vigentes"] is True and inf["contacto"] is None
    inf_sur = v.informe_competidor(ger, EMP, otro)
    assert inf_sur["hay_datos_sin_licencia_vigente"] is True                                          # hay una fuente pendiente y sin uso comercial
    with pytest.raises(NoEncontrado):
        v.informe_competidor(ger, EMP, "NO-EXISTE")
    csv = informe_a_csv({**inf, "precios": inf["precios"] + [{"producto": "=HYPERLINK(\"x\")", "variante": None, "precio_clp": 1, "variacion_pct": None, "fecha": "2026-01-01", "confianza": 0.9, "fuente": None}]})
    assert csv.startswith('"Informe de competidor"') and "'=HYPERLINK" in csv and "\r\n" in csv        # una celda no puede ejecutarse como fórmula
    # solo lectura: nada de esto cambió datos
    assert c.execute("SELECT count(*) FROM mi_senales WHERE empresa_id = %s AND competidor_id = %s", (EMP, comp)).fetchone()[0] == 3
