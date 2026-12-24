"""Recolector OSINT público: parseo RSS/OG, relevancia estricta y circuit-breaker (sin red real)."""
from __future__ import annotations

from servicio.cafeteria import osint_recolector as ox


RSS = """<?xml version="1.0"?><rss version="2.0"><channel>
<title>Noticias</title>
<item><title>Cafetería Fadwa abre terraza en Chillán</title>
<link>https://example.com/fadwa</link>
<description>Clientes elogian el café</description></item>
<item><title>Otro tema irrelevante de fútbol</title>
<link>https://example.com/futbol</link>
<description>gol</description></item>
</channel></rss>"""

RSS_LA_DISCUSION_BASURA = """<?xml version="1.0"?><rss version="2.0"><channel>
<title>La Discusión</title>
<item><title>Fiscalización termina con un detenido por conducir bajo los efectos de las drogas</title>
<link>https://www.ladiscusion.cl/carabineros-navidad-segura</link>
<description>En el marco del servicio especial Navidad Segura, Carabineros de Chillán detuvo a un conductor.</description></item>
<item><title>Dos donaciones de órganos en hospital de Chillán beneficiarán a siete personas</title>
<link>https://www.ladiscusion.cl/hospital-herminda-martin</link>
<description>El Hospital Clínico Herminda Martín realizó dos operativos de donación.</description></item>
<item><title>El Juzgado de Garantía de Chillán dictó prisión preventiva por femicidio</title>
<link>https://www.ladiscusion.cl/juzgado-femicidio</link>
<description>Tribunal local decretó la medida cautelar solicitada por la fiscalía.</description></item>
<item><title>Nueva cafetería abre brunch de verano en el centro de Chillán</title>
<link>https://www.ladiscusion.cl/cafeteria-brunch</link>
<description>El local apuesta por café de especialidad y pastelería.</description></item>
<item><title>Cafetería Fadwa participa en feria gastronómica de Ñuble</title>
<link>https://www.ladiscusion.cl/fadwa-feria</link>
<description>La marca local presentó su carta de café árabe.</description></item>
</channel></rss>"""

HTML_OG = """
<html><head>
<meta property="og:title" content="Café Norte Chillán"/>
<meta property="og:description" content="Nuevo menú de invierno"/>
<meta property="og:url" content="https://example.com/norte"/>
<title>Ignorado</title>
</head><body></body></html>
"""


def test_parsear_rss_extrae_items():
    items = ox.parsear_rss(RSS)
    assert len(items) == 2
    assert "Fadwa" in items[0]["titulo"]
    assert items[0]["enlace"].endswith("/fadwa")


def test_parsear_opengraph():
    og = ox.parsear_opengraph(HTML_OG, "https://example.com/")
    assert og["titulo"] == "Café Norte Chillán"
    assert "invierno" in og["texto"]
    assert og["enlace"] == "https://example.com/norte"


def test_menciona_fadwa_estricta():
    assert ox.menciona_fadwa("Clientes de Cafetería Fadwa elogian el servicio")
    assert ox.menciona_fadwa("https://cafeteriafadwa.com/carta")
    assert not ox.menciona_fadwa("Hospital de Chillán recibe donaciones")
    assert not ox.menciona_fadwa("Carabineros Navidad Segura en Chillán")


def test_relevante_local():
    assert ox._relevante_local("La cafetería del centro en Chillán")
    assert ox._relevante_local("Fadwa abre terraza")
    assert not ox._relevante_local("Hospital de Chillán recibe donaciones")
    assert not ox._relevante_local("Resultado del partido de fútbol")
    assert not ox._relevante_local("Juzgado de Garantía de Chillán dictó prisión")


def test_clasificar_alcance_nunca_audiencia_sin_fadwa():
    alcance, cid = ox.clasificar_alcance_item(
        "Hospital Herminda Martín",
        "Dos donaciones de órganos en Chillán",
        "https://www.ladiscusion.cl/hospital",
    )
    assert alcance is None and cid is None

    alcance, cid = ox.clasificar_alcance_item(
        "Carabineros Navidad Segura",
        "Fiscalización en Chillán con un detenido",
        None,
    )
    assert alcance is None

    alcance, cid = ox.clasificar_alcance_item(
        "Cafetería Fadwa abre terraza",
        "Clientes elogian el ambiente",
        "https://example.com/fadwa",
    )
    assert alcance == "audiencia_fadwa" and cid is None

    alcance, cid = ox.clasificar_alcance_item(
        "Nueva pastelería y brunch en Chillán",
        "Café de especialidad",
        None,
    )
    assert alcance == "competencia"

    alcance, cid = ox.clasificar_alcance_item(
        "Promo 2x1",
        "Descuento en espresso",
        None,
        competidor_mencionado="CMP-CAFE-NORTE",
    )
    assert alcance == "competencia" and cid == "CMP-CAFE-NORTE"


