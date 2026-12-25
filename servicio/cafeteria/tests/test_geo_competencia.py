"""Radar geo y descubrimiento por radio (Overpass): coords, dedupe y mapa usable."""
from __future__ import annotations

import json
import uuid

import pytest

from servicio.cafeteria.geo_competencia import (
    GeoCompetencia, construir_consulta_radio, haversine_m, parsear_overpass_radio,
)
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]

FADWA = (-36.612842, -72.097311)


def _payload_osm():
    """19 no: dos cafés cerca de Fadwa Chillán (uno homónimo sin tilde)."""
    return {
        "elements": [
            {
                "type": "node", "id": 101,
                "lat": FADWA[0] + 0.001, "lon": FADWA[1] + 0.001,
                "tags": {"name": "Cafe Sur", "amenity": "cafe", "addr:street": "Prat"},
            },
            {
                "type": "node", "id": 102,
                "lat": FADWA[0] + 0.002, "lon": FADWA[1] - 0.001,
                "tags": {"name": "Pan Norte", "shop": "bakery"},
            },
            {
                "type": "node", "id": 103,
                "lat": FADWA[0] + 0.003, "lon": FADWA[1],
                "tags": {"name": "Nuevo Espresso", "amenity": "cafe"},
            },
        ],
    }


def test_haversine_y_consulta_radio():
    d = haversine_m(FADWA[0], FADWA[1], FADWA[0] + 0.001, FADWA[1])
    assert 90 < d < 130
    q = construir_consulta_radio(FADWA[0], FADWA[1], 1000)
    assert 'amenity"="cafe"' in q
    assert "around:1000" in q


def test_parsear_overpass_radio_ordena_por_distancia():
    hallados = parsear_overpass_radio(_payload_osm(), FADWA[0], FADWA[1])
    assert len(hallados) == 3
    assert hallados[0]["distancia_m"] <= hallados[-1]["distancia_m"]
    assert all(h["latitud"] is not None and h["longitud"] is not None for h in hallados)


def test_descubrir_radio_completa_coords_de_ya_registrados_y_lista_en_radio(c, sucursal):  # noqa: F811
    """Bug staging: 19 encontrados / 0 nuevos → mapa vacío. Debe pintar los ya monitoreados."""
    mi = InteligenciaMercado(c)
    geo = GeoCompetencia(c)
    admin = actor(c, "u-admin")
    # Competidor homónimo SIN coordenadas (Café vs Cafe) y otro con coords.
    c1 = mi.registrar_competidor(
        admin, EMP, f"Café Sur {sucursal}", "cafeteria", "Chillán", clave=k(),
    )
    c2 = mi.registrar_competidor(
        admin, EMP, f"Pan Norte {sucursal}", "cafeteria", "Chillán", clave=k(),
    )
    # Solo Pan Norte tiene perfil geo previo; Café Sur no.
    c.execute(
        "INSERT INTO mi_competidor_perfil "
        "(empresa_id, competidor_id, latitud, longitud, fuente_perfil) "
        "VALUES (%s, %s, %s, %s, 'manual')",
        (EMP, c2["competidor_id"], FADWA[0] + 0.002, FADWA[1] - 0.001),
    )
    # Ancla Fadwa en la sucursal de prueba.
    c.execute(
        "UPDATE sucursales SET latitud = %s, longitud = %s, direccion = %s "
        "WHERE empresa_id = %s AND id = %s",
        (FADWA[0], FADWA[1], "Arturo Prat 430", EMP, sucursal),
    )

    # Overpass mock: nombres sin el sufijo de sucursal → no matchean.
    # Usamos nombres exactos alineados al registro.
    payload = {
        "elements": [
            {
                "type": "node", "id": 201,
                "lat": FADWA[0] + 0.001, "lon": FADWA[1] + 0.001,
                "tags": {"name": f"Café Sur {sucursal}", "amenity": "cafe"},
            },
            {
                "type": "node", "id": 202,
                "lat": FADWA[0] + 0.002, "lon": FADWA[1] - 0.001,
                "tags": {"name": f"Pan Norte {sucursal}", "shop": "bakery"},
            },
            {
                "type": "node", "id": 203,
                "lat": FADWA[0] + 0.0015, "lon": FADWA[1],
                "tags": {"name": f"Nuevo Local {uuid.uuid4().hex[:6]}", "amenity": "cafe"},
            },
        ],
    }

    def fetcher(_consulta: str):
        return 200, json.dumps(payload).encode("utf-8")

    r = geo.descubrir_radio(
        admin, EMP, sucursal, radio_m=1000, fetcher=fetcher, persistir=True,
    )
    assert r["encontrados"] == 3
    assert len(r["ya_en_panel"]) == 2
    assert all(x.get("competidor_id") for x in r["ya_en_panel"])
    assert all(x.get("estado_mapa") == "monitoreado" for x in r["ya_en_panel"])
    assert r["coords_actualizadas"] >= 1  # Café Sur recibió coords
    assert len(r["en_radio"]) >= 3
    assert any(x.get("guardado") for x in r["agregados"])

    lat = c.execute(
        "SELECT latitud FROM mi_competidor_perfil WHERE empresa_id = %s AND competidor_id = %s",
        (EMP, c1["competidor_id"]),
    ).fetchone()
    assert lat is not None and lat[0] is not None

    radar = geo.radar_geo(admin, EMP, sucursal, radio_m=1000)
    ids = {p["competidor_id"] for p in radar["competidores"]}
    assert c1["competidor_id"] in ids
    assert c2["competidor_id"] in ids
    assert all(p.get("estado_mapa") == "monitoreado" for p in radar["competidores"])


def test_radar_geo_una_sola_paridad_y_filtra_radio(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    geo = GeoCompetencia(c)
    admin = actor(c, "u-admin")
    c.execute(
        "UPDATE sucursales SET latitud = %s, longitud = %s WHERE empresa_id = %s AND id = %s",
        (FADWA[0], FADWA[1], EMP, sucursal),
    )
    cerca = mi.registrar_competidor(admin, EMP, f"Cerca {sucursal}", "cafeteria", "Chillán", clave=k())
    lejos = mi.registrar_competidor(admin, EMP, f"Lejos {sucursal}", "cafeteria", "Chillán", clave=k())
    c.execute(
        "INSERT INTO mi_competidor_perfil (empresa_id, competidor_id, latitud, longitud, fuente_perfil) "
        "VALUES (%s, %s, %s, %s, 't'), (%s, %s, %s, %s, 't')",
        (
            EMP, cerca["competidor_id"], FADWA[0] + 0.001, FADWA[1],
            EMP, lejos["competidor_id"], FADWA[0] + 0.5, FADWA[1],
        ),
    )
    r300 = geo.radar_geo(admin, EMP, sucursal, radio_m=300)
    ids = {p["competidor_id"] for p in r300["competidores"]}
    assert cerca["competidor_id"] in ids
    assert lejos["competidor_id"] not in ids
    assert r300["fuera_radio"] >= 1
