"""Actividad de un competidor y Centro de Alertas OSINT.

Análisis de frecuencia/hashtags/interacción sobre fuentes con fecha de publicación real,
más captura y clasificación de señales OSINT (posts, comentarios, reseñas, promos, precios).
Una recomendación no cambia precios ni carta. Textos de interfaz sin códigos internos.
"""
from __future__ import annotations

import re
import statistics
from collections import Counter
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb

from ..core.permisos import Actor, NoEncontrado
from .operacion import Nucleo, TransicionInvalida, _id
from .osint_nlp import (
    ALCANCES,
    CANALES,
    ETIQUETA_AUDIENCIA,
    TEMAS_AUDIENCIA,
    clasificar_tipo,
    descuentos_en,
    hashtags_de,
    precios_en,
    sentimiento_de,
    severidad_de,
    temas_audiencia_de,
)
from .vistas_mercado import _clave

# Reexport para tests existentes (hashtags_de, etc.).
__all__ = [
    "ActividadCompetencia",
    "hashtags_de",
    "sentimiento_de",
    "precios_en",
    "descuentos_en",
    "clasificar_tipo",
    "severidad_de",
    "temas_audiencia_de",
]

ZONA = ZoneInfo("America/Santiago")
MINIMO_PUBLICACIONES = 20
MINIMO_PUBLICACIONES_RENDIMIENTO = 8
ETIQUETA_TEMA = {"atencion": "Atención", "cafe": "Café", "espera": "Espera", "productos": "Productos", "ambiente": "Ambiente", "precio": "Precio"}
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
METODOS_CON_FECHA_REAL = ("api_oficial", "osintgram_experimental")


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
                       "ranking": ranking, "temas_comentarios": self._temas_comentarios(empresa_id, competidor_id, ini, fin),
                       "nota_temas": "No se guardan perfiles personales de quienes comentan: solo conteos y temas agregados; la interacción pública es un indicador y no ventas."}
        return {"competidor_id": competidor_id, "competidor": comp[0], "desde": desde.isoformat(), "hasta": hasta.isoformat(),
                "frecuencia": frecuencia, "hashtags": hashtags, "interaccion": interaccion,
                "rendimiento": self._rendimiento(empresa_id, competidor_id, ini, fin), "informativo": True, "modifica_precios": False,
                "nota": "Solo fuentes aprobadas con fecha de publicación real (API oficial u OSINT); la web pública no entra a estos análisis."}

    def _temas_comentarios(self, empresa_id: str, competidor_id: str, ini: datetime, fin: datetime) -> dict | None:
        """Temas y sentimiento de comentarios y reseñas sobre un competidor: solo conteos, nunca quién escribió."""
        filas = self.c.execute(
            "SELECT texto, sentimiento FROM mi_osint_senales WHERE empresa_id = %s AND competidor_id = %s "
            "AND tipo IN ('comentario', 'resena') AND capturado_en >= %s AND capturado_en < %s LIMIT 1000",
            (empresa_id, competidor_id, ini, fin)).fetchall()
        if not filas:
            return None
        temas, sent = Counter(), Counter()
        for texto, sentimiento in filas:
            sent[sentimiento or sentimiento_de(texto or "")] += 1
            for t in temas_audiencia_de(texto or ""):
                temas[t] += 1
        return {"total": len(filas), "sentimiento": {k: sent.get(k, 0) for k in ("positivo", "neutro", "negativo")},
                "temas": [{"tema": t, "etiqueta": ETIQUETA_TEMA.get(t, t), "conteo": n} for t, n in sorted(temas.items(), key=lambda kv: (-kv[1], kv[0]))]}

    def _rendimiento(self, empresa_id: str, competidor_id: str, ini: datetime, fin: datetime) -> dict:
        """Vistas y compartidos frente a lo habitual de la propia cuenta (mediana): una cuenta grande siempre tiene más vistas."""
        filas = self.c.execute(
            "SELECT o.id, o.texto_minimo, o.vistas, o.compartidos, o.guardados, o.duracion_s, o.es_reel, o.es_colaboracion, o.fecha_publicacion, o.enlace "
            "FROM mi_observaciones o JOIN mi_fuentes f ON f.empresa_id = o.empresa_id AND f.id = o.fuente_id "
            "WHERE o.empresa_id = %s AND f.competidor_id = %s AND f.estado = 'aprobada' AND f.metodo = ANY(%s) "
            "AND NOT o.purgado_por_revocacion AND NOT o.sospechoso_inyeccion AND o.vistas IS NOT NULL AND o.vistas > 0 "
            "AND o.fecha_publicacion >= %s AND o.fecha_publicacion < %s",
            (empresa_id, competidor_id, list(METODOS_CON_FECHA_REAL), ini, fin)).fetchall()
        if len(filas) < MINIMO_PUBLICACIONES_RENDIMIENTO:
            return {"muestra_insuficiente": True, "publicaciones_con_vistas": len(filas), "minimo": MINIMO_PUBLICACIONES_RENDIMIENTO,
                    "nota": "Faltan publicaciones con vistas (solo las entrega una API oficial) para comparar contra lo habitual de la cuenta."}
        habitual = statistics.median(f[2] for f in filas)
        def fila(f):
            return {"observacion_id": f[0], "texto": (f[1] or "")[:140], "vistas": f[2], "veces_lo_habitual": round(f[2] / habitual, 1),
                    "compartidos": f[3], "compartidos_por_100_vistas": None if f[3] is None else round(f[3] * 100 / f[2], 1),
                    "guardados": f[4], "duracion_s": f[5], "es_reel": f[6], "es_colaboracion": f[7],
                    "fecha": f[8].astimezone(ZONA).date().isoformat(), "enlace": f[9]}
        todas = sorted((fila(f) for f in filas), key=lambda r: (-r["veces_lo_habitual"], r["observacion_id"]))
        def mediana(sel):
            v = [f[2] for f in filas if sel(f)]
            return {"publicaciones": len(v), "vistas_mediana": int(statistics.median(v)) if v else None}
        return {"muestra_insuficiente": False, "publicaciones_con_vistas": len(filas), "vistas_habituales": int(habitual),
                "mejores": todas[:5], "reels": mediana(lambda f: f[6]), "otras": mediana(lambda f: not f[6]),
                "con_colaboracion": mediana(lambda f: f[7]), "sin_colaboracion": mediana(lambda f: not f[7]),
                "nota": "«Veces lo habitual» compara cada publicación con la mediana de vistas de su propia cuenta. Indicador, no ventas."}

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

    def _enriquecer(
        self, empresa_id: str, texto: str, tipo: str | None = None,
        *, alcance: str = "competencia",
    ) -> dict[str, Any]:
        tipo_n = clasificar_tipo(texto, tipo)
        sent = sentimiento_de(texto)
        precios = precios_en(texto)
        descuentos = descuentos_en(texto)
        tags = [f"#{t}" for t in hashtags_de(texto)]
        productos = self._productos_mencionados(empresa_id, texto)
        temas = temas_audiencia_de(texto) if alcance == "audiencia_fadwa" else []
        sev = severidad_de(
            tipo=tipo_n, sentimiento=sent, precios=precios,
            descuentos=descuentos, productos_clave=productos, alcance=alcance,
        )
        return {
            "tipo": tipo_n, "sentimiento": sent, "precios_detectados": precios,
            "descuentos_detectados": descuentos, "hashtags": tags,
            "productos_mencionados": productos, "temas": temas, "severidad": sev,
        }

    def registrar_senal_osint(
        self, actor: Actor, empresa_id: str, *,
        competidor_id: str | None = None, texto: str, tipo: str | None = None,
        canal: str = "manual", titulo: str = "", enlace: str | None = None,
        publicado_en: datetime | None = None, observacion_id: str | None = None,
        datos: dict | None = None, alcance: str | None = None,
    ) -> dict:
        actor.exigir("ejecutar_recoleccion_mercado", empresa_id, None)
        if canal not in CANALES:
            raise TransicionInvalida("canal OSINT no reconocido")
        alcance_n = (alcance or ("audiencia_fadwa" if not competidor_id else "competencia")).strip()
        if alcance_n not in ALCANCES:
            raise TransicionInvalida("alcance OSINT no reconocido")
        if alcance_n == "audiencia_fadwa":
            competidor_id = None
            nombre_origen = ETIQUETA_AUDIENCIA
        else:
            if not competidor_id:
                raise TransicionInvalida("indica el competidor o marca alcance de audiencia Fadwa")
            comp = self.c.execute(
                "SELECT nombre FROM mi_competidores WHERE empresa_id = %s AND id = %s",
                (empresa_id, competidor_id),
            ).fetchone()
            if comp is None:
                raise NoEncontrado("competidor no encontrado")
            nombre_origen = comp[0]
        texto_n = (texto or "").strip()
        if len(texto_n) < 3:
            raise TransicionInvalida("el texto de la señal es demasiado corto")
        meta = self._enriquecer(empresa_id, texto_n, tipo, alcance=alcance_n)
        sid = _id("OSN")
        aid = _id("OSA")
        payload = {
            "precios": meta["precios_detectados"],
            "descuentos": meta["descuentos_detectados"],
            "productos": meta["productos_mencionados"],
            "hashtags": meta["hashtags"],
            "temas": meta["temas"],
            "alcance": alcance_n,
        }
        with self.c.transaction():
            self.c.execute(
                "INSERT INTO mi_osint_senales "
                "(empresa_id, id, competidor_id, alcance, tipo, canal, titulo, texto, enlace, publicado_en, "
                "sentimiento, severidad, precios_detectados, descuentos_detectados, hashtags, "
                "productos_mencionados, observacion_id, datos) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    empresa_id, sid, competidor_id, alcance_n, meta["tipo"], canal,
                    (titulo or "")[:150], texto_n[:8000],
                    (enlace or "")[:300] or None, publicado_en,
                    meta["sentimiento"], meta["severidad"], meta["precios_detectados"],
                    meta["descuentos_detectados"], meta["hashtags"],
                    meta["productos_mencionados"], observacion_id,
                    Jsonb({**(datos or {}), "temas": meta["temas"], "alcance": alcance_n}),
                ),
            )
            titulo_alerta = self._titulo_alerta(nombre_origen, meta, alcance=alcance_n)
            detalle = self._detalle_alerta(texto_n, meta)
            self.c.execute(
                "INSERT INTO mi_osint_alertas "
                "(empresa_id, id, senal_id, competidor_id, alcance, tipo, severidad, titulo, detalle, "
                "sentimiento, datos) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    empresa_id, aid, sid, competidor_id, alcance_n, meta["tipo"], meta["severidad"],
                    titulo_alerta[:200], detalle[:800], meta["sentimiento"], Jsonb(payload),
                ),
            )
        return {
            "senal_id": sid, "alerta_id": aid, "competidor_id": competidor_id,
            "competidor": nombre_origen if alcance_n == "competencia" else None,
            "origen": nombre_origen, "alcance": alcance_n,
            **meta, "modifica_precios": False,
        }

    @staticmethod
    def _titulo_alerta(origen: str, meta: dict, *, alcance: str = "competencia") -> str:
        tipo = meta["tipo"]
        if alcance == "audiencia_fadwa":
            if meta["sentimiento"] == "negativo":
                return f"{origen}: reclamo o reseña negativa"
            if meta["sentimiento"] == "positivo":
                return f"{origen}: elogio o reseña positiva"
            if tipo in ("comentario", "resena"):
                return f"{origen}: nuevo comentario / reseña"
            return f"{origen}: mención o publicación"
        if meta["severidad"] == "oportunidad":
            return f"{origen}: queja o reseña negativa (oportunidad)"
        if tipo == "promocion":
            return f"{origen}: promoción agresiva detectada"
        if tipo == "cambio_precio":
            return f"{origen}: mención de precio"
        if tipo == "lanzamiento_carta":
            return f"{origen}: posible lanzamiento de carta"
        if tipo in ("comentario", "resena"):
            return f"{origen}: nuevo comentario / reseña"
        return f"{origen}: nueva publicación"

    @staticmethod
    def _detalle_alerta(texto: str, meta: dict) -> str:
        partes = [texto[:240]]
        if meta.get("temas"):
            partes.append("Temas: " + ", ".join(meta["temas"]))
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
        alcance: str | None = None, dias: int = 30, limite: int = 100,
    ) -> dict:
        actor.exigir("ver_inteligencia_mercado", empresa_id, None)
        if alcance is not None and alcance not in ALCANCES:
            raise TransicionInvalida("alcance OSINT no reconocido")
        desde = datetime.now(ZONA) - timedelta(days=max(1, min(dias, 180)))
        sql = (
            "SELECT a.id, a.senal_id, a.competidor_id, c.nombre, a.tipo, a.severidad, a.titulo, "
            "a.detalle, a.sentimiento, a.estado, a.creado_en, a.datos, s.canal, s.enlace, s.texto, "
            "COALESCE(a.alcance, CASE WHEN a.competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END) "
            "FROM mi_osint_alertas a "
            "LEFT JOIN mi_competidores c ON c.empresa_id = a.empresa_id AND c.id = a.competidor_id "
            "JOIN mi_osint_senales s ON s.empresa_id = a.empresa_id AND s.id = a.senal_id "
            "WHERE a.empresa_id = %s AND a.creado_en >= %s"
        )
        params: list[Any] = [empresa_id, desde]
        if alcance:
            sql += " AND COALESCE(a.alcance, CASE WHEN a.competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END) = %s"
            params.append(alcance)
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
            alc = r[15]
            nombre = r[3] if alc == "competencia" else ETIQUETA_AUDIENCIA
            filas.append({
                "alerta_id": r[0], "senal_id": r[1], "competidor_id": r[2],
                "competidor": nombre, "origen": nombre, "alcance": alc,
                "tipo": r[4], "severidad": r[5], "titulo": r[6], "detalle": r[7],
                "sentimiento": r[8], "estado": r[9],
                "creado_en": r[10].isoformat() if r[10] else None,
                "datos": r[11] or {}, "canal": r[12], "enlace": r[13],
                "texto": (r[14] or "")[:400],
                "temas": (r[11] or {}).get("temas") or [],
            })
        contadores = self.c.execute(
            "SELECT "
            "count(*) FILTER (WHERE estado = 'nueva' AND severidad = 'alta'), "
            "count(*) FILTER (WHERE estado = 'nueva' AND severidad = 'seguimiento'), "
            "count(*) FILTER (WHERE estado = 'nueva' AND severidad = 'oportunidad'), "
            "count(*) FILTER (WHERE estado = 'nueva'), "
            "count(*), "
            "count(*) FILTER (WHERE COALESCE(alcance, CASE WHEN competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END) = 'audiencia_fadwa'), "
            "count(*) FILTER (WHERE COALESCE(alcance, CASE WHEN competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END) = 'competencia') "
            "FROM mi_osint_alertas WHERE empresa_id = %s AND creado_en >= %s",
            (empresa_id, desde),
        ).fetchone()
        resumen_semana = self._resumen_osint(empresa_id, dias=7)
        pulso = self._pulso_audiencia(empresa_id, dias=max(1, min(dias, 180)))
        return {
            "alertas": filas,
            "contadores": {
                "alta_nuevas": int(contadores[0] or 0),
                "seguimiento_nuevas": int(contadores[1] or 0),
                "oportunidad_nuevas": int(contadores[2] or 0),
                "nuevas": int(contadores[3] or 0),
                "total_periodo": int(contadores[4] or 0),
                "audiencia_fadwa": int(contadores[5] or 0),
                "competencia": int(contadores[6] or 0),
            },
            "graficos": resumen_semana,
            "pulso_audiencia": pulso,
            "top_accionables": resumen_semana.get("top_accionables") or [],
            "filtro_alcance": alcance,
            "modifica_precios": False,
            "nota": "Alertas OSINT informativas: no cambian precios ni la carta. Incluyen competencia y audiencia Fadwa.",
        }

    def _pulso_audiencia(self, empresa_id: str, *, dias: int = 30) -> dict:
        """Mini-resumen de sentimiento y temas de reseñas/comentarios de clientes Fadwa."""
        desde = datetime.now(ZONA) - timedelta(days=dias)
        sent = self.c.execute(
            "SELECT "
            "count(*) FILTER (WHERE sentimiento = 'positivo'), "
            "count(*) FILTER (WHERE sentimiento = 'neutro'), "
            "count(*) FILTER (WHERE sentimiento = 'negativo'), "
            "count(*) "
            "FROM mi_osint_senales "
            "WHERE empresa_id = %s AND capturado_en >= %s "
            "AND COALESCE(alcance, CASE WHEN competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END) = 'audiencia_fadwa'",
            (empresa_id, desde),
        ).fetchone()
        textos = self.c.execute(
            "SELECT texto, datos FROM mi_osint_senales "
            "WHERE empresa_id = %s AND capturado_en >= %s "
            "AND COALESCE(alcance, CASE WHEN competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END) = 'audiencia_fadwa' "
            "ORDER BY capturado_en DESC LIMIT 400",
            (empresa_id, desde),
        ).fetchall()
        cuenta_temas: Counter = Counter()
        for texto, datos in textos:
            temas = (datos or {}).get("temas") if isinstance(datos, dict) else None
            if not temas:
                temas = temas_audiencia_de(texto or "")
            for t in temas or []:
                if t in TEMAS_AUDIENCIA:
                    cuenta_temas[t] += 1
        temas_freq = [
            {"tema": t, "etiqueta": {
                "atencion": "Atención", "cafe": "Café", "espera": "Espera",
                "productos": "Productos", "ambiente": "Ambiente", "precio": "Precio",
            }.get(t, t), "conteo": n}
            for t, n in sorted(cuenta_temas.items(), key=lambda kv: (-kv[1], kv[0]))
        ]
        pos, neu, neg, total = (int(sent[0] or 0), int(sent[1] or 0), int(sent[2] or 0), int(sent[3] or 0))
        return {
            "etiqueta": ETIQUETA_AUDIENCIA,
            "dias": dias,
            "total_senales": total,
            "sentimiento": {"positivo": pos, "neutro": neu, "negativo": neg},
            "temas_frecuentes": temas_freq,
            "modifica_precios": False,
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
            "AND COALESCE(s.alcance, 'competencia') = 'competencia' "
            "GROUP BY c.id, c.nombre ORDER BY count(*) DESC, c.nombre",
            (empresa_id, desde),
        ).fetchall()
        barras = [
            {
                "competidor_id": r[0], "competidor": r[1], "alcance": "competencia",
                "posts": int(r[2]), "comentarios": int(r[3]),
                "promos": int(r[4]), "cambios_precio": int(r[5]),
                "sentimiento": {
                    "positivo": int(r[6]), "neutro": int(r[7]), "negativo": int(r[8]),
                },
                "total": int(r[9]),
            }
            for r in por_comp
        ]
        # Fila sintética de audiencia Fadwa para el gráfico cuando hay señales propias.
        aud = self.c.execute(
            "SELECT "
            "count(*) FILTER (WHERE tipo = 'post'), "
            "count(*) FILTER (WHERE tipo IN ('comentario', 'resena')), "
            "count(*) FILTER (WHERE tipo = 'promocion'), "
            "count(*) FILTER (WHERE tipo = 'cambio_precio'), "
            "count(*) FILTER (WHERE sentimiento = 'positivo'), "
            "count(*) FILTER (WHERE sentimiento = 'neutro'), "
            "count(*) FILTER (WHERE sentimiento = 'negativo'), "
            "count(*) "
            "FROM mi_osint_senales "
            "WHERE empresa_id = %s AND capturado_en >= %s "
            "AND COALESCE(alcance, CASE WHEN competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END) = 'audiencia_fadwa'",
            (empresa_id, desde),
        ).fetchone()
        if aud and int(aud[7] or 0) > 0:
            barras.insert(0, {
                "competidor_id": None, "competidor": "Audiencia Fadwa",
                "alcance": "audiencia_fadwa",
                "posts": int(aud[0]), "comentarios": int(aud[1]),
                "promos": int(aud[2]), "cambios_precio": int(aud[3]),
                "sentimiento": {
                    "positivo": int(aud[4]), "neutro": int(aud[5]), "negativo": int(aud[6]),
                },
                "total": int(aud[7]),
            })
        top = self.c.execute(
            "SELECT a.id, a.titulo, a.severidad, a.tipo, "
            "COALESCE(c.nombre, %s), a.creado_en, "
            "COALESCE(a.alcance, CASE WHEN a.competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END) "
            "FROM mi_osint_alertas a "
            "LEFT JOIN mi_competidores c ON c.empresa_id = a.empresa_id AND c.id = a.competidor_id "
            "WHERE a.empresa_id = %s AND a.creado_en >= %s AND a.estado = 'nueva' "
            "AND a.severidad IN ('alta', 'oportunidad') "
            "ORDER BY CASE a.severidad WHEN 'alta' THEN 0 WHEN 'oportunidad' THEN 1 ELSE 2 END, "
            "a.creado_en DESC LIMIT 3",
            (ETIQUETA_AUDIENCIA, empresa_id, desde),
        ).fetchall()
        return {
            "barras_por_competidor": barras,
            "top_accionables": [
                {
                    "alerta_id": r[0], "titulo": r[1], "severidad": r[2], "tipo": r[3],
                    "competidor": r[4], "origen": r[4], "alcance": r[6],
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
