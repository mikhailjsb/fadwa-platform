"""Actividad de un competidor y Centro de Alertas OSINT.

Análisis de frecuencia/hashtags/interacción sobre fuentes con fecha de publicación real,
más captura y clasificación de señales OSINT (posts, comentarios, reseñas, promos, precios).
Una recomendación no cambia precios ni carta. Textos de interfaz sin códigos internos.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from ..core.permisos import Actor, NoEncontrado
from .operacion import Nucleo, TransicionInvalida, _id
from .vistas_mercado import _clave

ZONA = ZoneInfo("America/Santiago")
MINIMO_PUBLICACIONES = 20
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
METODOS_CON_FECHA_REAL = ("api_oficial", "osintgram_experimental")
_HASHTAG = re.compile(r"(?<![\w#])#([^\W\d_][\w]{1,59})", re.UNICODE)
_PRECIO = re.compile(
    r"(?:\$\s*|\bCLP\s*)?(\d{1,3}(?:[.\s]\d{3})+|\d{3,6})(?:\s*(?:CLP|pesos))?",
    re.IGNORECASE,
)
_DESCUENTO = re.compile(
    r"\b(2\s*x\s*1|3\s*x\s*2|\d{1,2}\s*%\s*off|\d{1,2}\s*%\s*dto|\d{1,2}\s*%|"
    r"mitad\s+de\s+precio|combo|promoci[oó]n|oferta|happy\s*hour)\b",
    re.IGNORECASE,
)
TIPOS_SENAL = (
    "post", "comentario", "promocion", "cambio_precio",
    "lanzamiento_carta", "horario_evento", "resena",
)
CANALES = (
    "manual", "web_publica", "rss", "instagram", "facebook",
    "google_maps", "archivo", "observacion",
)
SEVERIDADES = ("alta", "seguimiento", "oportunidad")

_NEGATIVO = (
    "malo", "mala", "pésimo", "pesimo", "horrible", "lento", "lenta", "demora",
    "espera", "caro", "cara", "carísimo", "carisimo", "sucio", "fria", "fría",
    "fria", "quemado", "insípido", "insipido", "asco", "nunca más", "nunca mas",
    "decepcion", "decepción", "malo el servicio", "mala atención", "mala atencion",
    "cold", "overpriced", "slow", "worst", "terrible", "disgusting",
)
_POSITIVO = (
    "rico", "rica", "delicioso", "deliciosa", "excelente", "genial", "recomiendo",
    "maravilloso", "maravillosa", "rápido", "rapido", "amable", "calidad", "perfecto",
    "perfecta", "encantó", "encanto", "buenísimo", "buenisimo", "top", "10/10",
    "love", "amazing", "great", "delicious", "perfect",
)


def _plano_texto(tag: str) -> str:
    t = unicodedata.normalize("NFD", tag.casefold())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def hashtags_de(texto: str) -> list[str]:
    """Hashtags únicos del texto, sin distinguir mayúsculas ni tildes."""
    return list(dict.fromkeys(_plano_texto(m) for m in _HASHTAG.findall(texto or "")))


def sentimiento_de(texto: str) -> str:
    """Sentimiento liviano en español chileno / inglés básico sobre reseñas y comentarios."""
    plano = _plano_texto(texto or "")
    if not plano.strip():
        return "neutro"
    neg = sum(1 for w in _NEGATIVO if w in plano)
    pos = sum(1 for w in _POSITIVO if w in plano)
    if neg > pos and neg > 0:
        return "negativo"
    if pos > neg and pos > 0:
        return "positivo"
    return "neutro"


def precios_en(texto: str) -> list[int]:
    hallados: list[int] = []
    for m in _PRECIO.finditer(texto or ""):
        bruto = re.sub(r"[.\s]", "", m.group(1))
        if not bruto.isdigit():
            continue
        n = int(bruto)
        if 500 <= n <= 200_000:
            hallados.append(n)
    return list(dict.fromkeys(hallados))


def descuentos_en(texto: str) -> list[str]:
    return list(dict.fromkeys(m.group(0).strip().lower() for m in _DESCUENTO.finditer(texto or "")))


def clasificar_tipo(texto: str, tipo_sugerido: str | None = None) -> str:
    if tipo_sugerido and tipo_sugerido in TIPOS_SENAL:
        return tipo_sugerido
    plano = _plano_texto(texto or "")
    if descuentos_en(texto) or "promo" in plano or "2x1" in plano.replace(" ", ""):
        return "promocion"
    if "horario" in plano or "abierto" in plano or "cerrado" in plano or "evento" in plano:
        return "horario_evento"
    if "lanzamiento" in plano or "nueva carta" in plano or "nuevo menu" in plano or "nuevo menú" in plano:
        return "lanzamiento_carta"
    if "precio" in plano and precios_en(texto):
        return "cambio_precio"
    if any(w in plano for w in ("reseña", "resena", "review", "estrella", "stars")):
        return "resena"
    if any(w in plano for w in ("comentario", "opinión", "opinion", "dijeron", "cliente")):
        return "comentario"
    return "post"


def severidad_de(
    *, tipo: str, sentimiento: str, precios: list[int], descuentos: list[str],
    productos_clave: list[str],
) -> str:
    """alta = amenaza; seguimiento = ruido normal; oportunidad = queja en competidor / hueco."""
    if sentimiento == "negativo" and tipo in ("comentario", "resena"):
        return "oportunidad"
    if tipo == "promocion" and (descuentos or productos_clave):
        return "alta"
    if tipo == "cambio_precio" and precios:
        return "alta"
    if tipo == "lanzamiento_carta":
        return "alta"
    if sentimiento == "negativo":
        return "oportunidad"
    return "seguimiento"


class ActividadCompetencia(Nucleo):
    def _publicaciones(self, empresa_id: str, competidor_id: str, desde: datetime, hasta: datetime) -> list[tuple]:
        return self.c.execute(
            "SELECT o.id, o.texto_minimo, o.interacciones_proxy, o.fecha_publicacion, o.enlace "
            "FROM mi_observaciones o JOIN mi_fuentes f ON f.empresa_id = o.empresa_id AND f.id = o.fuente_id "
            "WHERE o.empresa_id = %s AND f.competidor_id = %s AND f.estado = 'aprobada' AND f.metodo = ANY(%s) "
            "AND NOT o.purgado_por_revocacion AND NOT o.sospechoso_inyeccion "
            "AND o.fecha_publicacion >= %s AND o.fecha_publicacion < %s ORDER BY o.fecha_publicacion",
            (empresa_id, competidor_id, list(METODOS_CON_FECHA_REAL), desde, hasta),
        ).fetchall()

    def actividad(self, actor: Actor, empresa_id: str, competidor_id: str, *,
                  desde: date | None = None, hasta: date | None = None) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        comp = self.c.execute("SELECT nombre FROM mi_competidores WHERE empresa_id = %s AND id = %s",
                              (empresa_id, competidor_id)).fetchone()
        if comp is None:
            raise NoEncontrado("recurso no encontrado")
        hoy = datetime.now(ZONA).date()
        hasta = hasta or hoy
        desde = desde or hasta - timedelta(days=29)
        if desde > hasta:
            desde, hasta = hasta, desde
        ini = datetime.combine(desde, time.min, tzinfo=ZONA)
        fin = datetime.combine(hasta + timedelta(days=1), time.min, tzinfo=ZONA)
        previo_ini = ini - (fin - ini)
        pubs = self._publicaciones(empresa_id, competidor_id, ini, fin)
        previas = self._publicaciones(empresa_id, competidor_id, previo_ini, ini)

        matriz = [[0] * 24 for _ in range(7)]
        for _, _, _, fecha, _ in pubs:
            local = fecha.astimezone(ZONA)
            matriz[local.weekday()][local.hour] += 1
        total = len(pubs)
        tramos = sorted(((n, d, h) for d, fila in enumerate(matriz) for h, n in enumerate(fila) if n), key=lambda x: (-x[0], x[1], x[2]))
        mejores = [{"dia": DIAS[d], "hora": f"{h:02d}:00", "publicaciones": n, "porcentaje": round(n * 100 / total, 1)}
                   for n, d, h in tramos[:3]]
        frecuencia = {"publicaciones": total, "minimo": MINIMO_PUBLICACIONES, "muestra_insuficiente": total < MINIMO_PUBLICACIONES,
                      "matriz": [{"dia": DIAS[d], "horas": fila} for d, fila in enumerate(matriz)], "mejores_tramos": mejores}

        def contar(filas):
            cuenta, primera, ultima = Counter(), {}, {}
            for _, texto, _, fecha, _ in filas:
                for tag in hashtags_de(texto):
                    cuenta[tag] += 1
                    primera.setdefault(tag, fecha)
                    ultima[tag] = fecha
            return cuenta, primera, ultima

        cuenta, primera, ultima = contar(pubs)
        anterior, _, _ = contar(previas)
        hashtags = []
        for tag, n in sorted(cuenta.items(), key=lambda kv: (-kv[1], kv[0]))[:10]:
            antes = anterior.get(tag, 0)
            hashtags.append({"hashtag": f"#{tag}", "conteo": n, "primera": primera[tag].astimezone(ZONA).date().isoformat(),
                             "ultima": ultima[tag].astimezone(ZONA).date().isoformat(), "periodo_anterior": antes,
                             "variacion_pct": None if antes == 0 else round((n - antes) * 100 / antes, 1)})

        con_dato = [p for p in pubs if p[2] is not None]
        ranking = [{"observacion_id": o, "texto": (t or "")[:140], "interaccion": int(i), "fecha": f.astimezone(ZONA).date().isoformat(), "enlace": e}
                   for o, t, i, f, e in sorted(con_dato, key=lambda p: (-p[2], p[0]))[:10]]
        interaccion = {"total": sum(int(p[2]) for p in con_dato), "publicaciones_con_dato": len(con_dato),
                       "ranking": ranking, "temas_comentarios": None,
                       "nota_temas": "No se guardan perfiles personales de quienes comentan: solo el total de interacción pública, que es un indicador y no ventas."}
        return {"competidor_id": competidor_id, "competidor": comp[0], "desde": desde.isoformat(), "hasta": hasta.isoformat(),
                "frecuencia": frecuencia, "hashtags": hashtags, "interaccion": interaccion, "informativo": True, "modifica_precios": False,
                "nota": "Solo fuentes aprobadas con fecha de publicación real (API oficial u OSINT); la web pública no entra a estos análisis."}

    # ------------------------------------------------------------------ OSINT
    def _nombres_carta_real(self, empresa_id: str) -> list[str]:
        return [
            r[0] for r in self.c.execute(
                "SELECT nombre FROM productos_venta WHERE empresa_id = %s AND COALESCE(activo, true) "
                "ORDER BY nombre",
                (empresa_id,),
            ).fetchall()
        ]

    def _productos_mencionados(self, empresa_id: str, texto: str) -> list[str]:
        plano = _clave(texto or "")
        if not plano:
            return []
        hallados = []
        for nombre in self._nombres_carta_real(empresa_id):
            clave = _clave(nombre)
            if len(clave) < 3:
                continue
            if clave in plano or re.search(rf"(?:^|\s){re.escape(clave)}(?:\s|$)", plano):
                hallados.append(nombre)
        return hallados[:12]

    def _enriquecer(self, empresa_id: str, texto: str, tipo: str | None = None) -> dict[str, Any]:
        tipo_n = clasificar_tipo(texto, tipo)
        sent = sentimiento_de(texto)
        precios = precios_en(texto)
        descuentos = descuentos_en(texto)
        tags = [f"#{t}" for t in hashtags_de(texto)]
        productos = self._productos_mencionados(empresa_id, texto)
        sev = severidad_de(
            tipo=tipo_n, sentimiento=sent, precios=precios,
            descuentos=descuentos, productos_clave=productos,
        )
        return {
            "tipo": tipo_n, "sentimiento": sent, "precios_detectados": precios,
            "descuentos_detectados": descuentos, "hashtags": tags,
            "productos_mencionados": productos, "severidad": sev,
        }

    def registrar_senal_osint(
        self, actor: Actor, empresa_id: str, *,
        competidor_id: str, texto: str, tipo: str | None = None,
        canal: str = "manual", titulo: str = "", enlace: str | None = None,
        publicado_en: datetime | None = None, observacion_id: str | None = None,
        datos: dict | None = None,
    ) -> dict:
        actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
        if canal not in CANALES:
            raise TransicionInvalida("canal OSINT no reconocido")
        comp = self.c.execute(
            "SELECT nombre FROM mi_competidores WHERE empresa_id = %s AND id = %s",
            (empresa_id, competidor_id),
        ).fetchone()
        if comp is None:
            raise NoEncontrado("competidor no encontrado")
        texto_n = (texto or "").strip()
        if len(texto_n) < 3:
            raise TransicionInvalida("el texto de la señal es demasiado corto")
        meta = self._enriquecer(empresa_id, texto_n, tipo)
        sid = _id("OSN")
        aid = _id("OSA")
        with self.c.transaction():
            self.c.execute(
                "INSERT INTO mi_osint_senales "
                "(empresa_id, id, competidor_id, tipo, canal, titulo, texto, enlace, publicado_en, "
                "sentimiento, severidad, precios_detectados, descuentos_detectados, hashtags, "
                "productos_mencionados, observacion_id, datos) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    empresa_id, sid, competidor_id, meta["tipo"], canal,
                    (titulo or "")[:150], texto_n[:8000],
                    (enlace or "")[:300] or None, publicado_en,
                    meta["sentimiento"], meta["severidad"], meta["precios_detectados"],
                    meta["descuentos_detectados"], meta["hashtags"],
                    meta["productos_mencionados"], observacion_id, datos or {},
                ),
            )
            titulo_alerta = self._titulo_alerta(comp[0], meta)
            detalle = self._detalle_alerta(texto_n, meta)
            self.c.execute(
                "INSERT INTO mi_osint_alertas "
                "(empresa_id, id, senal_id, competidor_id, tipo, severidad, titulo, detalle, sentimiento, datos) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    empresa_id, aid, sid, competidor_id, meta["tipo"], meta["severidad"],
                    titulo_alerta[:200], detalle[:800], meta["sentimiento"],
                    {
                        "precios": meta["precios_detectados"],
                        "descuentos": meta["descuentos_detectados"],
                        "productos": meta["productos_mencionados"],
                        "hashtags": meta["hashtags"],
                    },
                ),
            )
        return {
            "senal_id": sid, "alerta_id": aid, "competidor_id": competidor_id,
            "competidor": comp[0], **meta, "modifica_precios": False,
        }

    @staticmethod
    def _titulo_alerta(competidor: str, meta: dict) -> str:
        tipo = meta["tipo"]
        if meta["severidad"] == "oportunidad":
            return f"{competidor}: queja o reseña negativa (oportunidad)"
        if tipo == "promocion":
            return f"{competidor}: promoción agresiva detectada"
        if tipo == "cambio_precio":
            return f"{competidor}: mención de precio"
        if tipo == "lanzamiento_carta":
            return f"{competidor}: posible lanzamiento de carta"
        if tipo in ("comentario", "resena"):
            return f"{competidor}: nuevo comentario / reseña"
        return f"{competidor}: nueva publicación"

    @staticmethod
    def _detalle_alerta(texto: str, meta: dict) -> str:
        partes = [texto[:240]]
        if meta["precios_detectados"]:
            partes.append("Precios: " + ", ".join(f"${p:,}".replace(",", ".") for p in meta["precios_detectados"]))
        if meta["descuentos_detectados"]:
            partes.append("Descuentos: " + ", ".join(meta["descuentos_detectados"]))
        if meta["productos_mencionados"]:
            partes.append("Productos Fadwa mencionados: " + ", ".join(meta["productos_mencionados"][:5]))
        return " · ".join(partes)

    def listar_alertas_osint(
        self, actor: Actor, empresa_id: str, *,
        competidor_id: str | None = None, tipo: str | None = None,
        severidad: str | None = None, estado: str | None = None,
        dias: int = 30, limite: int = 100,
    ) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        desde = datetime.now(ZONA) - timedelta(days=max(1, min(dias, 180)))
        sql = (
            "SELECT a.id, a.senal_id, a.competidor_id, c.nombre, a.tipo, a.severidad, a.titulo, "
            "a.detalle, a.sentimiento, a.estado, a.creado_en, a.datos, s.canal, s.enlace, s.texto "
            "FROM mi_osint_alertas a "
            "JOIN mi_competidores c ON c.empresa_id = a.empresa_id AND c.id = a.competidor_id "
            "JOIN mi_osint_senales s ON s.empresa_id = a.empresa_id AND s.id = a.senal_id "
            "WHERE a.empresa_id = %s AND a.creado_en >= %s"
        )
        params: list[Any] = [empresa_id, desde]
        if competidor_id:
            sql += " AND a.competidor_id = %s"
            params.append(competidor_id)
        if tipo:
            sql += " AND a.tipo = %s"
            params.append(tipo)
        if severidad:
            sql += " AND a.severidad = %s"
            params.append(severidad)
        if estado:
            sql += " AND a.estado = %s"
            params.append(estado)
        sql += " ORDER BY a.creado_en DESC LIMIT %s"
        params.append(max(1, min(int(limite), 500)))
        filas = []
        for r in self.c.execute(sql, tuple(params)).fetchall():
            filas.append({
                "alerta_id": r[0], "senal_id": r[1], "competidor_id": r[2], "competidor": r[3],
                "tipo": r[4], "severidad": r[5], "titulo": r[6], "detalle": r[7],
                "sentimiento": r[8], "estado": r[9],
                "creado_en": r[10].isoformat() if r[10] else None,
                "datos": r[11] or {}, "canal": r[12], "enlace": r[13],
                "texto": (r[14] or "")[:400],
            })
        contadores = self.c.execute(
            "SELECT "
            "count(*) FILTER (WHERE estado = 'nueva' AND severidad = 'alta'), "
            "count(*) FILTER (WHERE estado = 'nueva' AND severidad = 'seguimiento'), "
            "count(*) FILTER (WHERE estado = 'nueva' AND severidad = 'oportunidad'), "
            "count(*) FILTER (WHERE estado = 'nueva'), "
            "count(*) "
            "FROM mi_osint_alertas WHERE empresa_id = %s AND creado_en >= %s",
            (empresa_id, desde),
        ).fetchone()
        resumen_semana = self._resumen_osint(empresa_id, dias=7)
        return {
            "alertas": filas,
            "contadores": {
                "alta_nuevas": int(contadores[0] or 0),
                "seguimiento_nuevas": int(contadores[1] or 0),
                "oportunidad_nuevas": int(contadores[2] or 0),
                "nuevas": int(contadores[3] or 0),
                "total_periodo": int(contadores[4] or 0),
            },
            "graficos": resumen_semana,
            "top_accionables": resumen_semana.get("top_accionables") or [],
            "modifica_precios": False,
            "nota": "Alertas OSINT informativas: no cambian precios ni la carta.",
        }

    def _resumen_osint(self, empresa_id: str, *, dias: int = 7) -> dict:
        desde = datetime.now(ZONA) - timedelta(days=dias)
        por_comp = self.c.execute(
            "SELECT c.id, c.nombre, "
            "count(*) FILTER (WHERE s.tipo = 'post'), "
            "count(*) FILTER (WHERE s.tipo IN ('comentario', 'resena')), "
            "count(*) FILTER (WHERE s.tipo = 'promocion'), "
            "count(*) FILTER (WHERE s.tipo = 'cambio_precio'), "
            "count(*) FILTER (WHERE s.sentimiento = 'positivo'), "
            "count(*) FILTER (WHERE s.sentimiento = 'neutro'), "
            "count(*) FILTER (WHERE s.sentimiento = 'negativo'), "
            "count(*) "
            "FROM mi_osint_senales s "
            "JOIN mi_competidores c ON c.empresa_id = s.empresa_id AND c.id = s.competidor_id "
            "WHERE s.empresa_id = %s AND s.capturado_en >= %s "
            "GROUP BY c.id, c.nombre ORDER BY count(*) DESC, c.nombre",
            (empresa_id, desde),
        ).fetchall()
        barras = [
            {
                "competidor_id": r[0], "competidor": r[1],
                "posts": int(r[2]), "comentarios": int(r[3]),
                "promos": int(r[4]), "cambios_precio": int(r[5]),
                "sentimiento": {
                    "positivo": int(r[6]), "neutro": int(r[7]), "negativo": int(r[8]),
                },
                "total": int(r[9]),
            }
            for r in por_comp
        ]
        top = self.c.execute(
            "SELECT a.id, a.titulo, a.severidad, a.tipo, c.nombre, a.creado_en "
            "FROM mi_osint_alertas a "
            "JOIN mi_competidores c ON c.empresa_id = a.empresa_id AND c.id = a.competidor_id "
            "WHERE a.empresa_id = %s AND a.creado_en >= %s AND a.estado = 'nueva' "
            "AND a.severidad IN ('alta', 'oportunidad') "
            "ORDER BY CASE a.severidad WHEN 'alta' THEN 0 WHEN 'oportunidad' THEN 1 ELSE 2 END, "
            "a.creado_en DESC LIMIT 3",
            (empresa_id, desde),
        ).fetchall()
        return {
            "barras_por_competidor": barras,
            "top_accionables": [
                {
                    "alerta_id": r[0], "titulo": r[1], "severidad": r[2], "tipo": r[3],
                    "competidor": r[4],
                    "creado_en": r[5].isoformat() if r[5] else None,
                }
                for r in top
            ],
            "dias": dias,
        }

    def marcar_alerta_osint(
        self, actor: Actor, empresa_id: str, alerta_id: str, *, estado: str,
    ) -> dict:
        actor.exigir("aprobar_fuente_mercado", empresa_id, None)
        if estado not in ("revisada", "descartada", "nueva"):
            raise TransicionInvalida("estado de alerta inválido")
        fila = self.c.execute(
            "UPDATE mi_osint_alertas SET estado = %s, revisado_en = clock_timestamp(), revisado_por = %s "
            "WHERE empresa_id = %s AND id = %s RETURNING id, estado",
            (estado, actor.usuario_id, empresa_id, alerta_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("alerta OSINT no encontrada")
        return {"alerta_id": fila[0], "estado": fila[1], "modifica_precios": False}

    def ingerir_desde_observaciones(self, actor: Actor, empresa_id: str, *, limite: int = 50) -> dict:
        """Enriquece observaciones recientes (sin scrapear de más): crea señales OSINT si faltan."""
        actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
        filas = self.c.execute(
            "SELECT o.id, f.competidor_id, o.texto_minimo, o.enlace, o.fecha_publicacion, f.metodo "
            "FROM mi_observaciones o "
            "JOIN mi_fuentes f ON f.empresa_id = o.empresa_id AND f.id = o.fuente_id "
            "WHERE o.empresa_id = %s AND f.estado = 'aprobada' "
            "AND NOT o.purgado_por_revocacion AND NOT o.sospechoso_inyeccion "
            "AND NOT EXISTS ("
            "  SELECT 1 FROM mi_osint_senales s "
            "  WHERE s.empresa_id = o.empresa_id AND s.observacion_id = o.id"
            ") "
            "ORDER BY o.capturado_en DESC LIMIT %s",
            (empresa_id, max(1, min(int(limite), 200))),
        ).fetchall()
        creadas = 0
        for oid, cid, texto, enlace, publicado, metodo in filas:
            if not (texto or "").strip():
                continue
            canal = "observacion"
            if metodo == "web_publica":
                canal = "web_publica"
            elif metodo == "osintgram_experimental":
                canal = "instagram"
            self.registrar_senal_osint(
                actor, empresa_id, competidor_id=cid, texto=texto,
                canal=canal, enlace=enlace, publicado_en=publicado,
                observacion_id=oid,
            )
            creadas += 1
        return {"senales_creadas": creadas, "modifica_precios": False}
