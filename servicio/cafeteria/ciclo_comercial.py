"""Ciclo comercial cerrado: panel Chillán, captura rápida y decisiones accionables.

Cruza Competencia + Recetas/Costos + Salón/RevPASH + Club Fadwa. Nunca cambia
precios solos: solo propone, aprueba, ejecuta y mide. Sin inventar montos POS.
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb

from .. import iva, vision, vision_carta
from ..core.permisos import Actor, NoEncontrado
from . import extractor_cafeteria
from .fidelizacion_ledger import saldo_vigente_sql
from .inteligencia_mercado import InteligenciaMercado
from .inteligencia_salon import HORARIOS_POR_DEFECTO, horas_apertura_periodo
from .operacion import Nucleo, TransicionInvalida, _id
from .radar_comercial import RadarComercial, _plano
from .vigilancia_mercado import actor_sistema
from .exportaciones import escritor_csv

_log = logging.getLogger("servicio.ciclo_comercial")

ZONA = ZoneInfo("America/Santiago")
ZONA_PANEL = "Chillán"
DIAS_VENTAS = 30
DIAS_PROMO = 14
UMBRAL_BAJO_MERCADO_PCT = -10.0
# Supuestos EXPLÍCITOS del cálculo de impacto. Todo impacto se expresa en margen NETO (sin IVA) y mensual: es lo que la cafetería se queda.
PASO_MAX_PRECIO_PCT = 8                  # un ajuste de precio sube a lo más 8 % de una vez, en escalones de $100 (no de golpe a la mediana)
ESCENARIOS_ELASTICIDAD = (0.0, -0.5, -1.0)   # cuánto cae la demanda por cada 1 % de alza; sin dato real se muestra sensibilidad (RF-081)
UPLIFT_FRANJA_VALLE_PCT = 15             # venta extra supuesta en una franja valle con combo
RETORNO_SOCIOS_CLUB_PCT = 30             # socios en pausa que se supone vuelven una vez en el mes
# Ingeniería de menú (Kasavana-Smith): sin ventas y costos suficientes no se clasifica nada.
MENU_MIN_PRODUCTOS = 4                   # menos de 4 productos con costo y ventas no permite comparar
MENU_MIN_UNIDADES = 50                   # y menos de 50 unidades en 30 días es ruido, no mezcla de ventas
MENU_REGLA_POPULAR = 0.7                 # popular = al menos el 70 % de lo que le tocaría en un reparto parejo
MENU_ALZA_MAX_PCT = 10                   # alza de un producto de alta rotación y bajo margen: a lo más +10 %, en múltiplos de $100
UPLIFT_PUZZLE_PCT = 15                   # ventas extra supuestas al empujar un producto de buen margen que se vende poco
MENU_MAX_POR_CLASE = 2                   # a Gerencia no se le entregan listas: lo más relevante de cada grupo
TRANSICIONES = {
    "propuesta": ("aprobada", "descartada"),
    "aprobada": ("en_ejecucion", "descartada"),
    "en_ejecucion": ("medida", "descartada"),
    "medida": (),
    "descartada": (),
}
ETIQUETA_TIPO = {
    "ajuste_precio": "Ajuste de precio",
    "combo_hora_valle": "Combo en hora valle",
    "reactivacion_club": "Reactivación Club Fadwa",
    "contraoferta_promo": "Contraoferta a promoción",
    "ingenieria_menu": "Ingeniería de menú",
}
ETIQUETA_ESTADO = {
    "propuesta": "Propuesta",
    "aprobada": "Aprobada",
    "en_ejecucion": "En ejecución",
    "medida": "Medida",
    "descartada": "Descartada",
}
CANALES_CAPTURA = ("instagram", "carta_fisica", "delivery", "web")
CANAL_A_FUENTE = {
    "instagram": "texto_libre",
    "carta_fisica": "texto_libre",
    "delivery": "texto_libre",
    "web": "web_publica",
    "foto_carta": "foto_carta",
    "csv": "csv",
}

# Panel curado Chillán: ubicaciones verificadas + panel histórico.
# Coordenadas WGS84 respecto a Cafetería Fadwa (Arturo Prat 430 Loc 14).
PANEL_CHILLAN: tuple[dict[str, str | float | None], ...] = (
    {
        "clave": "starbucks-el-roble",
        "nombre": "Starbucks",
        "direccion": "El Roble 770, Chillán",
        "latitud": -36.609555,
        "longitud": -72.100633,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "café de cadena",
    },
    {
        "clave": "cafe-eiffel",
        "nombre": "Café Eiffel",
        "direccion": "Chillán",
        "latitud": -36.607993,
        "longitud": -72.095992,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "sureno-cafe",
        "nombre": "Sureño Café",
        "direccion": "Chillán",
        "latitud": -36.608243,
        "longitud": -72.100589,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "bocado-cafe",
        "nombre": "Bocado Cafe",
        "direccion": "Libertad 805, Chillán",
        "latitud": -36.606886,
        "longitud": -72.099036,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "work-cafe-santander",
        "nombre": "Work Café Santander",
        "direccion": "Arauco 600, Chillán",
        "latitud": -36.607631,
        "longitud": -72.103087,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "café bancario",
    },
    {
        "clave": "napoleon-cafe",
        "nombre": "Napoleón Café",
        "direccion": "Vega de Saldías 1025, Chillán",
        "latitud": -36.605301,
        "longitud": -72.094754,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "felice-cafe",
        "nombre": "Felice Café",
        "direccion": "5 de Abril 342, Chillán",
        "latitud": -36.604822,
        "longitud": -72.100245,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "soho-black",
        "nombre": "Soho Black",
        "direccion": "Av. Libertad 455, Chillán",
        "latitud": -36.605668,
        "longitud": -72.104107,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "cafe-alma-ata",
        "nombre": "Café Alma Ata",
        "direccion": "Arauco 161, Chillán",
        "latitud": -36.602294,
        "longitud": -72.100721,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "caberu",
        "nombre": "Caberu",
        "direccion": "Arauco 120, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "cafe-margarita",
        "nombre": "Café Margarita",
        "direccion": "5 de Abril esq. Bulnes, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería",
    },
    {
        "clave": "tentazioni-chichizola",
        "nombre": "Tentazioni Chichizola",
        "direccion": "Constitución 550 Loc 20, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "cafetería / pastelería",
    },
    {
        "clave": "emporio-castillo",
        "nombre": "Emporio Castillo",
        "direccion": "Gamero 899, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "emporio / café",
    },
    {
        "clave": "nativo-roasters",
        "nombre": "Nativo Roasters",
        "direccion": "Av. Vicente Méndez 15, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": "@nativoroaster",
        "url_publica": None,
        "rubro": "café de especialidad, pan y pastelería propia",
    },
    {
        "clave": "new-york-cafe",
        "nombre": "New York Café",
        "direccion": "Padre Alberto Hurtado 988, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": "@newyorkcafecl",
        "url_publica": "https://newyorkcafe.cl",
        "rubro": "café de especialidad",
    },
    {
        "clave": "la-raza-coffee",
        "nombre": "La Raza Coffee",
        "direccion": "Bulnes 998, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": "@laraza_coffee",
        "url_publica": "https://larazacoffee.cl/pages/nuestras-cafeterias",
        "rubro": "tostaduría, café de especialidad, pastelería y brunch",
    },
    {
        "clave": "farol-cafeteria",
        "nombre": "Farol Cafetería",
        "direccion": "Vega de Saldías 568, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "café de especialidad y pastelería de autor",
    },
    {
        "clave": "detras-de-la-taza",
        "nombre": "Detrás de la Taza",
        "direccion": "Av. Paul Harris 1118, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": "@detrasdelataza",
        "url_publica": "https://linktr.ee/detrasdelataza",
        "rubro": "café, tostaduría y formación",
    },
    {
        "clave": "turquesa-cafe",
        "nombre": "Turquesa Café",
        "direccion": "Arauco 1031, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": "@turquesa_cafe",
        "url_publica": "https://turquesacafe.cl",
        "rubro": "desayunos, waffles, panqueques y cafés",
    },
    {
        "clave": "cafe-revel",
        "nombre": "Café Revel",
        "direccion": "Itata 525, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": "@caferevel",
        "url_publica": None,
        "rubro": "cafetería, tortas y dulces",
    },
    {
        "clave": "brunchi-market",
        "nombre": "Brunchi Market",
        "direccion": "Av. Argentina 631, Chillán",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": None,
        "url_publica": None,
        "rubro": "brunch",
    },
    {
        "clave": "bocaccio",
        "nombre": "Bocaccio",
        "direccion": "VIVO Outlet Chillán, Av. Vicente Méndez",
        "latitud": None,
        "longitud": None,
        "cuenta_instagram": None,
        "url_publica": "https://bocaccio.cl",
        "rubro": "heladería artesanal, cafetería y brunch",
    },
)


def _ahora() -> datetime:
    return datetime.now(ZONA)


def _iso(valor) -> str | None:
    if valor is None:
        return None
    if hasattr(valor, "isoformat"):
        return valor.isoformat()
    return str(valor)


def escalon_precio(precio: int, mediana: int) -> int | None:
    """Precio sugerido: un escalón hacia la mediana del mercado (a lo más +PASO_MAX_PRECIO_PCT %, múltiplo de $100), sin pasarla.
    None si ya está en la mediana o sobre ella. Antes se saltaba de una vez a la mediana completa (+40 % en un producto bajo)."""
    precio, mediana = int(precio), int(mediana)
    if precio <= 0 or mediana <= precio:
        return None
    tope = min(mediana, precio * (100 + PASO_MAX_PRECIO_PCT) // 100)
    nuevo = (tope // 100) * 100
    if nuevo <= precio:
        nuevo = (precio // 100 + 1) * 100      # al menos un escalón de $100
    nuevo = min(nuevo, mediana)
    return nuevo if nuevo > precio else None


def escenarios_margen_precio(precio: int, nuevo: int, costo: int, unidades: int, neto) -> dict[float, int]:
    """Cambio mensual del MARGEN NETO (CLP) al pasar de `precio` a `nuevo`, para cada elasticidad. `neto(p)` quita el IVA de un precio.
    Elasticidad 0 = nadie compra menos; -1 = cada 1 % de alza quita 1 % de unidades. El IVA no es ingreso de la cafetería."""
    pct = (nuevo - precio) / precio
    base = (neto(precio) - costo) * unidades
    salida = {}
    for e in ESCENARIOS_ELASTICIDAD:
        unidades_nuevas = max(0.0, unidades * (1 + e * pct))
        salida[e] = int(round(unidades_nuevas * (neto(nuevo) - costo) - base))
    return salida


def ratio_margen(productos: list[dict]) -> float | None:
    """Margen neto / precio neto, ponderado por unidades vendidas (mínimo 1). None si ningún producto tiene costo de receta."""
    util = [p for p in productos if p.get("margen_clp") is not None and p.get("precio_neto_clp")]
    peso = lambda p: max(int(p.get("unidades_vendidas") or 0), 1)  # noqa: E731
    den = sum(p["precio_neto_clp"] * peso(p) for p in util)
    return sum(p["margen_clp"] * peso(p) for p in util) / den if den else None


def clasificar_menu(productos: list[dict]) -> dict:
    """Ingeniería de menú. Cada producto (con costo de receta y ventas) cae en uno de cuatro grupos:
    estrella (popular y de margen alto), caballo (popular, margen bajo), puzzle (poco popular, margen alto) o perro (ambos bajos).
    Popular = vende al menos MENU_REGLA_POPULAR del reparto parejo; margen alto = margen neto unitario sobre el promedio ponderado por unidades.
    Devuelve {} si no hay datos suficientes: mejor no clasificar que clasificar con ruido."""
    util = [p for p in productos if p.get("margen_clp") is not None and int(p.get("unidades_vendidas") or 0) > 0]
    total = sum(int(p["unidades_vendidas"]) for p in util)
    if len(util) < MENU_MIN_PRODUCTOS or total < MENU_MIN_UNIDADES:
        return {}
    promedio = sum(p["margen_clp"] * int(p["unidades_vendidas"]) for p in util) / total
    umbral = MENU_REGLA_POPULAR * total / len(util)
    margen_total = sum(p["margen_clp"] * int(p["unidades_vendidas"]) for p in util)
    filas = []
    for p in util:
        u = int(p["unidades_vendidas"])
        popular, alto = u >= umbral, p["margen_clp"] >= promedio
        clase = ("estrella" if alto else "caballo") if popular else ("puzzle" if alto else "perro")
        filas.append({**p, "clase": clase, "participacion_ventas_pct": round(u * 100 / total, 1),
                      "participacion_margen_pct": round(p["margen_clp"] * u * 100 / margen_total, 1) if margen_total else None,
                      "margen_vs_promedio_pct": round((p["margen_clp"] - promedio) * 100 / promedio, 1) if promedio else None})
    return {"productos": filas, "margen_promedio_clp": round(promedio), "umbral_popular_unidades": round(umbral, 1), "unidades_total": total}


def escalon_menu(precio: int) -> int | None:
    """Siguiente múltiplo de $100 sobre el precio, solo si el alza no pasa de MENU_ALZA_MAX_PCT. En productos baratos un escalón de $100 es
    demasiado alza y no se propone."""
    precio = int(precio)
    nuevo = (precio // 100 + 1) * 100
    return nuevo if precio > 0 and (nuevo - precio) * 100 <= precio * MENU_ALZA_MAX_PCT else None


def unidades_de_equilibrio(sacrificio_mensual_clp: int, margen_unitario_clp: int) -> int | None:
    """Ventas al mes que hay que proteger para que ceder margen en una respuesta de precio se pague. None si no se puede calcular."""
    if sacrificio_mensual_clp <= 0 or margen_unitario_clp <= 0:
        return None
    return -(-sacrificio_mensual_clp // margen_unitario_clp)


class CicloComercial(Nucleo):
    """Panel Chillán + captura + motor de decisiones comerciales."""

    def _radar(self) -> RadarComercial:
        return RadarComercial(self.c)

    def _neto(self):
        """Función que quita el IVA de un precio con la tasa vigente de la plataforma."""
        tasa = iva.tasa(self.c)
        return lambda precio: iva.neto_desde_precio(int(precio), tasa)

    def _mi(self) -> InteligenciaMercado:
        return InteligenciaMercado(self.c)

    # ------------------------------------------------------------------ Panel Chillán
    def sembrar_panel_chillan(self, actor: Actor, empresa_id: str) -> dict:
        """Siembra idempotente de los 9 competidores curados. Acción explícita desde UI."""
        actor.exigir("gestionar_fuentes_mercado", empresa_id, None)
        mi = self._mi()
        sistema = actor_sistema(empresa_id)
        creados = existentes = 0
        detalle: list[dict] = []
        with self.c.transaction():
            for sem in PANEL_CHILLAN:
                clave = sem["clave"]
                ya = self.c.execute(
                    "SELECT competidor_id FROM mi_panel_chillan_semillas "
                    "WHERE empresa_id = %s AND clave = %s",
                    (empresa_id, clave),
                ).fetchone()
                if ya:
                    existentes += 1
                    # Enriquece coords/dirección si la semilla verificada trae datos nuevos.
                    lat_e, lon_e = sem.get("latitud"), sem.get("longitud")
                    if lat_e is not None and lon_e is not None:
                        self.c.execute(
                            "UPDATE mi_competidor_perfil SET "
                            "direccion = COALESCE(direccion, %s), "
                            "latitud = COALESCE(latitud, %s), longitud = COALESCE(longitud, %s), "
                            "actualizado_en = clock_timestamp() "
                            "WHERE empresa_id = %s AND competidor_id = %s",
                            (sem["direccion"] or None, lat_e, lon_e, empresa_id, ya[0]),
                        )
                        self.c.execute(
                            "UPDATE mi_panel_chillan_semillas SET "
                            "latitud = COALESCE(latitud, %s), longitud = COALESCE(longitud, %s), "
                            "direccion = CASE WHEN direccion = '' OR direccion IS NULL THEN %s ELSE direccion END "
                            "WHERE empresa_id = %s AND clave = %s",
                            (lat_e, lon_e, sem["direccion"] or "", empresa_id, clave),
                        )
                    detalle.append({"clave": clave, "competidor_id": ya[0], "estado": "ya_existia"})
                    continue
                # Reusar competidor homónimo en la misma zona si ya estaba.
                homonimo = self.c.execute(
                    "SELECT id FROM mi_competidores WHERE empresa_id = %s "
                    "AND lower(nombre) = lower(%s) AND lower(zona) = lower(%s)",
                    (empresa_id, sem["nombre"], ZONA_PANEL),
                ).fetchone()
                if homonimo:
                    cid = homonimo[0]
                else:
                    r = mi.registrar_competidor(
                        sistema, empresa_id, sem["nombre"], "cafeteria", ZONA_PANEL,
                        url_publica=sem.get("url_publica"),
                        cuenta_profesional=sem.get("cuenta_instagram"),
                        clave=f"panel-chillan-{clave}",
                    )
                    cid = r["competidor_id"]
                lat = sem.get("latitud")
                lon = sem.get("longitud")
                self.c.execute(
                    "INSERT INTO mi_panel_chillan_semillas "
                    "(empresa_id, clave, competidor_id, nombre, direccion, cuenta_instagram, url_publica, rubro, "
                    "latitud, longitud) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (empresa_id, clave) DO NOTHING",
                    (
                        empresa_id, clave, cid, sem["nombre"], sem["direccion"] or "",
                        sem.get("cuenta_instagram"), sem.get("url_publica"), sem["rubro"] or "cafeteria",
                        lat, lon,
                    ),
                )
                self.c.execute(
                    "INSERT INTO mi_competidor_perfil "
                    "(empresa_id, competidor_id, direccion, latitud, longitud, fuente_perfil, actualizado_en) "
                    "VALUES (%s, %s, %s, %s, %s, 'panel_chillan', clock_timestamp()) "
                    "ON CONFLICT (empresa_id, competidor_id) DO UPDATE SET "
                    "direccion = COALESCE(mi_competidor_perfil.direccion, EXCLUDED.direccion), "
                    "latitud = COALESCE(EXCLUDED.latitud, mi_competidor_perfil.latitud), "
                    "longitud = COALESCE(EXCLUDED.longitud, mi_competidor_perfil.longitud), "
                    "fuente_perfil = COALESCE(mi_competidor_perfil.fuente_perfil, EXCLUDED.fuente_perfil), "
                    "actualizado_en = clock_timestamp()",
                    (empresa_id, cid, sem["direccion"] or None, lat, lon),
                )
                # Fuente manual de captura (pendiente) si tiene URL pública y no hay fuente aún.
                url = (sem.get("url_publica") or "").strip()
                if url.startswith("https://"):
                    existe_f = self.c.execute(
                        "SELECT 1 FROM mi_fuentes WHERE empresa_id = %s AND lower(url) = lower(%s)",
                        (empresa_id, url),
                    ).fetchone()
                    if not existe_f:
                        try:
                            mi.registrar_fuente(
                                sistema, empresa_id, cid, url, "web_publica",
                                "Panel Chillán", "Sitio comercial público del panel curado",
                                uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=365),
                                cuota_diaria_items=400, clave=f"panel-f-{clave}",
                            )
                            self.c.execute(
                                "UPDATE mi_fuentes SET canal_captura = 'web_publica' "
                                "WHERE empresa_id = %s AND lower(url) = lower(%s)",
                                (empresa_id, url),
                            )
                        except TransicionInvalida:
                            pass
                # Fuente manual interna para captura por texto/foto (siempre).
                self._asegurar_fuente_captura(sistema, empresa_id, cid, clave, "texto_libre")
                creados += 1
                detalle.append({"clave": clave, "competidor_id": cid, "estado": "creado"})
        return {
            "creados": creados,
            "ya_existian": existentes,
            "total_panel": len(PANEL_CHILLAN),
            "competidores": detalle,
            "modifica_precios": False,
        }

    def _asegurar_fuente_captura(
        self, actor_reg: Actor, empresa_id: str, competidor_id: str, clave: str, canal: str,
    ) -> str:
        """Fuente manual interna para captura. Idempotente por URL sintética."""
        url = f"https://captura.local/{empresa_id}/{competidor_id}/{canal}"
        fila = self.c.execute(
            "SELECT id, estado FROM mi_fuentes WHERE empresa_id = %s AND lower(url) = lower(%s)",
            (empresa_id, url),
        ).fetchone()
        if fila:
            self.c.execute(
                "UPDATE mi_fuentes SET canal_captura = %s WHERE empresa_id = %s AND id = %s",
                (canal, empresa_id, fila[0]),
            )
            return fila[0]
        mi = self._mi()
        r = mi.registrar_fuente(
            actor_reg, empresa_id, competidor_id, url, "manual",
            "Captura rápida", "Captura manual de carta o promoción (texto, foto o CSV)",
            uso_comercial=True, vigencia_hasta=date.today() + timedelta(days=730),
            cuota_diaria_items=500, clave=f"captura-{clave}-{canal}",
        )
        self.c.execute(
            "UPDATE mi_fuentes SET canal_captura = %s WHERE empresa_id = %s AND id = %s",
            (canal, empresa_id, r["fuente_id"]),
        )
        return r["fuente_id"]

    def _aprobar_fuente_si_pendiente(self, actor: Actor, empresa_id: str, fuente_id: str) -> None:
        fila = self.c.execute(
            "SELECT estado, registrado_por FROM mi_fuentes WHERE empresa_id = %s AND id = %s",
            (empresa_id, fuente_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("fuente no encontrada")
        estado, reg_por = fila
        if estado == "aprobada":
            return
        if estado not in ("pendiente", "suspendida"):
            raise TransicionInvalida(f"la fuente no se puede usar en estado «{estado}»")
        if reg_por == actor.usuario_id:
            # Quien registra no aprueba: usa un actor distinto (sistema ya registró).
            raise TransicionInvalida(
                "no puedes aprobar una fuente que registraste tú; pide a otra persona o usa la siembra del panel"
            )
        self._mi().aprobar_fuente(actor, empresa_id, fuente_id, "habilitar captura rápida de carta")

    def panel_chillan_estado(self, actor: Actor, empresa_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        from .geo_competencia import FADWA_CHILLAN, haversine_m, minutos_caminata
        filas = self.c.execute(
            "SELECT s.clave, s.competidor_id, s.nombre, s.direccion, s.cuenta_instagram, s.url_publica, s.rubro, "
            "c.activo, "
            "(SELECT count(*) FROM mi_precios_observados p WHERE p.empresa_id = s.empresa_id "
            " AND p.competidor_id = s.competidor_id) AS precios, "
            "(SELECT max(p.observado_en) FROM mi_precios_observados p WHERE p.empresa_id = s.empresa_id "
            " AND p.competidor_id = s.competidor_id) AS ultimo_precio, "
            "COALESCE(p.latitud, s.latitud), COALESCE(p.longitud, s.longitud) "
            "FROM mi_panel_chillan_semillas s "
            "JOIN mi_competidores c ON c.empresa_id = s.empresa_id AND c.id = s.competidor_id "
            "LEFT JOIN mi_competidor_perfil p ON p.empresa_id = s.empresa_id AND p.competidor_id = s.competidor_id "
            "WHERE s.empresa_id = %s AND s.activo "
            "ORDER BY s.nombre",
            (empresa_id,),
        ).fetchall()
        competidores = []
        for r in filas:
            lat = float(r[10]) if r[10] is not None else None
            lon = float(r[11]) if r[11] is not None else None
            dist = (
                int(round(haversine_m(FADWA_CHILLAN["latitud"], FADWA_CHILLAN["longitud"], lat, lon)))
                if lat is not None and lon is not None else None
            )
            competidores.append({
                "clave": r[0], "competidor_id": r[1], "nombre": r[2], "direccion": r[3],
                "cuenta_instagram": r[4], "url_publica": r[5], "rubro": r[6], "activo": bool(r[7]),
                "precios_capturados": int(r[8] or 0),
                "ultimo_precio_en": _iso(r[9]),
                "con_precios": int(r[8] or 0) > 0,
                "latitud": lat, "longitud": lon,
                "distancia_m": dist,
                "minutos_caminata": minutos_caminata(dist),
            })
        con = sum(1 for c in competidores if c["con_precios"])
        return {
            "total": len(competidores),
            "con_precios": con,
            "cobertura_pct": round(con * 100 / len(competidores), 1) if competidores else 0.0,
            "competidores": competidores,
            "sembrado": len(competidores) > 0,
            "modifica_precios": False,
        }

    # ------------------------------------------------------------------ Captura rápida
    def _fuente_para_captura(
        self, actor: Actor, empresa_id: str, competidor_id: str, canal_captura: str,
    ) -> tuple[str, str]:
        if self.c.execute(
            "SELECT 1 FROM mi_competidores WHERE empresa_id = %s AND id = %s AND activo",
            (empresa_id, competidor_id),
        ).fetchone() is None:
            raise NoEncontrado("competidor no encontrado")
        # Preferir fuente aprobada del competidor con el canal; si no, cualquier aprobada; si no, crear.
        fila = self.c.execute(
            "SELECT id FROM mi_fuentes WHERE empresa_id = %s AND competidor_id = %s "
            "AND estado = 'aprobada' AND (canal_captura = %s OR canal_captura IS NULL) "
            "ORDER BY CASE WHEN canal_captura = %s THEN 0 ELSE 1 END, id LIMIT 1",
            (empresa_id, competidor_id, canal_captura, canal_captura),
        ).fetchone()
        if fila:
            return competidor_id, fila[0]
        sistema = actor_sistema(empresa_id)
        clave = hashlib.sha256(f"{competidor_id}:{canal_captura}".encode()).hexdigest()[:12]
        fid = self._asegurar_fuente_captura(sistema, empresa_id, competidor_id, clave, canal_captura)
        self._aprobar_fuente_si_pendiente(actor, empresa_id, fid)
        return competidor_id, fid

    def _persistir_items(
        self,
        actor: Actor,
        empresa_id: str,
        competidor_id: str,
        fuente_id: str,
        items: list[dict],
        *,
        canal: str,
        notas: str = "",
    ) -> dict:
        """Misma cadena que CSV: recolección → señales → precios observados (historial A→B→A)."""
        actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
        validos = [it for it in items if it.get("precio_clp")]
        if not validos:
            raise TransicionInvalida("no hay ítems con precio legible para guardar")
        mi = self._mi()
        radar = self._radar()
        radar.asegurar_catalogo_base(empresa_id)
        payload = []
        for i, it in enumerate(validos, start=1):
            texto = it.get("texto") or extractor_cafeteria.texto_observacion(it)
            if notas:
                texto = f"{texto} · {notas[:120]}"
            it["texto"] = texto
            it["referencia_externa"] = it.get("referencia_externa") or f"cap-{canal}-{i}"
            payload.append({
                "referencia_externa": it["referencia_externa"],
                "texto": texto,
                "enlace": it.get("enlace"),
                "fecha_publicacion": _ahora().isoformat(),
            })
        res = mi.ejecutar_recoleccion(actor, empresa_id, fuente_id, items=payload, http_status=200)
        nuevas = set(res.get("observaciones") or [])
        recoleccion_id = res.get("recoleccion_id")
        from .inteligencia_mercado import _sha256
        senales = precios = 0
        vista = []
        for it in validos:
            texto = (it.get("texto") or "").strip()
            fila = self.c.execute(
                "SELECT id FROM mi_observaciones WHERE empresa_id = %s AND fuente_id = %s AND contenido_sha256 = %s",
                (empresa_id, fuente_id, _sha256(texto)),
            ).fetchone()
            if fila is None:
                continue
            oid = fila[0]
            sen = None
            if oid in nuevas:
                try:
                    salida = extractor_cafeteria.a_senal(it)
                    # Canal libre en BD; etiquetamos el origen de la captura.
                    if canal == "instagram":
                        salida["canal"] = "instagram"
                    elif canal == "delivery":
                        salida["canal"] = "delivery"
                    elif canal == "carta_fisica":
                        salida["canal"] = "carta_fisica"
                    else:
                        salida["canal"] = salida.get("canal") or "web_publica"
                    sen = mi.registrar_senal(actor, empresa_id, oid, salida)
                    senales += 1
                except TransicionInvalida:
                    sen = None
            try:
                pid = radar.registrar_precio_observado(
                    empresa_id, competidor_id=competidor_id, fuente_id=fuente_id,
                    recoleccion_id=recoleccion_id, observacion_id=oid,
                    senal_id=(sen or {}).get("senal_id"),
                    producto_nombre=it["producto_canonico"], precio_clp=it["precio_clp"],
                    tipo_precio=it["tipo_precio"], confianza=it.get("confianza") or 0.7,
                    nombre_original=it.get("nombre_original"), variante_tamano=it.get("variante_tamano"),
                    categoria=it.get("categoria") or "", enlace=it.get("enlace"),
                )
                precios += 1
                vista.append({
                    "precio_id": pid,
                    "producto": it["producto_canonico"],
                    "variante": it.get("variante_tamano"),
                    "precio_clp": it["precio_clp"],
                    "tipo_precio": it["tipo_precio"],
                })
            except Exception as error:  # noqa: BLE001
                _log.exception("no se pudo guardar precio de captura %s", it.get("producto_canonico"))
                raise TransicionInvalida(
                    f"no se pudo guardar el precio de «{it.get('producto_canonico') or 'ítem'}»: {error}"
                ) from error
        if precios == 0:
            raise TransicionInvalida(
                "no se pudo guardar ningún precio de la captura; revisa el texto o el archivo e inténtalo de nuevo"
            )
        return {
            **res,
            "items_recibidos": len(items),
            "items_con_precio": len(validos),
            "senales_creadas": senales,
            "precios_guardados": precios,
            "vista_previa": vista,
            "modifica_precios": False,
        }

    def captura_texto(
        self, actor: Actor, empresa_id: str, *, competidor_id: str, texto: str,
        canal: str = "carta_fisica", notas: str = "",
    ) -> dict:
        actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
        if canal not in CANALES_CAPTURA:
            raise TransicionInvalida("canal de captura no reconocido")
        items = vision_carta.items_desde_texto(texto, canal=canal)
        if not items:
            raise TransicionInvalida("no se encontraron productos con precio en el texto pegado")
        canal_fuente = CANAL_A_FUENTE.get(canal, "texto_libre")
        _, fuente_id = self._fuente_para_captura(actor, empresa_id, competidor_id, canal_fuente)
        return self._persistir_items(
            actor, empresa_id, competidor_id, fuente_id, items, canal=canal, notas=notas or "",
        )

    def captura_imagen(
        self, actor: Actor, empresa_id: str, *, competidor_id: str,
        contenido: bytes, tipo_mime: str, canal: str = "carta_fisica",
        solo_vista_previa: bool = False, confirmar: bool = False,
        proveedor: Any = None, entorno: dict | None = None,
    ) -> dict:
        actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
        if canal not in CANALES_CAPTURA:
            raise TransicionInvalida("canal de captura no reconocido")
        # Primero magic bytes / lectura (422); luego proveedor ausente (503).
        try:
            items = vision_carta.extraer_de_imagen(
                contenido, tipo_mime, proveedor=proveedor, entorno=entorno,
            )
        except vision.VisionNoConfigurada as error:
            raise vision.VisionNoConfigurada(
                "La lectura automática de imágenes no está habilitada en este ambiente. "
                "Usa captura por texto o carga CSV."
            ) from error
        con_precio = [it for it in items if it.get("precio_clp")]
        vista = [
            {
                "producto": it["producto_canonico"],
                "nombre_original": it.get("nombre_original"),
                "variante": it.get("variante_tamano"),
                "precio_clp": it.get("precio_clp"),
                "tipo_precio": it["tipo_precio"],
                "confianza": it.get("confianza"),
                "nota": it.get("nota"),
            }
            for it in items
        ]
        if solo_vista_previa or not confirmar:
            return {
                "vista_previa": vista,
                "items_extraidos": len(items),
                "items_con_precio": len(con_precio),
                "guardado": False,
                "modifica_precios": False,
                "mensaje": (
                    "Revisa los ítems y confirma para guardarlos."
                    if con_precio else
                    "No se leyeron precios claros; completa por texto o CSV."
                ),
            }
        if not con_precio:
            raise TransicionInvalida("no hay ítems con precio legible para guardar")
        _, fuente_id = self._fuente_para_captura(actor, empresa_id, competidor_id, "foto_carta")
        res = self._persistir_items(
            actor, empresa_id, competidor_id, fuente_id, con_precio, canal=canal,
        )
        res["guardado"] = True
        res["vista_previa_extraccion"] = vista
        return res

    # ------------------------------------------------------------------ KPIs y listado
    def _cobertura_panel(self, empresa_id: str) -> dict:
        total = self.c.execute(
            "SELECT count(*) FROM mi_competidores WHERE empresa_id = %s AND activo",
            (empresa_id,),
        ).fetchone()[0]
        con = self.c.execute(
            "SELECT count(DISTINCT competidor_id) FROM mi_precios_observados WHERE empresa_id = %s",
            (empresa_id,),
        ).fetchone()[0]
        # Preferir panel curado si está sembrado.
        panel = self.c.execute(
            "SELECT count(*) FROM mi_panel_chillan_semillas WHERE empresa_id = %s AND activo",
            (empresa_id,),
        ).fetchone()[0]
        if panel:
            con_panel = self.c.execute(
                "SELECT count(DISTINCT s.competidor_id) FROM mi_panel_chillan_semillas s "
                "JOIN mi_precios_observados p ON p.empresa_id = s.empresa_id AND p.competidor_id = s.competidor_id "
                "WHERE s.empresa_id = %s AND s.activo",
                (empresa_id,),
            ).fetchone()[0]
            return {
                "competidores_con_precios_vigentes": int(con_panel),
                "total_competidores_activos": int(panel),
                "cobertura_pct": round(con_panel * 100 / panel, 1) if panel else 0.0,
                "origen": "panel_chillan",
            }
        return {
            "competidores_con_precios_vigentes": int(con),
            "total_competidores_activos": int(total),
            "cobertura_pct": round(con * 100 / total, 1) if total else 0.0,
            "origen": "todos",
        }

    def _revpash_horas_valle(self, empresa_id: str, sucursal_id: str) -> dict:
        desde = _ahora() - timedelta(days=DIAS_VENTAS)
        params = self.c.execute(
            "SELECT horarios FROM salon_parametros WHERE empresa_id = %s AND sucursal_id = %s",
            (empresa_id, sucursal_id),
        ).fetchone()
        horarios = params[0] if params and params[0] else HORARIOS_POR_DEFECTO
        # DOW y HOUR en la misma zona (Chile): evita cruzar medianoche CLT con UTC.
        filas = self.c.execute(
            "SELECT EXTRACT(DOW FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int AS dia, "
            "EXTRACT(HOUR FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int AS hora, "
            "COALESCE(SUM(total_clp), 0), count(*), COALESCE(SUM(comensales), 0) "
            "FROM v_ds_visita_salon "
            "WHERE empresa_id = %s AND sucursal_id = %s AND estado = 'liquidada' "
            "AND COALESCE(liquidada_en, abierta_en) >= %s "
            "GROUP BY 1, 2",
            (empresa_id, sucursal_id, desde),
        ).fetchall()
        asientos = self.c.execute(
            "SELECT COALESCE(SUM(asientos), 0) FROM mesas "
            "WHERE empresa_id = %s AND sucursal_id = %s AND activa",
            (empresa_id, sucursal_id),
        ).fetchone()[0]
        horas_periodo = horas_apertura_periodo(
            horarios, (desde.date() if hasattr(desde, "date") else desde), date.today(),
        )
        venta_total = self.c.execute(
            "SELECT COALESCE(SUM(total_clp), 0) FROM v_ds_visita_salon "
            "WHERE empresa_id = %s AND sucursal_id = %s AND estado = 'liquidada' "
            "AND COALESCE(liquidada_en, abierta_en) >= %s",
            (empresa_id, sucursal_id, desde),
        ).fetchone()[0]
        denom = float(asientos or 0) * float(horas_periodo or 0)
        revpash = int(round(float(venta_total) / denom)) if denom > 0 and venta_total else None
        # Sin visitas liquidadas: no inventar franjas valle ni KPI en 0.
        if not filas:
            return {
                "revpash_clp": revpash,
                "revpash_horas_valle_clp": None,
                "franjas_valle": [],
                "asientos_activos": int(asientos or 0),
                "con_datos_salon": False,
            }
        # PostgreSQL DOW: 0=domingo … 6=sábado; horarios usa lun=0.
        abiertas: list[tuple[int, int, int, int, int]] = []
        for dia_pg, hora, venta, visitas, comensales in filas:
            dia_lun = (int(dia_pg) - 1) % 7  # dom(0)→6, lun(1)→0
            hconf = horarios[dia_lun] if dia_lun < len(horarios) else None
            if isinstance(hconf, dict) and hconf.get("cerrado"):
                continue
            if isinstance(hconf, dict):
                try:
                    ap = int(str(hconf.get("apertura", "08:00")).split(":")[0])
                    ci = int(str(hconf.get("cierre", "20:00")).split(":")[0])
                except (TypeError, ValueError):
                    ap, ci = 8, 20
                if not (ap <= int(hora) < ci if ap < ci else (int(hora) >= ap or int(hora) < ci)):
                    continue
            abiertas.append((dia_lun, int(hora), int(venta or 0), int(visitas or 0), int(comensales or 0)))
        # Completar solo franjas abiertas del horario que faltan (con datos reales de otras).
        for dia_lun in range(7):
            hconf = horarios[dia_lun] if dia_lun < len(horarios) else None
            if isinstance(hconf, dict) and hconf.get("cerrado"):
                continue
            try:
                ap = int(str((hconf or {}).get("apertura", "08:00")).split(":")[0])
                ci = int(str((hconf or {}).get("cierre", "20:00")).split(":")[0])
            except (TypeError, ValueError, AttributeError):
                ap, ci = 8, 20
            horas = range(ap, ci) if ap < ci else list(range(ap, 24)) + list(range(0, ci))
            for h in horas:
                if not any(d == dia_lun and hr == h for d, hr, *_ in abiertas):
                    abiertas.append((dia_lun, h, 0, 0, 0))
        abiertas.sort(key=lambda x: (x[2], x[3], x[0], x[1]))
        valles = abiertas[:2]
        venta_valle = sum(v[2] for v in valles) if valles else 0
        semanas = max(1, DIAS_VENTAS // 7)
        denom_valle = float(asientos or 0) * 2.0 * semanas if asientos else 0
        revpash_valle = int(round(venta_valle / denom_valle)) if denom_valle > 0 else None
        return {
            "revpash_clp": revpash,
            "revpash_horas_valle_clp": revpash_valle,
            "franjas_valle": [
                {"dia": d, "hora": h, "venta_clp": v, "visitas": vis, "comensales": com}
                for d, h, v, vis, com in valles
            ],
            "asientos_activos": int(asientos or 0),
            "con_datos_salon": True,
        }

    def _socios_recuperables(self, empresa_id: str, sucursal_id: str | None = None) -> dict:
        desde_min = _ahora() - timedelta(days=45)
        desde_max = _ahora() - timedelta(days=14)
        filas = self.c.execute(
            f"SELECT s.id, s.nombre, s.nivel, {saldo_vigente_sql('s')}, s.consentimiento_whatsapp, "
            f"MAX(cu.liquidada_en) AS ultima, count(cu.id) AS visitas "
            f"FROM fidelizacion_socios s "
            f"JOIN cuentas cu ON cu.empresa_id = s.empresa_id AND cu.socio_fidelizacion_id = s.id "
            f"AND cu.estado = 'liquidada' "
            f"{'AND cu.sucursal_id = %s ' if sucursal_id else ''}"
            f"WHERE s.empresa_id = %s AND NOT s.opt_out_campanas "
            f"GROUP BY s.empresa_id, s.id, s.nombre, s.nivel, s.saldo_puntos, s.consentimiento_whatsapp "
            f"HAVING count(cu.id) >= 2 "
            f"AND MAX(cu.liquidada_en) BETWEEN %s AND %s "
            f"ORDER BY MAX(cu.liquidada_en)",
            ((sucursal_id, empresa_id, desde_min, desde_max) if sucursal_id
             else (empresa_id, desde_min, desde_max)),
        ).fetchall()
        socios = [
            {
                "socio_id": r[0], "nombre": r[1], "nivel": r[2], "saldo_puntos": int(r[3] or 0),
                "canal_whatsapp": bool(r[4]), "ultima_visita_en": _iso(r[5]),
                "visitas": int(r[6]),
                "dias_sin_visita": ( _ahora() - r[5] ).days if r[5] else None,
            }
            for r in filas
        ]
        return {"count": len(socios), "socios": socios}

    def listar_decisiones(
        self, actor: Actor, empresa_id: str, *, sucursal_id: str | None = None, estado: str | None = None,
    ) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, sucursal_id)
        params: list[Any] = [empresa_id]
        where = ["empresa_id = %s"]
        if sucursal_id:
            where.append("(sucursal_id IS NULL OR sucursal_id = %s)")
            params.append(sucursal_id)
        if estado:
            if estado not in ETIQUETA_ESTADO:
                raise TransicionInvalida("estado de decisión no reconocido")
            where.append("estado = %s")
            params.append(estado)
        filas = self.c.execute(
            "SELECT id, sucursal_id, tipo, estado, prioridad, titulo, resumen, accion_sugerida, "
            "producto_id, competidor_id, franja_dia, franja_hora, socios_objetivo_count, "
            "impacto_mensual_estimado_clp, base_calculo, evidencia, baseline, resultado_real, "
            "dedup_clave, creada_en, actualizada_en, aprobada_en, iniciada_en, medida_en, descartada_motivo "
            f"FROM mi_decisiones_comerciales WHERE {' AND '.join(where)} "
            "ORDER BY CASE estado WHEN 'propuesta' THEN 0 WHEN 'aprobada' THEN 1 "
            "WHEN 'en_ejecucion' THEN 2 WHEN 'medida' THEN 3 ELSE 4 END, "
            "prioridad ASC, creada_en DESC",
            params,
        ).fetchall()
        decisiones = []
        for r in filas:
            decisiones.append({
                "decision_id": r[0], "sucursal_id": r[1], "tipo": r[2],
                "tipo_etiqueta": ETIQUETA_TIPO.get(r[2], r[2]),
                "estado": r[3], "estado_etiqueta": ETIQUETA_ESTADO.get(r[3], r[3]),
                "prioridad": r[4], "titulo": r[5], "resumen": r[6], "accion_sugerida": r[7],
                "producto_id": r[8], "competidor_id": r[9],
                "franja_dia": r[10], "franja_hora": r[11],
                "socios_objetivo_count": r[12],
                "impacto_mensual_estimado_clp": r[13],
                "base_calculo": r[14],
                "requiere_datos_pos": r[14] == "estimado_sin_pos",
                "evidencia": r[15] or {},
                "baseline": r[16] or {},
                "resultado_real": r[17],
                "dedup_clave": r[18],
                "creada_en": _iso(r[19]), "actualizada_en": _iso(r[20]),
                "aprobada_en": _iso(r[21]), "iniciada_en": _iso(r[22]), "medida_en": _iso(r[23]),
                "descartada_motivo": r[24],
                "modifica_precios": False,
            })
        impacto = self.c.execute(
            "SELECT COALESCE(SUM(impacto_mensual_estimado_clp), 0) FROM mi_decisiones_comerciales "
            "WHERE empresa_id = %s AND estado IN ('propuesta', 'aprobada', 'en_ejecucion') "
            "AND base_calculo = 'pos_real' AND impacto_mensual_estimado_clp IS NOT NULL "
            + ("AND (sucursal_id IS NULL OR sucursal_id = %s)" if sucursal_id else ""),
            (empresa_id, sucursal_id) if sucursal_id else (empresa_id,),
        ).fetchone()[0]
        salon = self._revpash_horas_valle(empresa_id, sucursal_id) if sucursal_id else {
            "revpash_horas_valle_clp": None, "franjas_valle": [], "con_datos_salon": False,
        }
        club = self._socios_recuperables(empresa_id, sucursal_id)
        cobertura = self._cobertura_panel(empresa_id)
        return {
            "decisiones": decisiones,
            "kpis": {
                "impacto_estimado_mensual_clp": int(impacto or 0),
                "revpash_horas_valle_clp": salon.get("revpash_horas_valle_clp"),
                "socios_recuperables_count": club["count"],
                "cobertura_panel_chillan": cobertura,
            },
            "panel_sembrado": cobertura.get("origen") == "panel_chillan" and cobertura["total_competidores_activos"] > 0,
            "sin_precios_competidores": cobertura["competidores_con_precios_vigentes"] == 0,
            "modifica_precios": False,
            "nota": "Las decisiones no cambian precios ni la carta solas: hay que aprobarlas y ejecutarlas.",
        }

    # ------------------------------------------------------------------ Generación
    def generar_decisiones(self, actor: Actor, empresa_id: str, sucursal_id: str) -> dict:
        actor.exigir("gestionar_fuentes_mercado", empresa_id, sucursal_id)
        if self.c.execute(
            "SELECT 1 FROM sucursales WHERE empresa_id = %s AND id = %s", (empresa_id, sucursal_id)
        ).fetchone() is None:
            raise NoEncontrado("sucursal no encontrada")
        creadas = actualizadas = 0
        tipos = []
        with self.c.transaction():
            for fn, tipo in (
                (self._gen_ajuste_precio, "ajuste_precio"),
                (self._gen_combo_hora_valle, "combo_hora_valle"),
                (self._gen_reactivacion_club, "reactivacion_club"),
                (self._gen_contraoferta_promo, "contraoferta_promo"),
                (self._gen_ingenieria_menu, "ingenieria_menu"),
            ):
                n_c, n_a = fn(actor, empresa_id, sucursal_id)
                creadas += n_c
                actualizadas += n_a
                if n_c or n_a:
                    tipos.append(tipo)
        listado = self.listar_decisiones(actor, empresa_id, sucursal_id=sucursal_id)
        return {
            "creadas": creadas,
            "actualizadas": actualizadas,
            "tipos_con_cambio": tipos,
            "decisiones": listado["decisiones"],
            "kpis": listado["kpis"],
            "modifica_precios": False,
        }

    def _upsert_decision(
        self, empresa_id: str, *, sucursal_id: str, tipo: str, dedup_clave: str,
        titulo: str, resumen: str, accion: str, prioridad: int = 2,
        producto_id: str | None = None, competidor_id: str | None = None,
        franja_dia: int | None = None, franja_hora: int | None = None,
        socios_objetivo_count: int = 0,
        impacto: int | None = None, base_calculo: str = "estimado_sin_pos",
        evidencia: dict | None = None,
    ) -> tuple[str, bool]:
        """Inserta o refresca una propuesta abierta. Devuelve (id, creada)."""
        abierta = self.c.execute(
            "SELECT id FROM mi_decisiones_comerciales "
            "WHERE empresa_id = %s AND dedup_clave = %s "
            "AND estado IN ('propuesta', 'aprobada', 'en_ejecucion')",
            (empresa_id, dedup_clave),
        ).fetchone()
        if abierta:
            # No pisar decisiones ya aprobadas/en ejecución: solo refrescar propuestas.
            self.c.execute(
                "UPDATE mi_decisiones_comerciales SET "
                "titulo = CASE WHEN estado = 'propuesta' THEN %s ELSE titulo END, "
                "resumen = CASE WHEN estado = 'propuesta' THEN %s ELSE resumen END, "
                "accion_sugerida = CASE WHEN estado = 'propuesta' THEN %s ELSE accion_sugerida END, "
                "prioridad = CASE WHEN estado = 'propuesta' THEN %s ELSE prioridad END, "
                "impacto_mensual_estimado_clp = CASE WHEN estado = 'propuesta' THEN %s ELSE impacto_mensual_estimado_clp END, "
                "base_calculo = CASE WHEN estado = 'propuesta' THEN %s ELSE base_calculo END, "
                "evidencia = CASE WHEN estado = 'propuesta' THEN %s ELSE evidencia END, "
                "socios_objetivo_count = CASE WHEN estado = 'propuesta' THEN %s ELSE socios_objetivo_count END, "
                "actualizada_en = clock_timestamp() "
                "WHERE empresa_id = %s AND id = %s",
                (
                    titulo, resumen, accion, prioridad, impacto, base_calculo,
                    Jsonb(evidencia or {}), socios_objetivo_count, empresa_id, abierta[0],
                ),
            )
            return abierta[0], False
        did = _id("DEC")
        self.c.execute(
            "INSERT INTO mi_decisiones_comerciales "
            "(empresa_id, id, sucursal_id, tipo, estado, prioridad, titulo, resumen, accion_sugerida, "
            "producto_id, competidor_id, franja_dia, franja_hora, socios_objetivo_count, "
            "impacto_mensual_estimado_clp, base_calculo, evidencia, dedup_clave) "
            "VALUES (%s,%s,%s,%s,'propuesta',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                empresa_id, did, sucursal_id, tipo, prioridad, titulo, resumen, accion,
                producto_id, competidor_id, franja_dia, franja_hora, socios_objetivo_count,
                impacto, base_calculo, Jsonb(evidencia or {}), dedup_clave,
            ),
        )
        self.c.execute(
            "INSERT INTO mi_decision_eventos "
            "(empresa_id, id, decision_id, estado_anterior, estado_nuevo, actor_id, nota) "
            "VALUES (%s, %s, %s, 'propuesta', 'propuesta', NULL, 'generada por el motor comercial')",
            (empresa_id, _id("DEV"), did),
        )
        return did, True

    def _gen_ajuste_precio(self, actor: Actor, empresa_id: str, sucursal_id: str) -> tuple[int, int]:
        radar = self._radar()
        radar.asegurar_catalogo_base(empresa_id)
        paridad = radar.paridad(actor, empresa_id, sucursal_id)
        carta = {p["producto_id"]: p for p in radar._carta_y_ventas(empresa_id, sucursal_id)}
        creadas = actualizadas = 0
        for f in paridad["filas"]:
            diff = f.get("diferencia_vs_mercado_pct")
            if diff is None or diff > UMBRAL_BAJO_MERCADO_PCT:
                continue  # solo si Fadwa está ≥10 % bajo la mediana
            if not f.get("muestra") or f["muestra"] < 1:
                continue
            propio = carta.get(f["producto_id"])
            if not propio or propio.get("tiene_tamanos"):
                continue   # con tamaños no hay un único precio que comparar ni mover: el precio se decide por tamaño
            mediana = f["mediana_mercado_clp"]
            precio = f["precio_fadwa_clp"]
            costo = propio.get("costo_receta_clp")
            neto = self._neto()
            sugerido = escalon_precio(int(precio), int(mediana))      # un escalón hacia la mediana, nunca de golpe ni sobre ella
            if sugerido is None:
                continue
            if costo is not None and neto(sugerido) <= costo:         # el piso se compara en neto: el IVA no paga la receta
                continue
            unidades = int(propio.get("unidades_vendidas") or 0)
            escenarios = None
            if unidades > 0 and costo is not None:
                escenarios = escenarios_margen_precio(int(precio), sugerido, int(costo), unidades, neto)
                if escenarios[-0.5] <= 0:
                    continue                                          # ni con una demanda sensible el alza se paga: no se propone
                impacto = escenarios[-1.0]                            # el monto que se guarda es el escenario conservador
                base = "pos_real"
            else:
                impacto = None
                base = "estimado_sin_pos"
            competidor = (f.get("competidores") or [{}])[0].get("competidor_id")
            evidencia = {
                "competencia": {
                    "mediana_mercado_clp": mediana,
                    "muestra": f["muestra"],
                    "diferencia_vs_mercado_pct": diff,
                    "competidores": f.get("competidores") or [],
                },
                "costo_margen": {
                    "precio_actual_clp": precio,
                    "costo_receta_clp": costo,
                    "margen_actual_clp": propio.get("margen_clp"),
                    "margen_actual_pct": propio.get("margen_pct"),
                    "precio_sugerido_clp": sugerido,
                    "paso_pct": round((sugerido - precio) * 100 / precio, 1),
                    "escenarios_margen_neto_mensual_clp": (
                        {str(k): v for k, v in escenarios.items()} if escenarios else None),
                    "supuestos": {"paso_max_pct": PASO_MAX_PRECIO_PCT, "elasticidades": list(ESCENARIOS_ELASTICIDAD),
                                  "impacto_guardado": "escenario conservador (elasticidad -1)"},
                },
                "salon": {},
                "club": {},
                "unidades_30d": unidades,
            }
            titulo = f"Subir {f['producto']} hacia la mediana del mercado"
            resumen = (
                f"Fadwa cobra {precio} CLP y el mercado está en mediana {mediana} CLP "
                f"({diff} %). Se propone un solo escalón: a {sugerido} CLP (+{round((sugerido - precio) * 100 / precio, 1)} %), no de golpe a la mediana. "
                + (
                    f"Margen neto (sin IVA) estimado: entre {escenarios[-1.0]} y {escenarios[0.0]} CLP al mes con {unidades} unidades en 30 días, "
                    f"según cuánto baje la demanda (sin que baje, o bajando 1 % por cada 1 % de alza). Es una estimación, no una predicción."
                    if escenarios is not None else
                    "Aún no hay ventas POS ni costo de receta de este producto para estimar el margen mensual."
                )
            )
            accion = (
                f"Revisar y aprobar subir {f['producto']} de {precio} a {sugerido} CLP "
                f"(con IVA, sin bajar del costo de receta)."
            )
            _, creada = self._upsert_decision(
                empresa_id, sucursal_id=sucursal_id, tipo="ajuste_precio",
                dedup_clave=f"ajuste_precio:{sucursal_id}:{f['producto_id']}",
                titulo=titulo, resumen=resumen, accion=accion,
                prioridad=1 if unidades >= 10 else 2,
                producto_id=f["producto_id"], competidor_id=competidor,
                impacto=impacto, base_calculo=base, evidencia=evidencia,
            )
            if creada:
                creadas += 1
            else:
                actualizadas += 1
        return creadas, actualizadas

    def _gen_combo_hora_valle(self, actor: Actor, empresa_id: str, sucursal_id: str) -> tuple[int, int]:
        salon = self._revpash_horas_valle(empresa_id, sucursal_id)
        valles = salon.get("franjas_valle") or []
        if not valles:
            return 0, 0
        radar = self._radar()
        carta = radar._carta_y_ventas(empresa_id, sucursal_id)
        # Productos con mejor margen real de receta (o carta si no hay costo).
        con_margen = [p for p in carta if p.get("margen_clp") is not None]
        con_margen.sort(key=lambda p: (-(p["margen_clp"] or 0), -(p["unidades_vendidas"] or 0)))
        candidatos = con_margen[:3] or sorted(carta, key=lambda p: -(p["unidades_vendidas"] or 0))[:3]
        if not candidatos:
            return 0, 0
        creadas = actualizadas = 0
        for franja in valles[:2]:
            dia = int(franja["dia"])
            hora = int(franja["hora"])
            venta = int(franja.get("venta_clp") or 0)
            visitas = int(franja.get("visitas") or 0)
            productos = [
                {
                    "producto_id": p["producto_id"], "nombre": p["nombre"],
                    "precio_clp": p["precio_clp"], "margen_clp": p.get("margen_clp"),
                    "costo_receta_clp": p.get("costo_receta_clp"),
                }
                for p in candidatos
            ]
            # Impacto: solo si hay venta POS en la franja o unidades del producto.
            unidades = sum(p.get("unidades_vendidas") or 0 for p in candidatos)
            ratio = ratio_margen(candidatos)
            if venta > 0 and ratio is not None:
                # Margen NETO incremental: venta de la franja sin IVA × uplift supuesto × margen neto de los productos del combo.
                impacto = int(round(self._neto()(venta) * UPLIFT_FRANJA_VALLE_PCT / 100 * ratio))
                base = "pos_real"
            else:
                impacto = None
                base = "estimado_sin_pos"
            nombres = ", ".join(p["nombre"] for p in productos[:2])
            dias = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
            titulo = f"Combo en hora valle ({dias[dia]} {hora:02d}:00)"
            resumen = (
                f"La franja {dias[dia]} {hora:02d}:00 es de las más bajas del salón "
                f"({venta} CLP / {visitas} visitas en 30 días). "
                f"Propuesta: combo con {nombres}."
                + (
                    f" Margen neto incremental estimado: {impacto} CLP/mes (supuesto: +{UPLIFT_FRANJA_VALLE_PCT} % de venta en la franja, "
                    f"al margen neto de esos productos)."
                    if impacto is not None else
                    " Sin ventas POS en la franja o sin costo de receta para estimar el margen."
                )
            )
            accion = (
                f"Armar un combo con {nombres} para {dias[dia]} {hora:02d}:00–{hora:02d}:59, "
                "sin vender bajo el costo de receta."
            )
            evidencia = {
                "competencia": {},
                "costo_margen": {"productos": productos},
                "salon": {
                    "franja_dia": dia, "franja_hora": hora, "venta_clp": venta,
                    "visitas": visitas, "revpash_horas_valle_clp": salon.get("revpash_horas_valle_clp"),
                    "supuestos": {"uplift_franja_pct": UPLIFT_FRANJA_VALLE_PCT, "margen_neto_ratio": round(ratio, 3) if ratio is not None else None},
                },
                "club": {},
            }
            _, creada = self._upsert_decision(
                empresa_id, sucursal_id=sucursal_id, tipo="combo_hora_valle",
                dedup_clave=f"combo_hora_valle:{sucursal_id}:{dia}:{hora}",
                titulo=titulo, resumen=resumen, accion=accion, prioridad=2,
                producto_id=productos[0]["producto_id"], franja_dia=dia, franja_hora=hora,
                impacto=impacto, base_calculo=base, evidencia=evidencia,
            )
            if creada:
                creadas += 1
            else:
                actualizadas += 1
        return creadas, actualizadas

    def _gen_reactivacion_club(self, actor: Actor, empresa_id: str, sucursal_id: str) -> tuple[int, int]:
        club = self._socios_recuperables(empresa_id, sucursal_id)
        if club["count"] == 0:
            return 0, 0
        # Producto/franja más frecuente del segmento (privacidad: agregados, no PII extra).
        socio_ids = [s["socio_id"] for s in club["socios"]]
        top_prod = self.c.execute(
            "SELECT l.producto_id, p.nombre, count(*) AS n "
            "FROM lineas_cuenta l "
            "JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
            "JOIN productos_venta p ON p.empresa_id = l.empresa_id AND p.id = l.producto_id "
            "WHERE l.empresa_id = %s AND cu.sucursal_id = %s AND cu.estado = 'liquidada' "
            "AND cu.socio_fidelizacion_id = ANY(%s) "
            "AND COALESCE(l.titular_id, 'fadwa') NOT IN (SELECT t.id FROM titulares_venta t WHERE t.empresa_id = l.empresa_id AND t.tipo = 'tercero') "
            "GROUP BY l.producto_id, p.nombre ORDER BY n DESC LIMIT 3",
            (empresa_id, sucursal_id, socio_ids),
        ).fetchall()
        productos = [{"producto_id": r[0], "nombre": r[1], "visitas_segmento": int(r[2])} for r in top_prod]
        # Impacto: ticket medio × socios (solo si hay ventas POS del segmento).
        ticket = self.c.execute(
            "SELECT COALESCE(AVG(total_clp), 0) FROM cuentas "
            "WHERE empresa_id = %s AND sucursal_id = %s AND estado = 'liquidada' "
            "AND socio_fidelizacion_id = ANY(%s)",
            (empresa_id, sucursal_id, socio_ids),
        ).fetchone()[0]
        ratio_club = ratio_margen(self._radar()._carta_y_ventas(empresa_id, sucursal_id))
        if ticket and club["count"] and ratio_club is not None:
            # Margen NETO: ticket sin IVA × socios × retorno supuesto × margen neto de la carta (el ticket con IVA no es ganancia).
            impacto = int(round(self._neto()(int(round(float(ticket)))) * club["count"] * RETORNO_SOCIOS_CLUB_PCT / 100 * ratio_club))
            base = "pos_real"
        else:
            impacto = None
            base = "estimado_sin_pos"
        sugerido = productos[0]["nombre"] if productos else "su pedido habitual"
        titulo = f"Reactivar {club['count']} socios del Club Fadwa"
        resumen = (
            f"{club['count']} socios con historial (≥2 visitas) llevan entre 14 y 45 días sin venir "
            f"y no pidieron excluirse de campañas. "
            + (
                f"Margen neto estimado si vuelve el {RETORNO_SOCIOS_CLUB_PCT} %: {impacto} CLP/mes."
                if impacto is not None else
                "Sin ticket POS del segmento o sin costos de receta para estimar el margen."
            )
        )
        accion = (
            f"Enviar activación con invitación a {sugerido} y puntos vigentes; "
            "exportar la lista de socios elegibles."
        )
        evidencia = {
            "competencia": {},
            "costo_margen": {"productos_frecuentes": productos},
            "salon": {},
            "club": {
                "socios_objetivo_count": club["count"],
                "rango_dias_sin_visita": {"desde": 14, "hasta": 45},
                "opt_out_respetado": True,
                "supuestos": {"retorno_socios_pct": RETORNO_SOCIOS_CLUB_PCT, "margen_neto_ratio": round(ratio_club, 3) if ratio_club is not None else None},
            },
        }
        _, creada = self._upsert_decision(
            empresa_id, sucursal_id=sucursal_id, tipo="reactivacion_club",
            dedup_clave=f"reactivacion_club:{sucursal_id}",
            titulo=titulo, resumen=resumen, accion=accion, prioridad=1,
            producto_id=productos[0]["producto_id"] if productos else None,
            socios_objetivo_count=club["count"],
            impacto=impacto, base_calculo=base, evidencia=evidencia,
        )
        return (1, 0) if creada else (0, 1)

    def _gen_contraoferta_promo(self, actor: Actor, empresa_id: str, sucursal_id: str) -> tuple[int, int]:
        radar = self._radar()
        promos = radar.promociones(actor, empresa_id, dias=DIAS_PROMO)
        carta = {p["producto_id"]: p for p in radar._carta_y_ventas(empresa_id, sucursal_id)}
        emp = radar._emparejamientos_confirmados(empresa_id)
        salon = self._revpash_horas_valle(empresa_id, sucursal_id)
        valle = (salon.get("franjas_valle") or [None])[0]
        creadas = actualizadas = 0
        vistos: set[str] = set()
        for f in promos.get("promociones") or []:
            nombre = f.get("producto") or f.get("producto_nombre") or ""
            clave_nom = _plano(nombre)
            if not clave_nom or clave_nom in vistos:
                continue
            # Buscar equivalente en Fadwa por emparejamiento o nombre.
            propio = None
            for p in carta.values():
                if _plano(p["nombre"]) == clave_nom:
                    propio = p
                    break
            if propio is None:
                for cid, meta in emp.items():
                    cat = self.c.execute(
                        "SELECT nombre FROM mi_catalogo_canonico WHERE empresa_id = %s AND id = %s",
                        (empresa_id, cid),
                    ).fetchone()
                    if cat and _plano(cat[0]) == clave_nom:
                        propio = carta.get(meta["producto_id"])
                        break
            if not propio or propio.get("tiene_tamanos"):
                continue
            costo = propio.get("costo_receta_clp")
            precio_promo = f.get("precio_clp")
            if precio_promo is None:
                continue
            neto = self._neto()
            tasa_iva = iva.tasa(self.c)
            # Nunca proponer vender bajo costo: el piso se compara en NETO (el precio incluye IVA y la receta se paga con el neto).
            if costo is not None and neto(precio_promo) <= costo:
                precio_respuesta = iva.precio_desde_neto(int(costo + max(100, int(costo * 0.15))), tasa_iva)
                nota_piso = "La promo rival está bajo nuestro costo: respondemos sobre el piso de costo."
            else:
                precio_respuesta = max(
                    int(precio_promo),
                    iva.precio_desde_neto(int(costo) + 1, tasa_iva) if costo is not None else int(precio_promo),
                )
                nota_piso = "Respuesta alineada a la promo rival sin bajar del costo."
            vistos.add(clave_nom)
            unidades = int(propio.get("unidades_vendidas") or 0)
            # Margen neto unitario de la respuesta. El monto que importa NO es todo el margen del producto (eso ya se gana hoy) sino
            # cuánto se cede por defender la venta y cuántas ventas hay que proteger para que se pague.
            margen_respuesta = (neto(precio_respuesta) - costo) if costo is not None else None
            sacrificio = equilibrio = None
            impacto = None  # el efecto neto depende de cuántas ventas quitaría la promo rival: no se inventa
            if unidades > 0 and margen_respuesta is not None:
                base = "pos_real"
                cedido_unidad = max(0, neto(propio["precio_clp"]) - neto(precio_respuesta))
                sacrificio = int(cedido_unidad * unidades)
                equilibrio = unidades_de_equilibrio(sacrificio, margen_respuesta)
                if sacrificio > 0 and equilibrio is not None:
                    nota_impacto = (
                        f" Responder cede {sacrificio} CLP/mes de margen neto ({cedido_unidad} CLP por unidad × {unidades} uds); "
                        f"se paga si la promo rival te quitaría más de {equilibrio} ventas al mes."
                    )
                else:
                    nota_impacto = " Con ese precio no se cede margen: el costo es solo el de comunicar la oferta."
            else:
                base = "estimado_sin_pos"
                nota_impacto = " Sin ventas POS o sin costo de receta para estimar cuánto margen se cede."
            franja_txt = ""
            franja_dia = franja_hora = None
            if valle and salon.get("con_datos_salon"):
                dias = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
                franja_dia, franja_hora = valle["dia"], valle["hora"]
                franja_txt = f" Ideal en hora valle ({dias[franja_dia]} {franja_hora:02d}:00)."
            titulo = f"Responder a promoción de {f.get('competidor') or 'competidor'}: {nombre}"
            resumen = (
                f"{f.get('competidor') or 'Un competidor'} publicó {nombre} a {precio_promo} CLP "
                f"({f.get('tipo_precio')}). Nuestro costo de receta es "
                f"{costo if costo is not None else 'desconocido'}. {nota_piso}{franja_txt}"
                + nota_impacto
            )
            accion = (
                f"Lanzar contraoferta de {propio['nombre']} a {precio_respuesta} CLP "
                f"(piso de costo respetado){franja_txt}"
            )
            evidencia = {
                "competencia": {
                    "competidor_id": f.get("competidor_id"),
                    "competidor": f.get("competidor"),
                    "producto": nombre,
                    "precio_promo_clp": precio_promo,
                    "tipo_precio": f.get("tipo_precio"),
                    "observado_en": f.get("observado_en"),
                },
                "costo_margen": {
                    "producto_id": propio["producto_id"],
                    "precio_actual_clp": propio["precio_clp"],
                    "costo_receta_clp": costo,
                    "precio_respuesta_clp": precio_respuesta,
                    "margen_respuesta_clp": margen_respuesta,
                    "margen_cedido_mensual_clp": sacrificio,
                    "ventas_a_proteger_al_mes": equilibrio,
                },
                "salon": {"franja_dia": franja_dia, "franja_hora": franja_hora} if franja_dia is not None else {},
                "club": {},
            }
            _, creada = self._upsert_decision(
                empresa_id, sucursal_id=sucursal_id, tipo="contraoferta_promo",
                dedup_clave=f"contraoferta_promo:{sucursal_id}:{propio['producto_id']}:{f.get('competidor_id') or 'x'}",
                titulo=titulo, resumen=resumen, accion=accion, prioridad=2,
                producto_id=propio["producto_id"], competidor_id=f.get("competidor_id"),
                franja_dia=franja_dia, franja_hora=franja_hora,
                impacto=impacto, base_calculo=base, evidencia=evidencia,
            )
            if creada:
                creadas += 1
            else:
                actualizadas += 1
            if creadas + actualizadas >= 5:
                break
        return creadas, actualizadas

    def _gen_ingenieria_menu(self, actor: Actor, empresa_id: str, sucursal_id: str) -> tuple[int, int]:
        """Qué empujar, qué subir y qué revisar en la carta, solo con costo de receta y ventas propias. Sin datos suficientes no propone nada."""
        carta = self._radar()._carta_y_ventas(empresa_id, sucursal_id)
        menu = clasificar_menu(carta)
        if not menu:
            return 0, 0
        neto = self._neto()
        prom = menu["margen_promedio_clp"]
        con_ajuste_activo = {
            r[0] for r in self.c.execute(
                "SELECT producto_id FROM mi_decisiones_comerciales WHERE empresa_id = %s AND sucursal_id = %s AND tipo = 'ajuste_precio' "
                "AND estado IN ('propuesta', 'aprobada', 'en_ejecucion') AND producto_id IS NOT NULL", (empresa_id, sucursal_id)).fetchall()
        }
        por_clase: dict[str, list[dict]] = {"caballo": [], "puzzle": [], "perro": []}
        for p in menu["productos"]:
            if p["clase"] in por_clase:
                por_clase[p["clase"]].append(p)
        creadas = actualizadas = 0

        def guardar(p: dict, **campos) -> None:
            nonlocal creadas, actualizadas
            _, creada = self._upsert_decision(
                empresa_id, sucursal_id=sucursal_id, tipo="ingenieria_menu", producto_id=p["producto_id"],
                dedup_clave=f"ingenieria_menu:{sucursal_id}:{p['producto_id']}:{p['clase']}", **campos)
            creadas, actualizadas = (creadas + 1, actualizadas) if creada else (creadas, actualizadas + 1)

        def base_evidencia(p: dict, **extra) -> dict:
            return {"competencia": {}, "salon": {}, "club": {}, "costo_margen": {
                "producto_id": p["producto_id"], "precio_actual_clp": p["precio_clp"], "precio_neto_clp": p["precio_neto_clp"],
                "costo_receta_clp": p["costo_receta_clp"], "margen_actual_clp": p["margen_clp"], "margen_actual_pct": p["margen_pct"],
                "clase_menu": p["clase"], "participacion_ventas_pct": p["participacion_ventas_pct"],
                "participacion_margen_pct": p["participacion_margen_pct"], "margen_vs_promedio_pct": p["margen_vs_promedio_pct"],
                "margen_promedio_carta_clp": prom, "unidades_30d": int(p["unidades_vendidas"]), **extra}}

        # Caballos de batalla: se venden mucho y dejan poco → un escalón de precio, con sensibilidad de la demanda.
        propuestas = []
        for p in sorted(por_clase["caballo"], key=lambda x: -(prom - x["margen_clp"]) * int(x["unidades_vendidas"])):
            if p["producto_id"] in con_ajuste_activo or p.get("tiene_tamanos"):
                continue                                     # ya hay una propuesta de precio basada en el mercado: no se duplica
            nuevo = escalon_menu(int(p["precio_clp"]))
            if nuevo is None:
                continue
            esc = escenarios_margen_precio(int(p["precio_clp"]), nuevo, int(p["costo_receta_clp"]), int(p["unidades_vendidas"]), neto)
            if esc[-0.5] <= 0:
                continue
            propuestas.append((p, nuevo, esc))
        for p, nuevo, esc in propuestas[:MENU_MAX_POR_CLASE]:
            u = int(p["unidades_vendidas"])
            guardar(
                p, titulo=f"Subir {p['nombre']}: se vende mucho y deja poco",
                resumen=(f"{p['nombre']} es el {p['participacion_ventas_pct']} % de las unidades vendidas en 30 días, pero deja {p['margen_clp']} CLP netos por unidad "
                         f"({abs(p['margen_vs_promedio_pct'])} % bajo el promedio de la carta, {prom} CLP). Un solo escalón, de {p['precio_clp']} a {nuevo} CLP, "
                         f"deja entre {esc[-1.0]} y {esc[0.0]} CLP netos más al mes según cuánto baje la demanda. Es una estimación, no una predicción."),
                accion=f"Revisar y aprobar subir {p['nombre']} de {p['precio_clp']} a {nuevo} CLP (con IVA) y medir las unidades en 30 días.",
                prioridad=1, impacto=esc[-1.0], base_calculo="pos_real",
                evidencia=base_evidencia(p, precio_sugerido_clp=nuevo, escenarios_margen_neto_mensual_clp={str(k): v for k, v in esc.items()},
                                         supuestos={"alza_max_pct": MENU_ALZA_MAX_PCT, "elasticidades": list(ESCENARIOS_ELASTICIDAD)}))

        # Puzzles: dejan mucho y se venden poco → empujarlos junto a lo popular. El alza de ventas es un supuesto, y se dice.
        for p in sorted(por_clase["puzzle"], key=lambda x: -x["margen_clp"])[:MENU_MAX_POR_CLASE]:
            u = int(p["unidades_vendidas"])
            impacto = int(round(u * UPLIFT_PUZZLE_PCT / 100 * p["margen_clp"]))
            guardar(
                p, titulo=f"Empujar {p['nombre']}: deja mucho y se vende poco",
                resumen=(f"{p['nombre']} deja {p['margen_clp']} CLP netos por unidad ({p['margen_vs_promedio_pct']} % sobre el promedio de la carta, {prom} CLP) "
                         f"pero es solo el {p['participacion_ventas_pct']} % de las unidades. Si se ofrece junto a un producto popular y sus ventas suben {UPLIFT_PUZZLE_PCT} %, "
                         f"el margen neto sube cerca de {impacto} CLP al mes. Es un supuesto: la medición real dirá cuánto sube."),
                accion=f"Ofrecer {p['nombre']} en el combo, en la sugerencia de caja o en la barra, y medir las unidades en 30 días.",
                prioridad=2, impacto=impacto, base_calculo="pos_real",
                evidencia=base_evidencia(p, supuestos={"uplift_ventas_pct": UPLIFT_PUZZLE_PCT}))

        # Perros: venden poco y dejan poco → revisar. No se inventa un monto: depende de merma y complejidad, que aún no se miden.
        for p in sorted(por_clase["perro"], key=lambda x: (x["participacion_margen_pct"] or 0))[:MENU_MAX_POR_CLASE]:
            guardar(
                p, titulo=f"Revisar {p['nombre']}: se vende poco y deja poco",
                resumen=(f"{p['nombre']} es el {p['participacion_ventas_pct']} % de las unidades y aporta el {p['participacion_margen_pct']} % del margen neto, "
                         f"con {p['margen_clp']} CLP por unidad (promedio {prom}). Opciones: rehacer la receta, subir el precio o retirarlo de la carta. "
                         f"No se estima un monto: depende de la merma y de la complejidad que ahorraría, que todavía no se miden."),
                accion=f"Decidir con cocina si se rehace la receta, se sube el precio o se retira {p['nombre']}.",
                prioridad=3, impacto=None, base_calculo="pos_real", evidencia=base_evidencia(p))
        return creadas, actualizadas

    # ------------------------------------------------------------------ Transiciones y medición
    def _fila_decision(self, empresa_id: str, decision_id: str, *, bloquear: bool = False):
        sql = (
            "SELECT id, sucursal_id, tipo, estado, prioridad, titulo, resumen, accion_sugerida, "
            "producto_id, competidor_id, franja_dia, franja_hora, socios_objetivo_count, "
            "impacto_mensual_estimado_clp, base_calculo, evidencia, baseline, resultado_real, "
            "dedup_clave, iniciada_en, aprobada_en "
            "FROM mi_decisiones_comerciales WHERE empresa_id = %s AND id = %s"
        )
        if bloquear:
            sql += " FOR UPDATE"
        fila = self.c.execute(sql, (empresa_id, decision_id)).fetchone()
        if fila is None:
            raise NoEncontrado("decisión no encontrada")
        return fila

    def _congelar_baseline(self, empresa_id: str, fila) -> dict:
        sucursal_id, tipo = fila[1], fila[2]
        producto_id, franja_dia, franja_hora = fila[8], fila[10], fila[11]
        baseline: dict[str, Any] = {"congelado_en": _iso(_ahora()), "tipo": tipo}
        if producto_id:
            radar = self._radar()
            carta = {p["producto_id"]: p for p in radar._carta_y_ventas(empresa_id, sucursal_id or "")}
            p = carta.get(producto_id)
            if p:
                baseline["precio_clp"] = p["precio_clp"]
                baseline["margen_clp"] = p.get("margen_clp")
                baseline["costo_receta_clp"] = p.get("costo_receta_clp")
                baseline["unidades_30d"] = p.get("unidades_vendidas")
        if sucursal_id and franja_dia is not None and franja_hora is not None:
            desde = _ahora() - timedelta(days=DIAS_VENTAS)
            venta = self.c.execute(
                "SELECT COALESCE(SUM(total_clp), 0), count(*) FROM v_ds_visita_salon "
                "WHERE empresa_id = %s AND sucursal_id = %s AND estado = 'liquidada' "
                "AND EXTRACT(DOW FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int = %s "
                "AND EXTRACT(HOUR FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int = %s "
                "AND COALESCE(liquidada_en, abierta_en) >= %s",
                (empresa_id, sucursal_id, (franja_dia + 1) % 7, franja_hora, desde),
            ).fetchone()
            baseline["venta_franja_clp"] = int(venta[0] or 0)
            baseline["visitas_franja"] = int(venta[1] or 0)
        if tipo == "reactivacion_club" and sucursal_id:
            club = self._socios_recuperables(empresa_id, sucursal_id)
            baseline["socios_contactables"] = club["count"]
            baseline["socio_ids"] = [s["socio_id"] for s in club["socios"]]
        return baseline

    def cambiar_estado(
        self, actor: Actor, empresa_id: str, decision_id: str, *,
        nuevo_estado: str, motivo: str = "",
    ) -> dict:
        actor.exigir("gestionar_fuentes_mercado", empresa_id, None)
        if nuevo_estado not in ETIQUETA_ESTADO:
            raise TransicionInvalida("estado destino no reconocido")
        with self.c.transaction():
            fila = self._fila_decision(empresa_id, decision_id, bloquear=True)
            actual = fila[3]
            permitidos = TRANSICIONES.get(actual, ())
            if nuevo_estado not in permitidos:
                raise TransicionInvalida(
                    f"no se puede pasar de «{ETIQUETA_ESTADO.get(actual, actual)}» "
                    f"a «{ETIQUETA_ESTADO.get(nuevo_estado, nuevo_estado)}»"
                )
            sets = ["estado = %s", "actualizada_en = clock_timestamp()"]
            params: list[Any] = [nuevo_estado]
            baseline = fila[16] or {}
            if nuevo_estado == "aprobada":
                baseline = self._congelar_baseline(empresa_id, fila)
                sets += ["aprobada_en = clock_timestamp()", "aprobada_por = %s", "baseline = %s"]
                params += [actor.usuario_id, Jsonb(baseline)]
            elif nuevo_estado == "en_ejecucion":
                if not baseline:
                    baseline = self._congelar_baseline(empresa_id, fila)
                sets += ["iniciada_en = clock_timestamp()", "baseline = %s"]
                params.append(Jsonb(baseline))
            elif nuevo_estado == "descartada":
                if not (motivo or "").strip():
                    raise TransicionInvalida("indica un motivo para descartar la decisión")
                sets.append("descartada_motivo = %s")
                params.append(motivo.strip()[:300])
            elif nuevo_estado == "medida":
                raise TransicionInvalida("usa la acción «Medir resultado» para cerrar la medición")
            params += [empresa_id, decision_id]
            self.c.execute(
                f"UPDATE mi_decisiones_comerciales SET {', '.join(sets)} "
                "WHERE empresa_id = %s AND id = %s",
                params,
            )
            self.c.execute(
                "INSERT INTO mi_decision_eventos "
                "(empresa_id, id, decision_id, estado_anterior, estado_nuevo, actor_id, nota) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (empresa_id, _id("DEV"), decision_id, actual, nuevo_estado, actor.usuario_id, (motivo or "")[:300] or None),
            )
        return {
            "decision_id": decision_id,
            "estado_anterior": actual,
            "estado": nuevo_estado,
            "estado_etiqueta": ETIQUETA_ESTADO[nuevo_estado],
            "baseline": baseline if nuevo_estado in ("aprobada", "en_ejecucion") else None,
            "modifica_precios": False,
        }

    def medir(self, actor: Actor, empresa_id: str, decision_id: str) -> dict:
        actor.exigir("gestionar_fuentes_mercado", empresa_id, None)
        with self.c.transaction():
            fila = self._fila_decision(empresa_id, decision_id, bloquear=True)
            if fila[3] != "en_ejecucion":
                raise TransicionInvalida(
                    f"solo se puede medir una decisión en ejecución "
                    f"(ahora está «{ETIQUETA_ESTADO.get(fila[3], fila[3])}»)"
                )
            iniciada = fila[19]
            if iniciada is None:
                raise TransicionInvalida("la decisión no tiene fecha de inicio de ejecución")
            baseline = fila[16] or {}
            sucursal_id, tipo = fila[1], fila[2]
            producto_id = fila[8]
            franja_dia, franja_hora = fila[10], fila[11]
            resultado: dict[str, Any] = {"medido_en": _iso(_ahora()), "desde": _iso(iniciada)}
            if producto_id and sucursal_id:
                radar = self._radar()
                # Ventas del producto desde iniciada_en.
                venta = self.c.execute(
                    "SELECT COALESCE(SUM(l.cantidad), 0), COALESCE(SUM(l.cantidad * l.precio_unitario_clp), 0) "
                    "FROM lineas_cuenta l "
                    "JOIN cuentas cu ON cu.empresa_id = l.empresa_id AND cu.id = l.cuenta_id "
                    "WHERE l.empresa_id = %s AND l.producto_id = %s AND cu.sucursal_id = %s "
                    "AND cu.estado = 'liquidada' AND COALESCE(cu.liquidada_en, l.creado_en) >= %s",
                    (empresa_id, producto_id, sucursal_id, iniciada),
                ).fetchone()
                unidades = int(venta[0] or 0)
                venta_clp = int(venta[1] or 0)
                carta = {p["producto_id"]: p for p in radar._carta_y_ventas(empresa_id, sucursal_id)}
                actual = carta.get(producto_id) or {}
                margen_unit = actual.get("margen_clp")
                resultado["unidades_post"] = unidades
                resultado["venta_post_clp"] = venta_clp
                resultado["unidades_baseline_30d"] = baseline.get("unidades_30d")
                resultado["margen_unitario_actual_clp"] = margen_unit
                if margen_unit is not None and baseline.get("margen_clp") is not None:
                    resultado["delta_margen_unitario_clp"] = int(margen_unit) - int(baseline["margen_clp"])
                if baseline.get("unidades_30d") is not None:
                    # Proyectar baseline al período post (días desde inicio).
                    dias = max(1, (_ahora() - iniciada).days)
                    esperadas = int(baseline["unidades_30d"]) * dias / DIAS_VENTAS
                    resultado["delta_unidades_vs_baseline"] = round(unidades - esperadas, 1)
            if sucursal_id and franja_dia is not None and franja_hora is not None:
                venta_f = self.c.execute(
                    "SELECT COALESCE(SUM(total_clp), 0), count(*) FROM v_ds_visita_salon "
                    "WHERE empresa_id = %s AND sucursal_id = %s AND estado = 'liquidada' "
                    "AND EXTRACT(DOW FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int = %s "
                    "AND EXTRACT(HOUR FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int = %s "
                    "AND COALESCE(liquidada_en, abierta_en) >= %s",
                    (empresa_id, sucursal_id, (franja_dia + 1) % 7, franja_hora, iniciada),
                ).fetchone()
                resultado["venta_franja_post_clp"] = int(venta_f[0] or 0)
                resultado["visitas_franja_post"] = int(venta_f[1] or 0)
                if baseline.get("venta_franja_clp") is not None:
                    dias = max(1, (_ahora() - iniciada).days)
                    esperada = int(baseline["venta_franja_clp"]) * dias / DIAS_VENTAS
                    resultado["delta_venta_franja_clp"] = int(round(int(venta_f[0] or 0) - esperada))
            if tipo == "reactivacion_club":
                ids = baseline.get("socio_ids") or []
                if ids:
                    volvieron = self.c.execute(
                        "SELECT count(DISTINCT socio_fidelizacion_id) FROM cuentas "
                        "WHERE empresa_id = %s AND estado = 'liquidada' "
                        "AND socio_fidelizacion_id = ANY(%s) "
                        "AND liquidada_en >= %s AND liquidada_en < %s",
                        (empresa_id, ids, iniciada, iniciada + timedelta(days=30)),
                    ).fetchone()[0]
                    resultado["socios_que_volvieron_30d"] = int(volvieron or 0)
                    resultado["socios_contactables_baseline"] = baseline.get("socios_contactables")
            self.c.execute(
                "UPDATE mi_decisiones_comerciales SET estado = 'medida', resultado_real = %s, "
                "medida_en = clock_timestamp(), actualizada_en = clock_timestamp() "
                "WHERE empresa_id = %s AND id = %s",
                (Jsonb(resultado), empresa_id, decision_id),
            )
            self.c.execute(
                "INSERT INTO mi_decision_eventos "
                "(empresa_id, id, decision_id, estado_anterior, estado_nuevo, actor_id, nota) "
                "VALUES (%s, %s, %s, 'en_ejecucion', 'medida', %s, 'medición de resultado real')",
                (empresa_id, _id("DEV"), decision_id, actor.usuario_id),
            )
        return {
            "decision_id": decision_id,
            "estado": "medida",
            "estado_etiqueta": ETIQUETA_ESTADO["medida"],
            "resultado_real": resultado,
            "modifica_precios": False,
        }

    def audiencia(self, actor: Actor, empresa_id: str, decision_id: str) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        fila = self._fila_decision(empresa_id, decision_id)
        if fila[2] != "reactivacion_club":
            raise TransicionInvalida("solo las decisiones de reactivación del Club tienen audiencia exportable")
        sucursal_id = fila[1]
        baseline = fila[16] or {}
        ids = list(baseline.get("socio_ids") or [])
        if ids:
            # Baseline congelado: consultar IDs directos y respetar opt-out actual.
            filas = self.c.execute(
                f"SELECT s.id, s.nombre, s.nivel, {saldo_vigente_sql('s')}, s.consentimiento_whatsapp, "
                f"(SELECT MAX(cu.liquidada_en) FROM cuentas cu "
                f" WHERE cu.empresa_id = s.empresa_id AND cu.socio_fidelizacion_id = s.id "
                f" AND cu.estado = 'liquidada'"
                f"{' AND cu.sucursal_id = %s' if sucursal_id else ''}) AS ultima "
                f"FROM fidelizacion_socios s "
                f"WHERE s.empresa_id = %s AND s.id = ANY(%s) AND NOT s.opt_out_campanas "
                f"ORDER BY s.nombre",
                ((sucursal_id, empresa_id, ids) if sucursal_id else (empresa_id, ids)),
            ).fetchall()
            socios = [
                {
                    "socio_id": r[0], "nombre": r[1], "nivel": r[2],
                    "saldo_puntos": int(r[3] or 0), "canal_whatsapp": bool(r[4]),
                    "dias_sin_visita": (_ahora() - r[5]).days if r[5] else None,
                }
                for r in filas
            ]
        else:
            club = self._socios_recuperables(empresa_id, sucursal_id)
            socios = [
                {
                    "socio_id": s["socio_id"], "nombre": s["nombre"], "nivel": s["nivel"],
                    "dias_sin_visita": s["dias_sin_visita"], "saldo_puntos": s["saldo_puntos"],
                    "canal_whatsapp": s["canal_whatsapp"],
                }
                for s in club["socios"]
            ]
        return {
            "decision_id": decision_id,
            "total": len(socios),
            "socios": [
                {
                    **s,
                    "canal_habilitado": "whatsapp" if s.get("canal_whatsapp") else "otro",
                }
                for s in socios
            ],
            "opt_out_respetado": True,
            "modifica_precios": False,
        }

    def audiencia_csv(self, actor: Actor, empresa_id: str, decision_id: str) -> str:
        datos = self.audiencia(actor, empresa_id, decision_id)
        buf = io.StringIO()
        w = escritor_csv(buf, "\r\n")
        w.writerow(["Nombre", "Nivel", "Días sin visita", "Saldo puntos", "Canal habilitado"])
        for s in datos["socios"]:
            w.writerow([s["nombre"], s["nivel"], s["dias_sin_visita"], s["saldo_puntos"], s["canal_habilitado"]])
        return "\ufeff" + buf.getvalue()
