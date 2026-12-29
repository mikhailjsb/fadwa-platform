"""Caducidad y descongelación por porciones (RF-071, SDD-08, CA-08.01).

Un lote congelado (p. ej. una torta de 10 porciones) se descongela por porciones. Descongelar **no crea stock**: el saldo del
kardex no cambia, solo se reparte entre porciones «congeladas» y porciones «asignadas» (descongeladas con un reloj en marcha).
Reglas:
* El vencimiento efectivo de lo descongelado es el menor entre inicio + plazo interno y la fecha límite del lote.
  El plazo lo indica quien descongela: no hay plazo sanitario por defecto (VT-07, sin protocolo aprobado).
* Un lote vencido, en cuarentena o bloqueado no se descongela. Lo asignado cuyo vencimiento efectivo pasó queda vencido
  y no cuenta como apto; se descarta con motivo. Descartar saca las porciones del stock (baja automática, merma): no hace falta
  una baja de inventario aparte, y una baja manual posterior no puede volver a sacar esas mismas porciones.
* Sin protocolo sanitario aprobado solo se puede simular (`modo = simulado`); el modo `real` exige ese protocolo.
* Repetir la transición con la misma clave de idempotencia devuelve lo mismo y no duplica.
* Proponer qué descongelar usa FEFO entre lotes aptos; la propuesta siempre requiere aprobación operativa de una persona.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal

from ..core.permisos import Actor, NoEncontrado
from . import lotes
from .abastecimiento import Abastecimiento
from .operacion import TransicionInvalida

CONDICIONES = ("ambiente", "refrigerado", "congelado")
MAX_PLAZO_HORAS = 24 * 30
MOTIVO_DESCARTE = "Descarte de descongelación: "
MIN_MOTIVO = 10
CONDICION = ("COALESCE((SELECT c.condicion FROM lote_condiciones c WHERE c.empresa_id = l.empresa_id AND c.lote_id = l.id "
             "ORDER BY c.id DESC LIMIT 1), 'ambiente')")


def _entero(valor, nombre: str, *, minimo: int = 1, maximo: int | None = None) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo or (maximo is not None and valor > maximo):
        raise TransicionInvalida(f"{nombre} inválido")
    return valor


def _numero(valor: Decimal):
    """Entero cuando lo es (la pantalla espera porciones enteras) y decimal cuando no: nunca se trunca en silencio."""
    return int(valor) if valor == valor.to_integral_value() else float(valor)


def _fin_del_dia(dia) -> datetime:
    """Último instante en que un lote con esa fecha límite sigue apto: el día completo, hora de Chile."""
    return datetime.combine(dia + timedelta(days=1), time.min, tzinfo=lotes.ZONA)


class Descongelacion(Abastecimiento):
    # ------------------------------------------------------------------ condición del lote
    def definir_condicion(self, actor: Actor, empresa_id: str, lote_id: str, condicion: str) -> dict:
        if condicion not in CONDICIONES:
            raise TransicionInvalida("la condición debe ser ambiente, refrigerado o congelado")
        with self.c.transaction():
            fila = self.c.execute(f"SELECT sucursal_id, {CONDICION} FROM lotes l WHERE l.empresa_id = %s AND l.id = %s FOR UPDATE OF l",
                                  (empresa_id, lote_id)).fetchone()
            if fila is None:
                raise NoEncontrado("recurso no encontrado")
            sucursal_id, anterior = fila
            actor.exigir("registrar_recepcion", empresa_id, sucursal_id)
            if anterior != condicion:
                self.c.execute("INSERT INTO lote_condiciones (empresa_id, lote_id, condicion, actor) VALUES (%s, %s, %s, %s)",
                               (empresa_id, lote_id, condicion, actor.usuario_id))
                self._auditar(actor, empresa_id, sucursal_id, "definir_condicion_lote", "lote", lote_id,
                              datos={"anterior": anterior, "nueva": condicion})
        return {"lote_id": lote_id, "condicion": condicion}

    # ------------------------------------------------------------------ lectura
    def _estado_lote(self, empresa_id: str, lote_id: str, ahora: datetime, *, bloquear: bool = False) -> dict:
        fila = self.c.execute(
            f"SELECT l.sucursal_id, l.insumo_id, {CONDICION}, l.fecha_limite, {lotes.ESTADO_LOTE}, "
            "(SELECT COALESCE(sum(k.cantidad), 0) FROM movimientos_kardex k WHERE k.empresa_id = l.empresa_id AND k.lote_id = l.id) "
            "FROM lotes l WHERE l.empresa_id = %s AND l.id = %s" + (" FOR UPDATE OF l" if bloquear else ""),
            (empresa_id, lote_id)).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        sucursal_id, insumo_id, condicion, limite, estado, saldo = fila
        asignadas = self.c.execute(
            "SELECT COALESCE(sum(porciones) FILTER (WHERE vence_en > %s), 0), COALESCE(sum(porciones) FILTER (WHERE vence_en <= %s), 0) "
            "FROM descongelaciones WHERE empresa_id = %s AND lote_id = %s AND estado = 'asignada'",
            (ahora, ahora, empresa_id, lote_id)).fetchone()
        aptas, vencidas = int(asignadas[0]), int(asignadas[1])
        motivo = None
        if estado != "disponible":
            motivo = f"lote en estado {estado}"
        elif limite is not None and ahora >= _fin_del_dia(limite):
            motivo = "lote vencido"
        saldo_dec = Decimal(saldo)   # sin truncar: un saldo de 9,5 no es 9
        # Las porciones ya descongeladas y sin cerrar (vigentes o vencidas): la pantalla las muestra para marcarlas usadas o descartadas.
        vigentes = [{"id": i, "porciones": p, "modo": m, "vence_en": v.isoformat(), "vencida": v <= ahora}
                    for i, p, m, v in self.c.execute(
                        "SELECT id, porciones, modo, vence_en FROM descongelaciones WHERE empresa_id = %s AND lote_id = %s "
                        "AND estado = 'asignada' ORDER BY vence_en", (empresa_id, lote_id)).fetchall()]
        return {"descongelaciones": vigentes, "estado_lote": estado, "lote_id": lote_id, "sucursal_id": sucursal_id, "insumo_id": insumo_id, "condicion": condicion,
                "fecha_limite": limite.isoformat() if limite else None, "apto": motivo is None, "motivo_no_apto": motivo,
                "saldo": _numero(saldo_dec), "congeladas": _numero(max(Decimal(0), saldo_dec - aptas - vencidas)),
                "asignadas_aptas": aptas, "asignadas_vencidas": vencidas}

    def estado(self, actor: Actor, empresa_id: str, sucursal_id: str, insumo_id: str, *, ahora: datetime | None = None) -> list[dict]:
        actor.exigir("ver", empresa_id, sucursal_id)
        ahora = ahora or datetime.now(lotes.ZONA)
        ids = self.c.execute("SELECT id FROM lotes WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s "
                             "ORDER BY fecha_limite NULLS LAST, fecha_recepcion, id", (empresa_id, sucursal_id, insumo_id)).fetchall()
        return [e for (i,) in ids if (e := self._estado_lote(empresa_id, i, ahora))["saldo"] > 0]

    def proponer(self, actor: Actor, empresa_id: str, sucursal_id: str, insumo_id: str, demanda, *,
                 ahora: datetime | None = None) -> dict:
        """Cuántas porciones descongelar para cubrir la demanda con lo apto, primero lo que vence primero (FEFO).
        Es solo una propuesta: descongelar exige que una persona la apruebe (`descongelar`)."""
        demanda = _entero(demanda, "demanda", minimo=0, maximo=100_000)
        lista = self.estado(actor, empresa_id, sucursal_id, insumo_id, ahora=ahora)
        listas = sum(e["asignadas_aptas"] for e in lista if e["apto"])
        falta, propuestas = max(0, demanda - listas), []
        for e in lista:
            if falta <= 0:
                break
            if e["apto"] and e["condicion"] == "congelado" and e["congeladas"] > 0:
                toma = min(e["congeladas"], falta)
                propuestas.append({"lote_id": e["lote_id"], "porciones": toma})
                falta -= toma
        return {"insumo_id": insumo_id, "demanda": demanda, "listas_aptas": listas, "propuestas": propuestas,
                "sin_cubrir": falta, "requiere_aprobacion": True}

    # ------------------------------------------------------------------ comandos
    def descongelar(self, actor: Actor, empresa_id: str, sucursal_id: str, lote_id: str, porciones, plazo_horas, *,
                    modo: str = "simulado", protocolo_aprobado: bool = False, clave: str | None = None,
                    ahora: datetime | None = None) -> dict:
        porciones = _entero(porciones, "porciones", maximo=10_000)
        plazo_horas = _entero(plazo_horas, "plazo en horas", maximo=MAX_PLAZO_HORAS)
        if modo not in ("simulado", "real"):
            raise TransicionInvalida("el modo debe ser simulado o real")
        actor.exigir("descongelar", empresa_id, sucursal_id)
        if modo == "real" and not protocolo_aprobado:
            raise TransicionInvalida("sin protocolo sanitario aprobado la descongelación solo se puede simular")

        def operacion() -> dict:
            momento = ahora or datetime.now(lotes.ZONA)
            e = self._estado_lote(empresa_id, lote_id, momento, bloquear=True)
            if e["sucursal_id"] != sucursal_id:
                raise NoEncontrado("recurso no encontrado")
            if not e["apto"]:
                raise TransicionInvalida(f"el lote no se puede descongelar: {e['motivo_no_apto']}")
            if e["condicion"] != "congelado":
                raise TransicionInvalida("el lote no está congelado")
            if porciones > e["congeladas"]:
                raise TransicionInvalida(f"solo quedan {e['congeladas']} porciones congeladas en el lote")
            vence = momento + timedelta(hours=plazo_horas)
            if e["fecha_limite"]:
                vence = min(vence, _fin_del_dia(datetime.fromisoformat(e["fecha_limite"]).date()))
            descongelacion_id = lotes.nuevo_id("DES")
            ubicacion_id = self._ubicacion_del_lote(empresa_id, lote_id, porciones)
            self.c.execute(
                "INSERT INTO descongelaciones (empresa_id, id, sucursal_id, lote_id, insumo_id, porciones, modo, plazo_horas, "
                "iniciada_en, vence_en, actor, clave) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (empresa_id, descongelacion_id, sucursal_id, lote_id, e["insumo_id"], porciones, modo, plazo_horas, momento, vence,
                 actor.usuario_id, clave))
            self._auditar(actor, empresa_id, sucursal_id, "descongelar", "lote", lote_id,
                          datos={"descongelacion": descongelacion_id, "porciones": porciones, "plazo_horas": plazo_horas, "modo": modo,
                                 "vence_en": vence.isoformat(), "ubicacion": ubicacion_id})
            return {"descongelacion_id": descongelacion_id, "lote_id": lote_id, "insumo_id": e["insumo_id"], "porciones": porciones,
                    "modo": modo, "iniciada_en": momento.isoformat(), "vence_en": vence.isoformat(), "stock_creado": 0,
                    "congeladas": e["congeladas"] - porciones, "asignadas_aptas": e["asignadas_aptas"] + porciones}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "descongelar",
                                  {"lote": lote_id, "porciones": porciones, "plazo_horas": plazo_horas, "modo": modo}, operacion)

    def _ubicacion_del_lote(self, empresa_id: str, lote_id: str, porciones: int | None = None) -> str | None:
        """Dónde está la descongelación: no la ubicación con más saldo del lote.

        Si el lote está partido, se atribuye a una ubicación que alcance para las porciones. Primero la de
        entrada del lote si todavía alcanza; si no, cocina si alcanza; si no, otra por id. Si ninguna alcanza,
        se deja donde todavía haya saldo, en el mismo orden. Queda en la auditoría para que el descarte baje
        ESA ubicación aunque después el lote se mueva."""
        filas = self.c.execute(
            "SELECT ubicacion_id, COALESCE(sum(cantidad), 0) FROM movimientos_kardex WHERE empresa_id = %s AND lote_id = %s "
            "GROUP BY ubicacion_id HAVING sum(cantidad) > 0 ORDER BY ubicacion_id", (empresa_id, lote_id)).fetchall()
        if not filas:
            return None
        saldos = [(u, Decimal(s)) for u, s in filas]
        entrada = self.c.execute(
            "SELECT ubicacion_id FROM movimientos_kardex WHERE empresa_id = %s AND lote_id = %s AND cantidad > 0 "
            "ORDER BY id LIMIT 1", (empresa_id, lote_id)).fetchone()
        origen = entrada[0] if entrada else None
        pedido = Decimal(porciones) if porciones else None

        def orden(ubicacion: str) -> tuple:
            return (0 if ubicacion == origen else 1, 0 if ubicacion == "COCINA" else 1, ubicacion)

        candidatos = [u for u, s in saldos if pedido is None or s >= pedido] or [u for u, _ in saldos]
        return min(candidatos, key=orden)

    def _ubicacion_de_la_descongelacion(self, empresa_id: str, descongelacion_id: str, lote_id: str,
                                       porciones: int | None = None) -> str | None:
        fila = self.c.execute(
            "SELECT datos->>'ubicacion' FROM auditoria_operaciones WHERE empresa_id = %s AND accion = 'descongelar' AND entidad = 'lote' "
            "AND entidad_id = %s AND datos->>'descongelacion' = %s ORDER BY id DESC LIMIT 1", (empresa_id, lote_id, descongelacion_id)).fetchone()
        if fila and fila[0]:
            return fila[0]
        return self._ubicacion_del_lote(empresa_id, lote_id, porciones)   # descongelaciones anteriores a este registro

    def cerrar(self, actor: Actor, empresa_id: str, descongelacion_id: str, estado: str, motivo: str | None = None) -> dict:
        """Marca lo descongelado como `usada` o `descartada` (con motivo). Una vez cerrada no cambia."""
        if estado not in ("usada", "descartada"):
            raise TransicionInvalida("el estado debe ser usada o descartada")
        motivo = (motivo or "").strip()
        if estado == "descartada" and len(motivo) < MIN_MOTIVO:
            raise TransicionInvalida(f"escribe el motivo, con al menos {MIN_MOTIVO} letras")
        with self.c.transaction():
            fila = self.c.execute("SELECT sucursal_id, estado, lote_id, porciones, insumo_id, vence_en FROM descongelaciones "
                                  "WHERE empresa_id = %s AND id = %s FOR UPDATE", (empresa_id, descongelacion_id)).fetchone()
            if fila is None:
                raise NoEncontrado("recurso no encontrado")
            sucursal_id, actual, lote_id, porciones, insumo_id, vence_en = fila
            actor.exigir("descongelar", empresa_id, sucursal_id)
            if actual != "asignada":
                raise TransicionInvalida(f"esa descongelación ya está {actual}")
            self.c.execute("UPDATE descongelaciones SET estado = %s, motivo = %s WHERE empresa_id = %s AND id = %s",
                           (estado, motivo or None, empresa_id, descongelacion_id))
            baja_id = self._baja_por_descarte(actor, empresa_id, sucursal_id, lote_id, insumo_id, porciones, vence_en, motivo,
                                        self._ubicacion_de_la_descongelacion(empresa_id, descongelacion_id, lote_id, porciones)) \
                if estado == "descartada" else None
            self._auditar(actor, empresa_id, sucursal_id, f"descongelacion_{estado}", "lote", lote_id, motivo,
                          datos={"descongelacion": descongelacion_id, "porciones": porciones, "baja": baja_id})
        return {"descongelacion_id": descongelacion_id, "estado": estado, "porciones": porciones}

    def _baja_por_descarte(self, actor: Actor, empresa_id: str, sucursal_id: str, lote_id: str, insumo_id: str, porciones: int,
                           vence_en: datetime, motivo: str, ubicacion_id: str | None) -> str | None:
        """Lo descartado SALE del stock del lote (merma con su baja y su motivo). Antes solo se cerraba el registro: el saldo seguía igual
        y esas porciones volvían a figurar como «congeladas», listas para descongelarse otra vez.
        `usada` no mueve nada: la venta ya descontó. Si el lote ya no tiene esas porciones (se vendieron o se dieron de baja a mano), se
        descuenta solo lo que queda. El motivo lleva el prefijo `MOTIVO_DESCARTE` para que se vea que la baja fue automática. Una baja
        manual posterior solo se rechaza si pide más de lo que queda: eso sería volver a sacar las porciones ya descartadas."""
        if ubicacion_id is None:
            return None
        disponible = self.c.execute("SELECT COALESCE(sum(cantidad), 0) FROM movimientos_kardex WHERE empresa_id = %s AND lote_id = %s "
                                    "AND ubicacion_id = %s", (empresa_id, lote_id, ubicacion_id)).fetchone()[0]
        if disponible <= 0:
            return None
        cantidad = min(Decimal(porciones), Decimal(disponible))
        baja_id = lotes.nuevo_id("BAJ")
        tipo = "vencido" if vence_en <= datetime.now(lotes.ZONA) else "danado"
        self.c.execute("INSERT INTO bajas_inventario (empresa_id, id, sucursal_id, ubicacion_id, insumo_id, cantidad, tipo, motivo, actor) "
                       "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                       (empresa_id, baja_id, sucursal_id, ubicacion_id, insumo_id, cantidad, tipo, MOTIVO_DESCARTE + motivo, actor.usuario_id))
        self.c.execute(
            "INSERT INTO movimientos_kardex (empresa_id, sucursal_id, insumo_id, ubicacion_id, cantidad, causa, baja_id, lote_id, sin_lote, "
            "costo_unitario_clp, actor) SELECT %s, %s, %s, %s, %s, 'merma', %s, l.id, false, l.costo_unitario_clp, %s "
            "FROM lotes l WHERE l.empresa_id = %s AND l.id = %s",
            (empresa_id, sucursal_id, insumo_id, ubicacion_id, -cantidad, baja_id, actor.usuario_id, empresa_id, lote_id))
        return baja_id
