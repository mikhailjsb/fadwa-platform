"""Actividad de un competidor sobre lo ya recolectado (SDD-14; IN-01 a IN-03, #198 a #200). Solo lectura.

* IN-01 frecuencia de publicación: matriz día × hora (America/Santiago), los 3 mejores tramos; menos de 20 publicaciones
  se informa «muestra insuficiente».
* IN-02 hashtags: top 10 con conteo, primera y última aparición y variación contra el período anterior (mayúsculas
  y minúsculas cuentan como uno).
* IN-03 interacción: publicaciones ordenadas por interacción pública (proxy, no ventas) y su total.

Solo fuentes aprobadas con **fecha de publicación real** (`api_oficial`, `osintgram_experimental`): la web pública guarda la
fecha de captura, y contarla como fecha de publicación sería inventar datos. No hay perfiles personales: nunca se guardan
quienes comentan (RF-085), por eso los temas de los comentarios no se pueden calcular y se informa así. Una recomendación
no cambia precios ni carta."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..core.permisos import Actor, NoEncontrado
from .operacion import Nucleo

ZONA = ZoneInfo("America/Santiago")
MINIMO_PUBLICACIONES = 20
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
METODOS_CON_FECHA_REAL = ("api_oficial", "osintgram_experimental")
_HASHTAG = re.compile(r"(?<![\w#])#([^\W\d_][\w]{1,59})", re.UNICODE)


def _clave(tag: str) -> str:
    t = unicodedata.normalize("NFD", tag.casefold())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def hashtags_de(texto: str) -> list[str]:
    """Hashtags únicos del texto, sin distinguir mayúsculas ni tildes."""
    return list(dict.fromkeys(_clave(m) for m in _HASHTAG.findall(texto or "")))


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

        # IN-01 matriz día × hora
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

        # IN-02 hashtags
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

        # IN-03 interacción agregada
        con_dato = [p for p in pubs if p[2] is not None]
        ranking = [{"observacion_id": o, "texto": (t or "")[:140], "interaccion": int(i), "fecha": f.astimezone(ZONA).date().isoformat(), "enlace": e}
                   for o, t, i, f, e in sorted(con_dato, key=lambda p: (-p[2], p[0]))[:10]]
        interaccion = {"total": sum(int(p[2]) for p in con_dato), "publicaciones_con_dato": len(con_dato),
                       "ranking": ranking, "temas_comentarios": None,
                       "nota_temas": "No se guardan los comentarios ni quién los escribe (RF-085): solo el total de interacción pública, que es un indicador y no ventas."}
        return {"competidor_id": competidor_id, "competidor": comp[0], "desde": desde.isoformat(), "hasta": hasta.isoformat(),
                "frecuencia": frecuencia, "hashtags": hashtags, "interaccion": interaccion, "informativo": True, "modifica_precios": False,
                "nota": "Solo fuentes aprobadas con fecha de publicación real (API oficial u OSINT); la web pública no entra a estos análisis."}
