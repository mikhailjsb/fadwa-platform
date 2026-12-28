"""Extractor propio de cartas y precios para el rubro cafetería (RF-078, SDD-14).

Sin LLM ni servicios de pago: entiende la carta de una cafetería local de Chile.
- Estrategias en orden de confianza: JSON-LD (schema.org Menu/Product/Offer) y HTML con encabezados como categoría.
- Normaliza el producto a una clave canónica (Capuccino = Cappuccino = Capuchino) para comparar con la carta de Fadwa.
- Reconoce tamaño (chico, grande, 12 oz, 350 ml), tipo de precio (regular, promocional, combo) y vigencia textual.
- No infiere lo que no está: sin tamaño no es comparable (CA-14.03); producto fuera del rubro baja la confianza y va a revisión.
- Solo texto comercial público: no recoge datos de personas.
"""
from __future__ import annotations

import functools
import json
import re
import unicodedata
from html import unescape
from typing import Any
from urllib.parse import urljoin, urlparse

EXTRACTOR_VERSION = "cafeteria-cl/1.0"
PRECIO_MIN, PRECIO_MAX = 300, 200_000

_PRECIO = re.compile(r"\$\s*(\d{1,3}(?:[.,]\d{3})+|\d{3,6})|(?<![\d.,])(\d{1,3}(?:\.\d{3})+|\d{3,6})\s*(?:clp|pesos)\b", re.I)
_IGNORADOS = re.compile(r"<(script|style|noscript|svg|head)\b.*?</\1>", re.S | re.I)
_JSONLD = re.compile(r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", re.S | re.I)
_ENCABEZADO = re.compile(r"<h([1-4])\b[^>]*>(.*?)</h\1>", re.S | re.I)
_CORTE = re.compile(r"</?(?:p|div|li|tr|td|th|br|section|article|ul|ol|table|dt|dd)\b[^>]*>", re.I)
_ETIQUETA = re.compile(r"<[^>]+>")

# (nombre para mostrar, categoría, patrón sobre texto sin tildes y en minúsculas)
CATALOGO: tuple[tuple[str, str, str], ...] = (
    ("Espresso", "Cafés", r"\bespresso\b|\bespreso\b|\bexpreso\b"),
    ("Americano", "Cafés", r"\bamericano\b"),
    ("Café instantáneo / filtrado", "Cafés", r"\bnescafe\b|\bexpress\b|\binstantaneo\b|\bgoteado\b|\bfiltrado\b|\bcafe de grano\b|\bcafe\b"),
    ("Cortado", "Cafés", r"\bcortado\b|\bmacchiato\b|\bmachiato\b"),
    ("Capuccino", "Cafés", r"\bcap+u(?:c+h?i+no|ch?ino)\b|\bcapuchino\b|\bcapuccino\b|\bcappuccino\b"),
    ("Latte", "Cafés", r"\blat+e\b|\bcafe con leche\b"),
    ("Flat white", "Cafés", r"\bflat white\b"),
    ("Mocaccino", "Cafés", r"\bmoc+a+c+ino\b|\bmocha\b|\bmoka\b"),
    ("Affogato", "Cafés", r"\baffogato\b|\bafogato\b"),
    ("Cold brew", "Cafés fríos", r"\bcold brew\b|\bcoldbrew\b"),
    ("Café helado", "Cafés fríos", r"\bcafe helado\b|\biced (?:coffee|latte)\b|\bfrappe\b|\bfrappuccino\b"),
    # Pastelería antes de bebidas con «chocolate»: «Torta de chocolate» no debe caer en Chocolate caliente.
    ("Kuchen", "Pastelería", r"\bkuchen\b|\bkuchenes\b"),
    ("Torta", "Pastelería", r"\btortas?\b|\bmil hojas\b"),
    ("Pie de limón / frutas", "Pastelería", r"\bpie\b|\bpies\b"),
    ("Cheesecake", "Pastelería", r"\bcheese ?cake\b"),
    ("Tiramisú", "Pastelería", r"\btiramisu\b"),
    ("Brownie", "Pastelería", r"\bbrownies?\b"),
    ("Galleta", "Pastelería", r"\bgalletas?\b|\bcookies?\b"),
    ("Alfajor", "Pastelería", r"\balfajor(?:es)?\b"),
    ("Muffin / cupcake", "Pastelería", r"\bmuffins?\b|\bcupcakes?\b"),
    ("Berlín / dona", "Pastelería", r"\bberlin(?:es)?\b|\bdonuts?\b|\bdonas?\b"),
    ("Cinnamon roll", "Pastelería", r"\bcinnamon\b"),
    ("Tartaleta", "Pastelería", r"\btartaletas?\b"),
    ("Palmera", "Pastelería", r"\bpalmeras?\b"),
    ("Churros", "Pastelería", r"\bchurros?\b"),
    ("Hot cakes", "Pastelería", r"\bhot ?cakes?\b"),
    ("Croissant", "Pastelería", r"\bcroissant\b|\bcroasant\b|\bmedialuna\b"),
    ("Queque", "Pastelería", r"\bqueques?\b"),
    ("Tarta", "Pastelería", r"\btartas?\b"),
    ("Chocolate caliente", "Otras bebidas", r"\bchocolate (?:caliente|con leche)\b|\bchocolate\b|\bleche (?:caliente|con)\b"),
    ("Té / infusión", "Otras bebidas", r"\bte\b|\binfusion(?:es)?\b|\bchai\b|\bmatcha\b|\bmate\b"),
    ("Jugo / limonada", "Otras bebidas", r"\bjugo\b|\blimonada\b|\bsmoothie\b|\bbatido\b"),
    ("Sándwich", "Salados", r"\bsandwich\b|\bsanguche\b|\bciabatta\b|\bbarros luco\b|\bchacarero\b|\bavocado toast\b|\btostada\b"),
    ("Empanada / salado", "Salados", r"\bempanada\b|\bquiche\b|\bwrap\b|\bensalada\b"),
    ("Brunch / desayuno", "Desayunos y combos", r"\bdesayuno\b|\bonce\b|\bbrunch\b|\bcombo\b|\bbenedict\b|\bbreakfast\b|\bhuevos?\b|\beggs?\b|\btoast\b|\bbowl\b|\bpancakes?\b|\bpanqueques?\b|\bwaffles?\b|\bgranola\b|\byogu?rt\b"),
)
_CATALOGO_RE = tuple((n, c, re.compile(p)) for n, c, p in CATALOGO)

_TAMANOS = (
    ("chico", re.compile(r"\b(?:chico|chica|pequen[oa]|small|mini)\b")),
    ("mediano", re.compile(r"\b(?:mediano|mediana|medium|regular)\b")),
    ("grande", re.compile(r"\b(?:grande|large|xl|jumbo)\b")),
    ("doble", re.compile(r"\bdoble\b")),
)
_PORCIONES = re.compile(r"\b(\d{1,2})\s?(?:porciones|personas|pers)\b")
_ENTERA = re.compile(r"\b(?:entera|entero|completa|completo|familiar)\b")
_VOLUMEN = re.compile(r"\b(\d{2,3})\s?(ml|cc|oz|onz)\b")
_COMBO = re.compile(r"\bcombo\b|\bdesayuno\b|\bonce\b|\bbrunch\b|\b\d\s?x\s?\d\b|\bpack\b|\bduo\b|\+")
_PROMO = re.compile(r"\bpromo(?:cion)?\b|\boferta\b|\bdcto\b|\bdescuento\b|\b\d{1,2}\s?%|\bantes\b")
_VIGENCIA = re.compile(r"\b(?:hasta|valido hasta|solo hasta)\s+(?:el\s+)?(?:lunes|martes|miercoles|jueves|viernes|sabado|domingo|\d{1,2}[/-]\d{1,2}|\d{1,2} de [a-z]+)")
_PREFIJO_PRECIO = re.compile(r"^(?:from|desde|precio|price|valor|ahora|oferta|antes|only|solo)\s*:?\s*$", re.I)
_CARTA_ENLACE = re.compile(r"carta|menu|productos|tienda|promo|ofertas|desayuno|cafe", re.I)


@functools.lru_cache(maxsize=65536)
def _plano(texto: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin_tildes).strip()


def _limpio(fragmento: str) -> str:
    return " ".join(unescape(_ETIQUETA.sub(" ", fragmento)).split())


def precio_clp(texto: str) -> int | None:
    """Primer precio razonable en CLP del texto (3.500, 3,500, 3500 → 3500); None si no hay o es absurdo."""
    for m in _PRECIO.finditer(texto or ""):
        bruto = (m.group(1) or m.group(2) or "").replace(".", "").replace(",", "")
        if bruto.isdigit() and PRECIO_MIN <= int(bruto) <= PRECIO_MAX:
            return int(bruto)
    return None


@functools.lru_cache(maxsize=65536)
def _tamano(plano: str) -> str | None:
    p = _PORCIONES.search(plano)
    if p:
        return f"{p.group(1)} porciones"
    if _ENTERA.search(plano):
        return "entera"
    m = _VOLUMEN.search(plano)
    if m:
        return f"{m.group(1)} {'oz' if m.group(2) in ('oz', 'onz') else m.group(2)}"
    for nombre, patron in _TAMANOS:
        if patron.search(plano):
            return nombre
    return None


# Retail / envasado: no comparable con taza, porción o plato preparado de cafetería.
_BOLSA = re.compile(
    r"\b\d{2,4}\s?(?:gr?|grs|gramos)\b"
    r"|\b\d+(?:[.,]\d+)?\s?kg\b"
    r"|\b(?:caja|bolsa|paquete|frasco|tarro|lata|pack)\b"
    r"|\b(?:x\s?\d{1,3}|\d{1,3}\s?u(?:nidades?)?)\b"
    r"|\bgrano\b|\bmolido\b|\bcapsulas?\b"
)
_CATEGORIA_ENVASADO = re.compile(
    r"para\s+llevar|venta\s+de\s+cafe|retail|almacen|envasad|abarrotes|despensa",
    re.I,
)
# «Desayuno americano» / «Sándwich americano» no son el café Americano.
_NO_AMERICANO = re.compile(r"\b(?:desayuno|once|brunch|breakfast|sandwich|sanguche)\b")
# Pastelería o brunch con chocolate: no es la bebida.
_NO_CHOCOLATE = re.compile(r"\b(?:queques?|tartas?|panqueques?|waffles?|tortas?|brownies?|galletas?|muffins?)\b")


@functools.lru_cache(maxsize=65536)
def es_envasado(plano_o_nombre: str, categoria: str = "") -> bool:
    """True si el ítem es retail/envasado (caja, bolsa, gramaje, categoría Para Llevar, etc.)."""
    if categoria and _CATEGORIA_ENVASADO.search(_plano(categoria)):
        return True
    plano = _plano(plano_o_nombre or "")
    return bool(plano and _BOLSA.search(plano))


@functools.lru_cache(maxsize=65536)
def _producto(plano: str) -> tuple[str | None, str | None]:
    # Retail primero: té en caja / café en bolsa o gramaje no son la bebida de carta.
    if es_envasado(plano):
        if re.search(r"\bte\b|\bmatcha\b|\binfusion(?:es)?\b|\bchai\b", plano):
            return "Té envasado", "Para Llevar"
        if re.search(r"\bcafe\b", plano):
            return "Café en grano (bolsa)", "Venta de café"  # retail: no se compara con el café de la carta
    for nombre, categoria, patron in _CATALOGO_RE:
        if nombre == "Americano" and _NO_AMERICANO.search(plano):
            continue
        if nombre == "Chocolate caliente" and _NO_CHOCOLATE.search(plano):
            continue
        if patron.search(plano):
            return nombre, categoria
    return None, None


def _tipo(plano: str) -> str:
    if _COMBO.search(plano):
        return "combo"
    return "promocional" if _PROMO.search(plano) else "regular"


def _item(etiqueta: str, precio: int, categoria_pagina: str, enlace: str, *, fuente: str, previo: dict | None = None,
          cola: str = "") -> dict | None:
    """`cola` es el texto que sigue al precio («hasta el domingo», «2x1»): solo cuenta para el tipo y la vigencia."""
    plano = _plano(etiqueta)
    nombre, categoria = _producto(plano)
    tamano = _tamano(plano)
    heredado_en_rubro = None
    if nombre is None and previo is not None and tamano is not None:
        nombre, categoria = previo["producto_canonico"], previo["categoria"]  # «Grande $3.200» tras «Latte chico $2.500»
        heredado_en_rubro = bool(previo["en_rubro"])  # no se «blanquea» un producto desconocido por heredarlo
    base = etiqueta.strip(" -–—·:|•*")
    if not base or len(base) > 140:
        return None
    conocido = nombre is not None if heredado_en_rubro is None else heredado_en_rubro
    contexto = f"{plano} {_plano(cola)}".strip()
    tipo = _tipo(contexto)
    vig = _VIGENCIA.search(contexto)
    confianza = 0.9 if (fuente == "jsonld" and conocido) else 0.8 if conocido else 0.5
    return {
        "producto_canonico": nombre or base[:80],
        "producto_nombre": (nombre if nombre and tipo == "regular" else base[:80]) or "Producto",
        "nombre_original": base[:120], "categoria": categoria or categoria_pagina or "Sin categoría",
        "variante_tamano": tamano, "precio_clp": precio, "tipo_precio": tipo,
        "vigencia_texto": vig.group(0) if vig else None, "confianza": confianza, "fuente": fuente,
        "en_rubro": conocido, "enlace": enlace,
    }


def _recorrer_jsonld(nodo: Any, categoria: str, salida: list[tuple[str, str, int]]) -> None:
    if isinstance(nodo, list):
        for x in nodo:
            _recorrer_jsonld(x, categoria, salida)
    elif isinstance(nodo, dict):
        nombre = nodo.get("name") if isinstance(nodo.get("name"), str) else None
        oferta = nodo.get("offers")
        ofertas = oferta if isinstance(oferta, list) else [oferta] if isinstance(oferta, dict) else []
        precio = None
        for o in ofertas + [nodo]:
            if isinstance(o, dict) and o.get("price") not in (None, ""):
                bruto = str(o["price"]).replace(".", "").replace(",", ".") if str(o["price"]).count(".") > 1 else str(o["price"]).replace(",", ".")
                try:
                    precio = int(round(float(bruto)))
                except ValueError:
                    precio = None
                if precio:
                    break
        if nombre and precio and PRECIO_MIN <= precio <= PRECIO_MAX:
            salida.append((categoria, nombre, precio))
        subcat = nombre if nodo.get("@type") in ("MenuSection", "Menu") and nombre else categoria
        for clave, valor in nodo.items():
            if clave in ("offers",) or not isinstance(valor, (dict, list)):
                continue
            _recorrer_jsonld(valor, subcat, salida)


def extraer_jsonld(html: str, url: str) -> list[dict]:
    items: list[dict] = []
    for bloque in _JSONLD.findall(html or ""):
        try:
            datos = json.loads(unescape(bloque).strip())
        except (ValueError, TypeError):
            continue
        hallados: list[tuple[str, str, int]] = []
        _recorrer_jsonld(datos, "", hallados)
        for categoria, nombre, precio in hallados:
            it = _item(nombre, precio, categoria, url, fuente="jsonld")
            if it:
                items.append(it)
    return items


def extraer_html(html: str, url: str) -> list[dict]:
    """Líneas con precio; los encabezados h1-h4 sirven de categoría; soporta «Chico $2.500 · Grande $3.200»."""
    texto = _IGNORADOS.sub(" ", html or "")
    texto = _ENCABEZADO.sub(lambda m: f"\n@@H@@{_limpio(m.group(2))}\n", texto)
    texto = _CORTE.sub("\n", texto)
    categoria_pagina, items, previo_texto, ultimo, encabezado = "", [], "", None, ""
    for crudo in texto.splitlines():
        linea = " ".join(unescape(_ETIQUETA.sub(" ", crudo)).split())
        if not linea:
            continue
        if linea.startswith("@@H@@"):
            titulo = linea[5:].strip()
            _, cat = _producto(_plano(titulo))
            categoria_pagina = cat if cat and not precio_clp(titulo) else titulo[:40]
            previo_texto, ultimo, encabezado = "", None, titulo
            continue
        marcas = list(_PRECIO.finditer(linea))
        if not marcas:
            if _PREFIJO_PRECIO.match(linea):
                continue  # «From:» suelto (tiendas): no es el nombre ni borra el encabezado del producto
            previo_texto = linea
            if len(linea) > 3:
                encabezado = ""  # texto libre entre el título y el precio: ya no es el nombre del producto
            continue
        inicio = 0
        for m in marcas:
            # Tiendas (WooCommerce, Shopify): el nombre del producto es un encabezado y el precio está en la línea siguiente.
            etiqueta = linea[inicio:m.start()].strip()
            if _PREFIJO_PRECIO.match(etiqueta):
                etiqueta = ""  # «From: $30.800» / «Desde $2.500»: el nombre está en el encabezado de arriba
            etiqueta = etiqueta or previo_texto or (encabezado if inicio == 0 else "")
            valor = precio_clp(m.group(0))
            inicio = m.end()
            if valor is None:
                continue
            siguiente = marcas[marcas.index(m) + 1].start() if marcas.index(m) + 1 < len(marcas) else len(linea)
            it = _item(etiqueta, valor, categoria_pagina, url, fuente="html", previo=ultimo, cola=linea[m.end():siguiente])
            if it:
                items.append(it)
                ultimo = it
    return items


_CLAVES_NOMBRE = ("nombre", "name", "title", "titulo")
_CLAVES_PRECIO = ("precio", "price", "precio_clp", "valor")
_RUTA_API = re.compile(r"""fetch\(\s*['"`](/api/[A-Za-z0-9_\-/]+)['"`]""")
_RUTAS_PRIVADAS = ("admin", "cuenta", "pedido", "login", "auth", "usuario", "checkout", "pago")


def rutas_api_publicas(js: str, *, maximo: int = 3) -> list[str]:
    """Rutas `/api/...` que un script de la propia página consulta con fetch (la carta que se pinta desde un JSON público).
    Descarta las que parecen privadas (admin, cuenta, pedido, pago…): solo datos que cualquier visitante ya recibe."""
    rutas = []
    for r in _RUTA_API.findall(js or ""):
        if any(p in r.lower() for p in _RUTAS_PRIVADAS) or r in rutas:
            continue
        rutas.append(r)
    return rutas[:maximo]


def _precio_json(valor: Any) -> int | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    n = int(valor)
    return n if 300 <= n <= 200_000 and n == valor else None


def extraer_json_menu(payload: Any, url: str, *, maximo: int = 400) -> list[dict]:
    """Ítems de un JSON de carta público: listas de objetos con nombre y precio entero. Respeta `disponible: false`."""
    categorias: dict[str, str] = {}
    if isinstance(payload, dict):
        for c in payload.get("categorias") or payload.get("categories") or []:
            if isinstance(c, dict) and c.get("id") is not None and isinstance(c.get("nombre") or c.get("name"), str):
                categorias[str(c["id"])] = (c.get("nombre") or c.get("name")).strip()
    salida: list[dict] = []
    vistos: set[tuple] = set()

    def visitar(nodo: Any) -> None:
        if len(salida) >= maximo:
            return
        if isinstance(nodo, list):
            for x in nodo:
                visitar(x)
        elif isinstance(nodo, dict):
            nombre = next((nodo[k] for k in _CLAVES_NOMBRE if isinstance(nodo.get(k), str) and nodo[k].strip()), None)
            precio = next((p for p in (_precio_json(nodo.get(k)) for k in _CLAVES_PRECIO) if p is not None), None)
            if nombre and precio and nodo.get("disponible", True) is not False:
                cat = nodo.get("categoria") or nodo.get("category")
                it = _item(nombre.strip(), precio, categorias.get(str(cat), cat if isinstance(cat, str) else ""), url, fuente="json_publico")
                if it is not None:
                    clave = (_plano(it["producto_canonico"]), it["variante_tamano"], it["tipo_precio"], it["precio_clp"])
                    if clave not in vistos:
                        vistos.add(clave)
                        it["referencia_externa"] = f"json-{len(salida) + 1}"
                        it["texto"] = texto_observacion(it)
                        salida.append(it)
                return
            for v in nodo.values():
                visitar(v)

    visitar(payload)
    return salida


def extraer_items(html: str, url: str, *, maximo: int = 400) -> list[dict]:
    """JSON-LD primero (más confiable) y HTML después; sin repetir el mismo producto, tamaño, tipo y precio."""
    vistos: set[tuple] = set()
    salida: list[dict] = []
    for it in extraer_jsonld(html, url) + extraer_html(html, url):
        clave = (_plano(it["producto_canonico"]), it["variante_tamano"], it["tipo_precio"], it["precio_clp"])
        if clave in vistos:
            continue
        vistos.add(clave)
        it["referencia_externa"] = f"cafe-{len(salida) + 1}"
        it["texto"] = texto_observacion(it)
        salida.append(it)
        if len(salida) >= maximo:
            break
    return salida


def texto_observacion(it: dict) -> str:
    """Texto estable (mismo contenido → mismo hash): un cambio de precio produce otra observación y queda la historia."""
    partes = [f"[{it['categoria']}] {it['producto_canonico']}"]
    if it["variante_tamano"]:
        partes.append(it["variante_tamano"])
    if it["tipo_precio"] != "regular":
        partes.append(f"({it['tipo_precio']})")
    base = " ".join(partes) + f" · ${it['precio_clp']} CLP"
    return base + (f" · {it['vigencia_texto']}" if it["vigencia_texto"] else "")


def a_senal(it: dict) -> dict:
    """Salida estructurada que valida `InteligenciaMercado.validar_salida_ia` (campos cerrados, precio entero o None)."""
    enlace = it.get("enlace") or ""
    salida = {
        "categoria": it["categoria"], "producto_nombre": it["producto_nombre"], "canal": "web_publica",
        "tipo_precio": it["tipo_precio"], "precio_clp": it["precio_clp"], "moneda": "CLP",
        "extractor_version": EXTRACTOR_VERSION, "confianza": it["confianza"],
        "vigencia_verificable": False,
    }
    if enlace:
        salida["enlace"] = enlace[:300]
    if it["variante_tamano"]:
        salida["variante_tamano"] = it["variante_tamano"]
    if it["vigencia_texto"]:
        salida["vigencia_texto"] = it["vigencia_texto"]
    return salida


def candidatas_carta(base_url: str, html: str, *, maximo: int = 3) -> list[str]:
    """Enlaces de la misma página web que parecen carta, menú o promociones (rastreo acotado, nunca otros dominios)."""
    base = urlparse(base_url)
    vistos: list[str] = []
    for m in re.finditer(r"<a\b[^>]*href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", _IGNORADOS.sub(" ", html or ""), re.S | re.I):
        destino = urljoin(base_url, unescape(m.group(1)).strip())
        p = urlparse(destino)
        if p.scheme != "https" or p.hostname != base.hostname or p.path in ("", "/", base.path):
            continue
        if p.path.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".css", ".js", ".zip")):
            continue
        if _CARTA_ENLACE.search(p.path) or _CARTA_ENLACE.search(_limpio(m.group(2))):
            limpio = destino.split("#")[0]
            if limpio not in vistos and limpio != base_url:
                vistos.append(limpio)
        if len(vistos) >= maximo:
            break
    return vistos


