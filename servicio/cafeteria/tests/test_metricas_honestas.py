"""Las métricas no deben mentir cuando hay datos viejos, vacíos o pocos (hallazgos de la auditoría 2026-12-30).

Pruebas sin base de datos: ejercitan los cálculos puros.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from servicio.cafeteria import caja, inteligencia_salon as isal
from servicio.cafeteria.salon_vivo import UMBRAL_SESION_OLVIDADA_MIN, SalonVivo


class _ActorLibre:
    def exigir(self, *_a, **_k):
        return None


def _vivo(mesas):
    sv = SalonVivo.__new__(SalonVivo)
    sv._leer_parametros = lambda *_a, **_k: {
        "permanencia_ambar_min": 45, "permanencia_alerta_min": 75, "espera_sin_pedido_min": 10, "cocina_min": 15}
    return sv.resumen_vivo(_ActorLibre(), "E", "S", mesas)


def _mesa(minutos, **extra):
    return {"activa": True, "pos_x": 1, "cuenta_id": f"C{minutos}", "minutos_abierta": minutos, "tiempos": {}, **extra}


def test_mesas_olvidadas_no_entran_al_promedio_de_permanencia():
    r = _vivo([_mesa(30), _mesa(50), _mesa(11548), _mesa(9787)])
    assert r["permanencia_promedio_min"] == 40.0
    assert r["mesas_sesion_olvidada"] == 2 and r["umbral_sesion_olvidada_min"] == UMBRAL_SESION_OLVIDADA_MIN
    assert r["mesas_ocupadas"] == 4, "siguen ocupadas: se cuentan, pero aparte"


def test_solo_mesas_olvidadas_no_inventan_un_promedio():
    r = _vivo([_mesa(11548), _mesa(9787)])
    assert r["permanencia_promedio_min"] is None and r["espera_servicio_promedio_min"] is None
    assert r["mesas_sesion_olvidada"] == 2


def test_espera_de_mesa_olvidada_no_entra():
    ok = _mesa(20, tiempos={"minutos_espera_pedido": 6, "pedido": None})
    viejo = _mesa(9000, tiempos={"minutos_espera_pedido": 9000, "pedido": None})
    assert _vivo([ok, viejo])["espera_servicio_promedio_min"] == 6.0


def test_turno_abierto_hace_dias_se_marca_antiguo():
    ahora = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
    viejo = caja.antiguedad_turno((ahora - timedelta(days=8)).isoformat(), ahora)
    assert viejo["turno_antiguo"] is True and viejo["abierto_hace_min"] == 8 * 24 * 60
    assert caja.antiguedad_turno((ahora - timedelta(hours=7)).isoformat(), ahora)["turno_antiguo"] is False
    assert caja.antiguedad_turno(None) == {"abierto_hace_min": None, "turno_antiguo": False}


def _kpis(**k):
    base = {"servicio_p90_min": None, "servicio_n": 0, "visitas_atipicas": 0, "muestra": {"n": 9, "suficiente": True}}
    base.update(k)
    return base


def _insights(kpis, calor_max=1, n=9):
    ia = isal.InteligenciaSalon.__new__(isal.InteligenciaSalon)
    valores = [[0] * 24 for _ in range(7)]
    valores[0][20] = calor_max
    return ia._insights(kpis, [], {"maximo": calor_max, "valores": valores}, {"muestra": {"suficiente": False}}, n)


def test_no_recomienda_reforzar_turno_con_una_sola_visita_en_la_franja():
    textos = " ".join(i["texto"] for i in _insights(_kpis(), calor_max=2))
    assert "reforzar" not in textos
    textos = " ".join(i["texto"] for i in _insights(_kpis(), calor_max=isal.FRANJA_MIN_VISITAS))
    assert "reforzar" in textos


def test_tiempo_de_servicio_exige_muestra_propia_y_avisa_visitas_atipicas():
    pocas = _insights(_kpis(servicio_p90_min=2904.8, servicio_n=2), calor_max=0)
    assert not any(i["tipo"] == "sla" for i in pocas)
    suficientes = _insights(_kpis(servicio_p90_min=30.0, servicio_n=isal.MUESTRA_MINIMA), calor_max=0)
    assert any(i["tipo"] == "sla" for i in suficientes)
    aviso = _insights(_kpis(visitas_atipicas=3), calor_max=0)
    assert any("3 visita(s)" in i["texto"] for i in aviso)
