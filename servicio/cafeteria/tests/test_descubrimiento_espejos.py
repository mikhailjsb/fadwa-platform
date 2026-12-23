"""Descubrimiento de competidores: conmutación entre servidores públicos de mapas (sin red)."""
from __future__ import annotations

import pytest

from servicio.cafeteria import descubrimiento_mercado as d
from servicio.cafeteria.operacion import TransicionInvalida

OK = {"elements": [{"type": "node", "id": 1, "tags": {"name": "Café Uno"}}]}


def _con(monkeypatch, respuestas):
    llamadas = []

    def falso(url, consulta):
        llamadas.append(url)
        r = respuestas[url]
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(d, "_consultar", falso)
    return llamadas


def test_si_el_primero_esta_saturado_usa_el_siguiente(monkeypatch):
    u1, u2, u3 = d.OVERPASS_URLS
    llamadas = _con(monkeypatch, {u1: (502, None), u2: (200, OK), u3: (200, OK)})
    assert d._fetch_overpass("q") == (200, OK)
    assert llamadas == [u1, u2], "se detiene en el primero que responde"


@pytest.mark.parametrize("estado", [429, 502, 503, 504])
def test_todos_saturados_devuelve_estado_transitorio(monkeypatch, estado):
    _con(monkeypatch, {u: (estado, None) for u in d.OVERPASS_URLS})
    assert d._fetch_overpass("q") == (estado, None)


def test_un_error_de_conexion_pasa_al_siguiente_servidor(monkeypatch):
    u1, u2, _ = d.OVERPASS_URLS
    _con(monkeypatch, {u1: TransicionInvalida("no se pudo consultar"), u2: (200, OK), d.OVERPASS_URLS[2]: (200, OK)})
    assert d._fetch_overpass("q")[0] == 200


def test_si_ninguno_conecta_falla_con_el_error_de_conexion(monkeypatch):
    _con(monkeypatch, {u: TransicionInvalida("no se pudo consultar el descubrimiento abierto: URLError") for u in d.OVERPASS_URLS})
    with pytest.raises(TransicionInvalida, match="no se pudo consultar"):
        d._fetch_overpass("q")


def test_una_consulta_invalida_no_se_reintenta_en_otros_servidores(monkeypatch):
    u1, *_ = d.OVERPASS_URLS
    llamadas = _con(monkeypatch, {u: (400, None) for u in d.OVERPASS_URLS})
    assert d._fetch_overpass("q") == (400, None) and llamadas == [u1]


def test_descubrir_con_servidores_saturados_queda_diferido_no_error():
    from unittest.mock import MagicMock
    from servicio.cafeteria.vigilancia_mercado import actor_sistema
    r = d.descubrir_competidores(MagicMock(), actor_sistema("EMP"), "EMP", "Chillán", "cafeteria", fetcher=lambda q: (502, None))
    assert r["estado"] == "diferida" and r["competidores_nuevos"] == 0


def test_sin_presupuesto_de_tiempo_no_se_prueban_mas_servidores(monkeypatch):
    """Visto en Railway: 3 servidores × 30 s dejaban un ciclo colgado. Pasado el presupuesto queda diferido."""
    u1, *_ = d.OVERPASS_URLS
    llamadas = _con(monkeypatch, {u: (503, None) for u in d.OVERPASS_URLS})
    reloj = iter([0.0, 0.0, d.PRESUPUESTO_CONSULTA + 1, d.PRESUPUESTO_CONSULTA + 2])
    monkeypatch.setattr(d.time, "monotonic", lambda: next(reloj))
    assert d._fetch_overpass("q") == (503, None) and llamadas == [u1]


def test_el_tiempo_por_servidor_es_corto_y_el_mensaje_dice_que_fue_timeout():
    import socket
    from unittest.mock import patch
    assert d.TIMEOUT_POR_SERVIDOR <= 15 and d.PRESUPUESTO_CONSULTA <= 60
    with patch.object(d.urllib.request, "urlopen", side_effect=socket.timeout("lento")):
        with pytest.raises(TransicionInvalida, match="tiempo de espera agotado"):
            d._consultar(d.OVERPASS_URLS[0], "q")