_META_SITIO = re.compile(r"<meta[^>]+(?:property|name)=[\"']og:site_name[\"'][^>]*content=[\"']([^\"']+)[\"']|"
                         r"<meta[^>]+content=[\"']([^\"']+)[\"'][^>]*(?:property|name)=[\"']og:site_name[\"']", re.I)
_TITULO = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
_GENERICAS = re.compile(r"\b(?:carta|men[uú]|menu|inicio|home|productos|bienvenid[oa]s?|oficial|digital|online)\b", re.I)
_TIPOS_NEGOCIO = ("Organization", "LocalBusiness", "CafeOrCoffeeShop", "Restaurant", "FoodEstablishment", "Bakery")


def nombre_comercial(html: str, por_defecto: str = "") -> str:
    """Nombre del negocio según su propia página: og:site_name, JSON-LD de organización o <title> sin «Carta»/«Menú»."""
    texto = html or ""
    m = _META_SITIO.search(texto)
    if m:
        nombre = _limpio(m.group(1) or m.group(2))
        if nombre:
            return nombre[:80]
    for bloque in _JSONLD.findall(texto):
        try:
            datos = json.loads(unescape(bloque).strip())
        except (ValueError, TypeError):
            continue
        nodos = datos if isinstance(datos, list) else datos.get("@graph", [datos]) if isinstance(datos, dict) else []
        for nodo in nodos:
            tipo = nodo.get("@type") if isinstance(nodo, dict) else None
            tipos = tipo if isinstance(tipo, list) else [tipo]
            if isinstance(nodo, dict) and any(x in _TIPOS_NEGOCIO for x in tipos) and isinstance(nodo.get("name"), str) and nodo["name"].strip():
                return _limpio(nodo["name"])[:80]
    t = _TITULO.search(texto)
    if t:
        for parte in re.split(r"\s[|\-–—·:]\s", _limpio(t.group(1))):
            limpia = " ".join(_GENERICAS.sub(" ", parte).split()).strip(" -–—·:|")
            if len(limpia) >= 3:
                return limpia[:80]
    return por_defecto