def test_la_discusion_descarta_policial_hospital_juzgado():
    """Noticias ajenas al rubro no entran; Fadwa y cafetería sí."""
    fuente = next(f for f in ox.FUENTES_RSS if f["id"] == "la_discusion")

    def fake(url: str):
        return 200, RSS_LA_DISCUSION_BASURA, {}

    res = ox.recolectar_fuente(fuente, fetcher=fake)
    assert res["estado"] == "ok"
    titulos = [it["titulo"] for it in res["items"]]
    assert len(res["items"]) == 2
    assert any("Fadwa" in t for t in titulos)
    assert any("brunch" in t.casefold() or "cafetería" in t.casefold() for t in titulos)
    unidos = " ".join(titulos).casefold()
    for prohibido in ("hospital", "juzgado", "carabineros", "femicidio", "detenido", "fiscalización"):
        assert prohibido not in unidos


def test_escanear_basura_cero_senales_audiencia(monkeypatch):
    """Un feed solo con policial/hospital no crea señales ni las etiqueta audiencia_fadwa."""
    class _FakeAc:
        def __init__(self):
            self.registradas = []
            self.c = self

        def execute(self, *_a, **_k):
            return self

        def fetchone(self):
            return None

        def fetchall(self):
            return []

        def exigir(self, *_a, **_k):
            return None

        def registrar_senal_osint(self, *_a, **kwargs):
            self.registradas.append(kwargs)
            return {"alerta_id": "AL-1"}

    class _Actor:
        def exigir(self, *_a, **_k):
            return None

    basura = """<?xml version="1.0"?><rss version="2.0"><channel>
    <item><title>Hospital de Chillán</title><link>https://x/h</link>
    <description>Urgencias colapsadas</description></item>
    <item><title>Juzgado de Garantía</title><link>https://x/j</link>
    <description>Prisión preventiva</description></item>
    </channel></rss>"""

    def fake(url: str):
        return 200, basura, {}

    ac = _FakeAc()
    monkeypatch.setattr(ox, "FUENTES_RSS", (
        {
            "id": "la_discusion",
            "etiqueta": "La Discusión (RSS)",
            "alcance": "mixto",
            "canal": "rss",
            "url": "https://www.ladiscusion.cl/feed/",
        },
    ))
    out = ox.escanear_osint_publico(ac, _Actor(), "EMP-TEST", fetcher=fake, incluir_og=False)
    assert out["senales_creadas"] == 0
    assert ac.registradas == []
    assert all(r.get("alcance") != "audiencia_fadwa" for r in ac.registradas)


def test_recolectar_fuente_con_fetcher():
    def fake(url: str):
        return 200, RSS, {}

    res = ox.recolectar_fuente(ox.FUENTES_RSS[0], fetcher=fake)
    assert res["estado"] == "ok"
    assert len(res["items"]) >= 1
    assert all(ox.menciona_fadwa(f"{it['titulo']} {it['texto']} {it.get('enlace') or ''}") for it in res["items"])


def test_recolectar_fuente_omitida_por_http():
    def fake(url: str):
        return 403, None, {}

    res = ox.recolectar_fuente(ox.FUENTES_RSS[0], fetcher=fake)
    assert res["estado"] == "omitida"
    assert "403" in res["motivo"]


def test_simulador_estacional_no_inventa_ventas():
    from servicio.cafeteria.ciencia_datos_mercado import simulador_estacional_chillan

    s = simulador_estacional_chillan(temporada="verano", mediana_mercado_clp=3500)
    assert s["inventa_ventas_pasadas"] is False
    assert "Modelo estacional Chillán" in s["etiqueta_modelo"]
    assert any("Cold Brew" in p["producto"] or "frío" in p["categoria"].casefold() or "Frías" in p["categoria"]
               for p in s["productos_empujar"])
