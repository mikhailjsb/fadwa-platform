"""Clasificación de rubro/parada de compra (sin DB)."""
from __future__ import annotations

from servicio.cafeteria.rutas_compra import clasificar_rubro_compra, construir_ruta_compra


def test_especialidad_arabe_incluye_despensa_arabe():
    casos = [
        "Tahini 500 g",
        "Zatar",
        "Za'atar",
        "Sameh vegetal",
        "Sahlep",
        "Mermelada de rosas",
        "Jabón de olivo",
        "Agua de rosas",
        "Esencia de agua de rosas",
        "Aceitunas con pimiento 400 g",
        "Makdus",
        "Mlokhied",
        "Hojas de parra",
        "Té Dogus",
        "Hierba Maramie",
        "Arroz Basmati",
    ]
    for nombre in casos:
        assert clasificar_rubro_compra(nombre) == "especialidad_arabe", nombre


def test_pasteleria_produccion_productos_terminados():
    casos = [
        "Alfajor",
        "Cheesecake",
        "Ceregli",
        "Burma 16 u.",
        "Greibe",
        "Mini kuchen",
        "Panal de membrillo",
        "Bomba de trufa",
        "Pan de semillas",
        "Producto terminado vitrina",
    ]
    for nombre in casos:
        assert clasificar_rubro_compra(nombre) == "pasteleria_produccion", nombre


def test_frescos_vega_y_supermercado():
    assert clasificar_rubro_compra("Palta hass") == "frescos_vega"
    assert clasificar_rubro_compra("Limón de pica") == "frescos_vega"
    assert clasificar_rubro_compra("Menta fresca") == "frescos_vega"
    assert clasificar_rubro_compra("Hierbabuena") == "frescos_vega"
    assert clasificar_rubro_compra("Frutilla") == "frescos_vega"
    assert clasificar_rubro_compra("Leche entera") == "supermercado"
    assert clasificar_rubro_compra("Aceite de oliva") == "supermercado"
    assert clasificar_rubro_compra("Huevo") == "supermercado"
    assert clasificar_rubro_compra("Harina") == "supermercado"
    assert clasificar_rubro_compra("Azúcar") == "supermercado"
    assert clasificar_rubro_compra("Café molido") == "supermercado"
    assert clasificar_rubro_compra("Vasos PET") == "empaques_aseo"


def test_hierba_maramie_no_cae_en_vega():
    assert clasificar_rubro_compra("Hierba Maramie") == "especialidad_arabe"
    assert clasificar_rubro_compra("Maramie") == "especialidad_arabe"


def test_mermelada_rosas_no_supermercado():
    assert clasificar_rubro_compra("Mermelada de rosas") == "especialidad_arabe"
    assert clasificar_rubro_compra("Mermelada") == "supermercado"
    assert clasificar_rubro_compra("Mermelada de damasco") == "supermercado"


def test_ruta_separa_pasteleria_de_arabe():
    items = [
        {
            "insumo_id": "tahini", "nombre": "Tahini", "cantidad_sugerida": 1, "unidad": "u",
            "mejor_proveedor": None,
        },
        {
            "insumo_id": "burma", "nombre": "Burma", "cantidad_sugerida": 4, "unidad": "u",
            "mejor_proveedor": None,
        },
        {
            "insumo_id": "leche", "nombre": "Leche", "cantidad_sugerida": 10, "unidad": "u",
            "mejor_proveedor": None,
        },
    ]
    # Forzar clasificación por nombre (sin rubro_compra pre-seteado).
    for it in items:
        it["rubro_compra"] = clasificar_rubro_compra(it["nombre"])
        it["parada"] = None
    ruta = construir_ruta_compra(items)
    rubros = {p["rubro"] for p in ruta["paradas"]}
    assert "especialidad_arabe" in rubros
    assert "pasteleria_produccion" in rubros
    assert "supermercado" in rubros
    arabe = next(p for p in ruta["paradas"] if p["rubro"] == "especialidad_arabe")
    pastel = next(p for p in ruta["paradas"] if p["rubro"] == "pasteleria_produccion")
    assert [i["nombre"] for i in arabe["items"]] == ["Tahini"]
    assert [i["nombre"] for i in pastel["items"]] == ["Burma"]
    assert arabe["etiqueta_rubro"] == "Especialidad árabe"
    assert "Pastelería" in pastel["etiqueta_rubro"]