def clasificar(nombre: str) -> tuple[str | None, str | None, str | None]:
    """(producto canónico, categoría, tamaño) de un nombre de carta, con las mismas reglas que el extractor. Sirve para
    poner los productos de Fadwa en el mismo idioma que los de la competencia."""
    plano = _plano(nombre or "")
    canon, categoria = _producto(plano)
    return canon, categoria, _tamano(plano)


# ---------------------------------------------------------------------------------------------------------------------
# Contacto comercial (IN-04, #201): solo el del NEGOCIO, de su propio sitio. Lo que parece personal se descarta.
# ---------------------------------------------------------------------------------------------------------------------
CORREOS_PERSONALES = frozenset({
    "gmail.com", "googlemail.com", "hotmail.com", "hotmail.es", "hotmail.cl", "outlook.com", "outlook.es", "outlook.cl", "live.com", "live.cl",
    "msn.com", "yahoo.com", "yahoo.es", "yahoo.cl", "icloud.com", "me.com", "protonmail.com", "proton.me", "gmx.com", "aol.com", "mail.com",
})
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_MAILTO = re.compile(r"href=[\"']mailto:([^\"'?]+)", re.I)
_TEL_ENLACE = re.compile(r"href=[\"']tel:([^\"']+)[\"']", re.I)
_CLAVE_TELEFONO = re.compile(r"(?:tel[eé]fono|tel\.|fono|whats\s?app|reservas?|ll[aá]manos|contacto)\W{0,12}", re.I)
_TELEFONO_TEXTO = re.compile(r"(?:\+?56[\s.-]?)?(?:\(?\d{2}\)?[\s.-]?)?\d(?:[\s.-]?\d){6,8}")


def normalizar_telefono_cl(crudo: str | None) -> str | None:
    """Teléfono chileno en forma canónica «+56 9 XXXX XXXX» (celular) o «+56 NN NNNNNNN» (fijo); None si no calza."""
    d = re.sub(r"\D", "", crudo or "")
    if d.startswith("56") and len(d) in (10, 11):
        d = d[2:]
    if len(d) == 9 and d[0] == "9":
        return f"+56 9 {d[1:5]} {d[5:]}"
    if len(d) == 9 and d[0] == "2":            # Región Metropolitana: código de área de 1 dígito + 8
        return f"+56 2 {d[1:5]} {d[5:]}"
    if len(d) == 9 and d[0] in "345678":       # regiones: código de área de 2 dígitos + 7 (Chillán: 42)
        return f"+56 {d[:2]} {d[2:]}"
    return None


def _bloques_jsonld(html: str) -> list[dict]:
    nodos: list[dict] = []
    for bloque in _JSONLD.findall(html or ""):
        try:
            datos = json.loads(unescape(bloque).strip())
        except (ValueError, TypeError):
            continue
        cola = datos if isinstance(datos, list) else [datos]
        while cola:
            n = cola.pop(0)
            if isinstance(n, list):
                cola.extend(n)
            elif isinstance(n, dict):
                nodos.append(n)
                cola.extend(v for v in n.values() if isinstance(v, (dict, list)))
    return nodos


def contacto_comercial(html: str) -> dict:
    """Contacto público del negocio extraído de su propia página.

    Devuelve teléfono, correo comercial, dirección y horario cuando existen, y `descartados`: cuántos datos que parecen personales se
    dejaron fuera (correos de gmail, hotmail…, que el negocio usa como persona y no como empresa). Nunca se infiere ni se completa."""
    texto = html or ""
    telefonos: list[str] = []
    correos: list[str] = []
    descartados = 0
    direccion = horario = None
    for n in _bloques_jsonld(texto):
        tipos = n.get("@type") if isinstance(n.get("@type"), list) else [n.get("@type")]
        if not any(x in _TIPOS_NEGOCIO for x in tipos):
            continue
        for t_ in ([n.get("telephone")] if isinstance(n.get("telephone"), str) else []):
            telefonos.append(t_)
        if isinstance(n.get("email"), str):
            correos.append(n["email"])
        addr = n.get("address")
        if isinstance(addr, dict) and not direccion:
            partes = [str(addr.get(k) or "").strip() for k in ("streetAddress", "addressLocality")]
            direccion = ", ".join(p for p in partes if p)[:200] or None
        elif isinstance(addr, str) and not direccion:
            direccion = addr.strip()[:200] or None
        oh = n.get("openingHours")
        if oh and not horario:
            horario = (", ".join(str(x) for x in oh) if isinstance(oh, list) else str(oh))[:300]
    telefonos += _TEL_ENLACE.findall(texto)
    correos += _MAILTO.findall(texto)
    limpio = _ETIQUETA.sub(" ", _IGNORADOS.sub(" ", texto))
    for m in _CLAVE_TELEFONO.finditer(limpio):                       # número escrito en el texto, solo junto a «teléfono», «reservas»…
        cola = limpio[m.end(): m.end() + 40]
        c = _TELEFONO_TEXTO.match(cola.strip())
        if c:
            telefonos.append(c.group(0))
    correos += _EMAIL.findall(unescape(limpio))
    tel = next((x for x in (normalizar_telefono_cl(u) for u in telefonos) if x), None)
    email = None
    for c in dict.fromkeys(unescape(x).strip().strip(".,;:").lower() for x in correos):   # sin repetir: el mismo correo sale en mailto y en el texto
        if not _EMAIL.fullmatch(c):
            continue
        if c.rsplit("@", 1)[1] in CORREOS_PERSONALES:
            descartados += 1
            continue
        if email is None:
            email = c
    return {"telefono": tel, "email_comercial": email, "direccion": direccion, "horarios": horario, "descartados": descartados}

