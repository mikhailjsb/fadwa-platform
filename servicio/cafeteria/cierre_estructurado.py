"""Cierre de caja estructurado y configurable (specs/cierre-caja-getnet-fundacion-propinas.md).

Reúne en un solo lugar lo que hoy se anota a mano en la planilla de cierre: efectivo (fondo, ventas, esperado, contado, retiro, lo que queda para
mañana), tarjeta por tipo (crédito, débito, prepago) con el voucher de Getnet, transferencias, ventas de terceros (Fundación) y propinas.

Principios:
* Los ítems del cierre son un mantenedor por empresa (`caja_conceptos`); lo que se puede configurar no está escrito en el código.
* Cada monto es una partida de solo inserción: corregir es anotar otra que reemplaza a la anterior, con su motivo; nada se pisa.
* La evidencia del voucher (foto o PDF) se guarda tal como llegó, sin recortar ni censurar.
* El sistema valida solo: el voucher debe sumar su total, coincidir con lo cobrado con tarjeta, las propinas necesitan personas en el turno.
* Fundación y propinas son dinero de otros (pasivos): no son venta propia.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime

from psycopg.types.json import Json

from ..core.permisos import Actor, Denegado, NoEncontrado
from .. import vision
from . import lectura_voucher, lotes
from .caja import Caja, DatoInvalido, _iso, _monto, _pesos, _texto
from .operacion import TransicionInvalida
from .titulares_venta import TitularesVenta

# (id, nombre, grupo, naturaleza, rol, con_cantidad, orden)
CONCEPTOS_BASE = (
    ("tarjeta_credito", "Crédito", "tarjeta", "informativo", "componente_tarjeta", True, 10),
    ("tarjeta_debito", "Débito", "tarjeta", "informativo", "componente_tarjeta", True, 20),
    ("tarjeta_prepago", "Prepago", "tarjeta", "informativo", "componente_tarjeta", True, 30),
    ("tarjeta_total_voucher", "Total ventas del voucher", "tarjeta", "informativo", "total_tarjeta", True, 40),
    ("tarjeta_anulaciones", "Anulaciones y devoluciones", "tarjeta", "informativo", "anulaciones", True, 50),
    ("vueltos_tarjeta", "Vueltos (Getnet)", "tarjeta", "informativo", "vueltos", True, 60),
    ("propina_tarjeta", "Propinas con tarjeta (Getnet)", "propina", "propina", "propina_tarjeta", True, 70),
    ("propina_efectivo", "Propinas en efectivo", "propina", "propina", "propina_efectivo", False, 80),
    ("fundacion", "Ventas de la Fundación", "tercero", "venta_tercero", "fundacion", True, 90),
)
GRUPOS = ("tarjeta", "transferencia", "tercero", "propina", "otro")
NATURALEZAS = ("venta_propia", "venta_tercero", "propina", "informativo")
ROLES = ("componente_tarjeta", "total_tarjeta", "anulaciones", "propina_tarjeta", "propina_efectivo", "vueltos", "fundacion")
TIPOS_EVIDENCIA = ("voucher_resumen", "voucher_detalle", "comprobante_deposito", "otro")
MIMES = {"image/jpeg": (b"\xff\xd8\xff",), "image/png": (b"\x89PNG\r\n\x1a\n",), "image/webp": (b"RIFF",), "application/pdf": (b"%PDF",)}
MAXIMO_EVIDENCIA = 10 * 1024 * 1024
MIN_MOTIVO = 5
_ID_CONCEPTO = re.compile(r"^[a-z0-9_]{2,40}$")

TIPOS_PLANTILLA = ("corte_x", "corte_z", "cierre")
PAPELES = ("termico80", "termico58", "a4")
SECCIONES = ("efectivo", "tarjeta", "transferencia", "terceros", "propinas", "personas", "validaciones", "firmas")
PLANTILLA_BASE = {
    "papel": "termico80", "copias": 1,
    "encabezado": ["Cafetería Fadwa"], "pie": ["Documento de control interno"],
    "secciones": {s: True for s in SECCIONES},
    "etiquetas": {},
}


def _hora(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone(lectura_voucher.ZONA).strftime("%d/%m %H:%M")
    except ValueError:
        return iso


def _entero(valor, campo: str, *, minimo: int = 0, maximo: int = 1_000_000_000) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or not minimo <= valor <= maximo:
        raise DatoInvalido(f"{campo}: número entero entre {minimo} y {maximo}")
    return valor


class CierreEstructurado(TitularesVenta, Caja):
    # ------------------------------------------------------------------ mantenedor de ítems
    def asegurar_conceptos(self, empresa_id: str) -> None:
        """Siembra los ítems de fábrica de la empresa la primera vez (idempotente; no pisa lo que el local ya cambió)."""
        for id_, nombre, grupo, naturaleza, rol, con_cantidad, orden in CONCEPTOS_BASE:
            self.c.execute(
                "INSERT INTO caja_conceptos (empresa_id, id, nombre, grupo, naturaleza, rol, con_cantidad, orden, base) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, true) ON CONFLICT (empresa_id, id) DO NOTHING",
                (empresa_id, id_, nombre, grupo, naturaleza, rol, con_cantidad, orden))

    def conceptos(self, actor: Actor, empresa_id: str, sucursal_id: str, *, incluir_inactivos: bool = False) -> list[dict]:
        actor.exigir("ver_caja", empresa_id, sucursal_id)
        return self._conceptos(empresa_id, incluir_inactivos=incluir_inactivos)

    def _conceptos(self, empresa_id: str, *, incluir_inactivos: bool = False) -> list[dict]:
        self.asegurar_conceptos(empresa_id)
        filas = self.c.execute(
            "SELECT id, nombre, grupo, naturaleza, rol, con_cantidad, orden, activo, base FROM caja_conceptos "
            "WHERE empresa_id = %s" + ("" if incluir_inactivos else " AND activo") + " ORDER BY orden, nombre", (empresa_id,)).fetchall()
        return [{"concepto_id": i, "nombre": n, "grupo": g, "naturaleza": nat, "rol": r, "con_cantidad": cc, "orden": o, "activo": a, "base": b}
                for i, n, g, nat, r, cc, o, a, b in filas]

    def definir_concepto(self, actor: Actor, empresa_id: str, concepto_id: str, nombre: str, *, grupo: str | None = None,
                         naturaleza: str | None = None, rol: str | None = None, con_cantidad: bool | None = None,
                         orden: int | None = None, activo: bool | None = None) -> dict:
        """Crea o cambia un ítem del cierre. Los de fábrica se renombran, se ordenan y se ocultan; su naturaleza y su rol no cambian."""
        actor.exigir("configurar_estructura", empresa_id, None)
        if not isinstance(concepto_id, str) or not _ID_CONCEPTO.match(concepto_id):
            raise DatoInvalido("el identificador del ítem: 2 a 40 letras minúsculas, números o guion bajo")
        nombre = _texto(nombre, "el nombre del ítem", 60, requerido=True)
        with self.c.transaction():
            self.asegurar_conceptos(empresa_id)
            previo = self.c.execute("SELECT base, grupo, naturaleza, rol, con_cantidad, orden, activo FROM caja_conceptos "
                                    "WHERE empresa_id = %s AND id = %s FOR UPDATE", (empresa_id, concepto_id)).fetchone()
            if previo is None:
                grupo = grupo or "otro"
                naturaleza = naturaleza or "informativo"
                if grupo not in GRUPOS or naturaleza not in NATURALEZAS:
                    raise DatoInvalido(f"grupo ({', '.join(GRUPOS)}) y naturaleza ({', '.join(NATURALEZAS)})")
                if rol is not None and rol not in ROLES:
                    raise DatoInvalido("el rol del ítem no existe")
                self.c.execute(
                    "INSERT INTO caja_conceptos (empresa_id, id, nombre, grupo, naturaleza, rol, con_cantidad, orden, activo, base) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, false)",
                    (empresa_id, concepto_id, nombre, grupo, naturaleza, rol, bool(con_cantidad), _entero(orden or 0, "el orden", maximo=1000),
                     True if activo is None else bool(activo)))
                accion = "crear"
            else:
                base = previo[0]
                if base and (grupo not in (None, previo[1]) or naturaleza not in (None, previo[2]) or rol not in (None, previo[3])):
                    raise DatoInvalido("un ítem de fábrica no cambia de grupo, naturaleza ni rol: se renombra, se ordena o se oculta")
                if not base and (grupo and grupo not in GRUPOS or naturaleza and naturaleza not in NATURALEZAS or rol and rol not in ROLES):
                    raise DatoInvalido("grupo, naturaleza o rol inválidos")
                self.c.execute(
                    "UPDATE caja_conceptos SET nombre = %s, grupo = %s, naturaleza = %s, rol = %s, con_cantidad = %s, orden = %s, activo = %s "
                    "WHERE empresa_id = %s AND id = %s",
                    (nombre, grupo or previo[1], naturaleza or previo[2], rol if (rol is not None and not base) else previo[3],
                     previo[4] if con_cantidad is None else bool(con_cantidad),
                     previo[5] if orden is None else _entero(orden, "el orden", maximo=1000),
                     previo[6] if activo is None else bool(activo), empresa_id, concepto_id))
                accion = "cambiar"
            self._auditar(actor, empresa_id, None, f"{accion}_concepto_cierre", "caja_concepto", concepto_id, nombre)
        return next(c for c in self._conceptos(empresa_id, incluir_inactivos=True) if c["concepto_id"] == concepto_id)

    # ------------------------------------------------------------------ escritura del cierre
    def _turno_editable(self, actor: Actor, empresa_id: str, turno_id: str) -> dict:
        """El turno abierto lo edita quien lo abrió (o Administración); uno cerrado, solo Administración. Con el día cerrado nadie."""
        turno = self._turno(actor, empresa_id, turno_id, "cerrar_turno", bloquear=True)
        if turno["abierto_por"] != actor.usuario_id or turno["estado"] != "abierto":
            try:
                actor.exigir("cerrar_turno_ajeno", empresa_id, turno["sucursal_id"])
            except (Denegado, NoEncontrado):
                raise Denegado("solo quien abrió el turno (mientras está abierto) o Administración puede anotar o corregir el cierre") from None
        if self._ultimo_dia(empresa_id, turno["sucursal_id"], date.fromisoformat(turno["fecha_negocio"]))["estado"] == "cerrado":
            raise TransicionInvalida("el día está cerrado: Gerencia debe reabrirlo para corregir")
        return turno

    def _vigente(self, empresa_id: str, turno_id: str, concepto_id: str) -> dict | None:
        fila = self.c.execute(
            "SELECT p.id, p.monto_clp, p.cantidad FROM caja_cierre_partidas p WHERE p.empresa_id = %s AND p.turno_id = %s AND p.concepto_id = %s "
            "AND NOT EXISTS (SELECT 1 FROM caja_cierre_partidas q WHERE q.empresa_id = p.empresa_id AND q.reemplaza_id = p.id) "
            "ORDER BY p.creado_en DESC LIMIT 1", (empresa_id, turno_id, concepto_id)).fetchone()
        return None if fila is None else {"id": fila[0], "monto_clp": int(fila[1]), "cantidad": fila[2]}

    def _anotar(self, actor: Actor, turno: dict, concepto: dict, monto: int, cantidad: int | None, nota: str | None, origen: str) -> dict:
        empresa_id, turno_id = turno["empresa_id"], turno["turno_id"]
        previo = self._vigente(empresa_id, turno_id, concepto["concepto_id"])
        if previo and previo["monto_clp"] == monto and previo["cantidad"] == cantidad:
            return {"concepto_id": concepto["concepto_id"], "partida_id": previo["id"], "sin_cambio": True}
        if previo and (nota is None or len(nota) < MIN_MOTIVO):
            raise DatoInvalido(f"para corregir «{concepto['nombre']}» escribe el motivo (mínimo {MIN_MOTIVO} caracteres)")
        partida_id = lotes.nuevo_id("PAR")
        self.c.execute(
            "INSERT INTO caja_cierre_partidas (empresa_id, id, turno_id, concepto_id, monto_clp, cantidad, origen, nota, creado_por, reemplaza_id) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (empresa_id, partida_id, turno_id, concepto["concepto_id"], monto, cantidad, origen, nota, actor.usuario_id,
             previo["id"] if previo else None))
        self._auditar(actor, empresa_id, turno["sucursal_id"], "corregir_partida_cierre" if previo else "anotar_partida_cierre",
                      "caja_cierre_partida", partida_id, nota or "",
                      datos={"turno_id": turno_id, "concepto": concepto["concepto_id"], "monto_clp": monto, "cantidad": cantidad,
                             "antes": previo and {"monto_clp": previo["monto_clp"], "cantidad": previo["cantidad"]}})
        return {"concepto_id": concepto["concepto_id"], "partida_id": partida_id, "corregida": bool(previo), "sin_cambio": False}

    def registrar_partidas(self, actor: Actor, empresa_id: str, turno_id: str, partidas: list[dict], *, nota: str | None = None,
                           origen: str = "manual") -> dict:
        """Anota o corrige varios montos del cierre de una vez. Cada uno: {concepto_id, monto_clp, cantidad?}. Corregir exige `nota`."""
        if origen not in ("voucher", "manual"):
            raise DatoInvalido("el origen es voucher o manual")
        if not isinstance(partidas, list) or not partidas:
            raise DatoInvalido("falta al menos un monto")
        nota = _texto(nota, "la nota", 500)
        self.asegurar_conceptos(empresa_id)
        vistos: set[str] = set()
        with self.c.transaction():
            turno = self._turno_editable(actor, empresa_id, turno_id)
            turno["empresa_id"] = empresa_id
            resultados = []
            for p in partidas:
                if not isinstance(p, dict) or set(p) - {"concepto_id", "monto_clp", "cantidad"}:
                    raise DatoInvalido("cada monto lleva concepto_id, monto_clp y, si corresponde, cantidad")
                cid = p.get("concepto_id")
                if cid in vistos:
                    raise DatoInvalido("un ítem aparece dos veces en la misma anotación")
                vistos.add(cid)
                fila = self.c.execute("SELECT nombre, con_cantidad, activo FROM caja_conceptos WHERE empresa_id = %s AND id = %s", (empresa_id, cid)).fetchone()
                if fila is None or not fila[2]:
                    raise DatoInvalido(f"el ítem «{cid}» no existe o está oculto")
                cantidad = p.get("cantidad")
                if cantidad is not None:
                    if not fila[1]:
                        raise DatoInvalido(f"«{fila[0]}» no lleva cantidad de operaciones")
                    cantidad = _entero(cantidad, f"la cantidad de «{fila[0]}»", maximo=1_000_000)
                monto = _monto(p.get("monto_clp"), f"el monto de «{fila[0]}»", minimo=0)
                resultados.append(self._anotar(actor, turno, {"concepto_id": cid, "nombre": fila[0]}, monto, cantidad, nota, origen))
        return {"turno_id": turno_id, "partidas": resultados, **{"validaciones": self.estado(actor, empresa_id, turno_id)["validaciones"]}}

    def definir_personas(self, actor: Actor, empresa_id: str, turno_id: str, usuario_ids: list[str]) -> dict:
        """Quiénes trabajaron el turno (las propinas se reparten entre ellos al cierre del mes)."""
        if not isinstance(usuario_ids, list) or len(set(usuario_ids)) != len(usuario_ids) or any(not isinstance(u, str) for u in usuario_ids):
            raise DatoInvalido("la lista de personas: identificadores sin repetir")
        with self.c.transaction():
            turno = self._turno_editable(actor, empresa_id, turno_id)
            for u in usuario_ids:
                if self.c.execute("SELECT 1 FROM usuarios WHERE id = %s AND empresa_id = %s", (u, empresa_id)).fetchone() is None:
                    raise DatoInvalido("una de las personas no existe")
            antes = sorted(u for (u,) in self.c.execute("SELECT usuario_id FROM caja_turno_personas WHERE empresa_id = %s AND turno_id = %s",
                                                        (empresa_id, turno_id)).fetchall())
            self.c.execute("DELETE FROM caja_turno_personas WHERE empresa_id = %s AND turno_id = %s", (empresa_id, turno_id))
            for u in usuario_ids:
                self.c.execute("INSERT INTO caja_turno_personas (empresa_id, turno_id, usuario_id, registrado_por) VALUES (%s, %s, %s, %s)",
                               (empresa_id, turno_id, u, actor.usuario_id))
            if antes != sorted(usuario_ids):
                self._auditar(actor, empresa_id, turno["sucursal_id"], "definir_personas_turno", "caja_turno", turno_id,
                              datos={"antes": antes, "despues": sorted(usuario_ids)})
        return {"turno_id": turno_id, "personas": sorted(usuario_ids)}

    def personal(self, actor: Actor, empresa_id: str, sucursal_id: str) -> list[dict]:
        """Personas que pueden haber trabajado un turno de la sucursal (con membresía en ella o en toda la empresa)."""
        actor.exigir("ver_caja", empresa_id, sucursal_id)
        filas = self.c.execute(
            "SELECT DISTINCT u.id, u.nombre FROM usuarios u JOIN membresias m ON m.usuario_id = u.id AND m.empresa_id = u.empresa_id "
            "WHERE u.empresa_id = %s AND (m.sucursal_id = %s OR m.sucursal_id IS NULL) ORDER BY u.nombre", (empresa_id, sucursal_id)).fetchall()
        return [{"usuario_id": i, "nombre": n} for i, n in filas]

    # ------------------------------------------------------------------ evidencia
    def subir_evidencia(self, actor: Actor, empresa_id: str, turno_id: str, tipo: str, nombre: str, mime: str, contenido: bytes,
                        nota: str | None = None) -> dict:
        """Guarda el voucher (foto o PDF) tal como llegó. No se recorta, no se tacha, no se modifica."""
        if tipo not in TIPOS_EVIDENCIA:
            raise DatoInvalido(f"tipo de evidencia: {', '.join(TIPOS_EVIDENCIA)}")
        if mime not in MIMES:
            raise DatoInvalido("la evidencia es una foto (JPG, PNG, WEBP) o un PDF")
        if not contenido or len(contenido) > MAXIMO_EVIDENCIA:
            raise DatoInvalido("el archivo está vacío o pesa más de 10 MB")
        if not any(contenido.startswith(f) for f in MIMES[mime]):
            raise DatoInvalido("el contenido del archivo no corresponde a su tipo")
        nombre = _texto(nombre, "el nombre del archivo", 200, requerido=True)
        nota = _texto(nota, "la nota", 500)
        with self.c.transaction():
            turno = self._turno_editable(actor, empresa_id, turno_id)
            evidencia_id = lotes.nuevo_id("EVI")
            huella = hashlib.sha256(contenido).hexdigest()
            self.c.execute(
                "INSERT INTO caja_evidencias (empresa_id, id, turno_id, tipo, nombre, mime, tamano, sha256, contenido, nota, subido_por) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (empresa_id, evidencia_id, turno_id, tipo, nombre, mime, len(contenido), huella, contenido, nota, actor.usuario_id))
            self._auditar(actor, empresa_id, turno["sucursal_id"], "subir_evidencia_cierre", "caja_evidencia", evidencia_id, nota or "",
                          datos={"turno_id": turno_id, "tipo": tipo, "sha256": huella, "tamano": len(contenido)})
        return {"evidencia_id": evidencia_id, "sha256": huella, "tamano": len(contenido)}

    def leer_voucher(self, actor: Actor, empresa_id: str, turno_id: str, nombre: str, mime: str, contenido: bytes, *, proveedor=None) -> dict:
        """Guarda el voucher tal cual y lo lee con el proveedor de visión. Devuelve montos SUGERIDOS: nada entra al cierre hasta que la persona confirma.
        Si la lectura está apagada o falla, la foto queda guardada igual y se avisa para digitar a mano."""
        evidencia = self.subir_evidencia(actor, empresa_id, turno_id, "voucher_resumen", nombre, mime, contenido, "enviada para lectura automática")
        resultado = {"evidencia_id": evidencia["evidencia_id"], "sha256": evidencia["sha256"], "leido": False, "partidas": [], "avisos": []}
        try:
            proveedor = proveedor or vision.proveedor_configurado()
        except vision.VisionNoConfigurada as error:
            proveedor, resultado["avisos"] = None, [str(error)]
        if proveedor is None:
            resultado["avisos"].append("La lectura automática del voucher no está activa: la foto quedó guardada; anota los montos a mano.")
            return resultado
        try:
            lectura = lectura_voucher.leer(proveedor, contenido, mime)
        except (vision.VisionFallida, vision.VisionNoConfigurada) as error:
            resultado["avisos"].append(f"No pude leer el voucher ({error}). La foto quedó guardada; anota los montos a mano.")
            return resultado
        if lectura["tipo"] != "cierre_terminal" or lectura["compras"]["total"]["monto_clp"] is None:
            resultado["avisos"].append("Esta imagen no parece el voucher de cierre de terminal de Getnet (no encontré el total de ventas). La foto quedó guardada.")
            return resultado
        with self.c.transaction():
            lectura_id = lotes.nuevo_id("LEC")
            self.c.execute(
                "INSERT INTO caja_voucher_lecturas (empresa_id, id, turno_id, evidencia_id, proveedor, modelo, resultado, creado_por) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (empresa_id, lectura_id, turno_id, evidencia["evidencia_id"], getattr(proveedor, "nombre", "?"),
                 getattr(proveedor, "modelo_usado", None) or getattr(proveedor, "modelo", None), Json(lectura), actor.usuario_id))
            turno = self._turno(actor, empresa_id, turno_id, "ver_caja")
            self._auditar(actor, empresa_id, turno["sucursal_id"], "leer_voucher_cierre", "caja_voucher_lectura", lectura_id,
                          datos={"turno_id": turno_id, "evidencia_id": evidencia["evidencia_id"], "proveedor": getattr(proveedor, "nombre", "?")})
        if lectura["coherencia"]["cuadra"] is False:
            resultado["avisos"].append(f"Ojo: en el voucher las partes suman {_pesos(lectura['coherencia']['suma_partes_clp'])} y el total dice "
                                       f"{_pesos(lectura['coherencia']['total_leido_clp'])}. Revisa la foto: puede ser una lectura errónea o un error del voucher.")
        if lectura.get("relectura"):
            resultado["avisos"].append("La primera lectura no cuadraba (las partes no sumaban el total), así que volví a mirar los dígitos y ahora cuadra. "
                                       "Compara igual los montos con el papel antes de confirmar.")
        resultado.update(leido=True, lectura_id=lectura_id, lectura=lectura, partidas=lectura_voucher.partidas_sugeridas(lectura, self._conceptos(empresa_id)))
        return resultado

    def _lectura_vigente(self, empresa_id: str, turno_id: str) -> dict | None:
        fila = self.c.execute("SELECT id, evidencia_id, proveedor, modelo, resultado, creado_en FROM caja_voucher_lecturas WHERE empresa_id = %s AND turno_id = %s "
                              "ORDER BY creado_en DESC LIMIT 1", (empresa_id, turno_id)).fetchone()
        return None if fila is None else {"lectura_id": fila[0], "evidencia_id": fila[1], "proveedor": fila[2], "modelo": fila[3], "resultado": fila[4], "en": _iso(fila[5])}

    def _tarjeta_en_ventana(self, empresa_id: str, sucursal_id: str, desde: str, hasta: str) -> dict:
        """Lo cobrado con tarjeta entre el cierre anterior de la terminal y el actual: el voucher no cierra a medianoche, el sistema se compara en SU ventana."""
        monto, cantidad = self.c.execute(
            "SELECT COALESCE(sum(monto_clp), 0), count(*) FILTER (WHERE tipo = 'cobro') FROM caja_movimientos WHERE empresa_id = %s AND sucursal_id = %s "
            "AND medio = 'tarjeta' AND tipo IN ('cobro', 'reversa_cobro') AND creado_en > %s AND creado_en <= %s",
            (empresa_id, sucursal_id, datetime.fromisoformat(desde), datetime.fromisoformat(hasta))).fetchone()
        return {"desde": desde, "hasta": hasta, "sistema_clp": int(monto), "sistema_cantidad": int(cantidad)}

    def evidencia(self, actor: Actor, empresa_id: str, turno_id: str, evidencia_id: str) -> dict:
        turno = self._turno(actor, empresa_id, turno_id, "ver_caja")
        fila = self.c.execute("SELECT nombre, mime, contenido, sha256 FROM caja_evidencias WHERE empresa_id = %s AND turno_id = %s AND id = %s",
                              (empresa_id, turno_id, evidencia_id)).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        self._auditar(actor, empresa_id, turno["sucursal_id"], "ver_evidencia_cierre", "caja_evidencia", evidencia_id)
        return {"nombre": fila[0], "mime": fila[1], "contenido": bytes(fila[2]), "sha256": fila[3]}

    # ------------------------------------------------------------------ lectura estructurada del cierre
    def _conteo_tarjeta(self, empresa_id: str, turno: dict) -> int:
        (n,) = self.c.execute(
            f"SELECT count(*) FROM caja_movimientos m WHERE {self._FILTRO_TURNO} AND m.tipo = 'cobro' AND m.medio = 'tarjeta'",
            self._parametros_turno(empresa_id, turno)).fetchone()
        return int(n)

    def estado(self, actor: Actor, empresa_id: str, turno_id: str) -> dict:
        """El cierre del turno ordenado por bloques, con lo que el sistema ya sabe y lo anotado (voucher, propinas, Fundación)."""
        turno = self._turno(actor, empresa_id, turno_id, "ver_caja")
        self.asegurar_conceptos(empresa_id)
        totales = self.totales(empresa_id, turno)
        conceptos = {c["concepto_id"]: c for c in self._conceptos(empresa_id)}
        vigentes = {}
        for cid, partida_id, monto, cantidad, origen, nota, por, en, reemplaza in self.c.execute(
                "SELECT p.concepto_id, p.id, p.monto_clp, p.cantidad, p.origen, p.nota, p.creado_por, p.creado_en, p.reemplaza_id "
                "FROM caja_cierre_partidas p WHERE p.empresa_id = %s AND p.turno_id = %s AND NOT EXISTS "
                "(SELECT 1 FROM caja_cierre_partidas q WHERE q.empresa_id = p.empresa_id AND q.reemplaza_id = p.id) ORDER BY p.creado_en",
                (empresa_id, turno_id)).fetchall():
            vigentes[cid] = {"partida_id": partida_id, "monto_clp": int(monto), "cantidad": cantidad, "origen": origen, "nota": nota,
                             "anotado_por": por, "anotado_en": _iso(en), "corregida": reemplaza is not None}
        correcciones = int(self.c.execute("SELECT count(*) FROM caja_cierre_partidas WHERE empresa_id = %s AND turno_id = %s AND reemplaza_id IS NOT NULL",
                                          (empresa_id, turno_id)).fetchone()[0])

        def valor(rol: str) -> int | None:
            vs = [vigentes[c["concepto_id"]]["monto_clp"] for c in conceptos.values() if c["rol"] == rol and c["concepto_id"] in vigentes]
            return sum(vs) if vs else None

        def total_cantidad(rol: str) -> int | None:
            vs = [vigentes[c["concepto_id"]]["cantidad"] for c in conceptos.values()
                  if c["rol"] == rol and c["concepto_id"] in vigentes and vigentes[c["concepto_id"]]["cantidad"] is not None]
            return sum(vs) if vs else None

        cerrado = turno["estado"] == "cerrado"
        cuadratura = turno.get("cuadratura") or {}
        retiro_cierre = int((cuadratura.get("retiro_al_cierre_clp") if isinstance(cuadratura, dict) else 0) or 0)
        esperado = turno["efectivo_esperado_clp"] if cerrado else totales["efectivo_esperado_clp"]
        efectivo = {
            "fondo_inicial_clp": turno["fondo_inicial_clp"],
            "ventas_efectivo_clp": totales["por_medio_clp"]["efectivo"],
            "ingresos_clp": totales["ingresos_clp"], "egresos_clp": totales["egresos_clp"], "retiros_clp": totales["retiros_clp"],
            "esperado_clp": esperado,
            "contado_clp": turno["efectivo_contado_clp"], "diferencia_clp": turno["diferencia_clp"],
            "retiro_al_cierre_clp": retiro_cierre if cerrado else None,
            "queda_para_manana_clp": turno["entrega_siguiente_clp"],
            "recibido_de_turno_id": turno["recibido_de_turno_id"], "diferencia_recepcion_clp": turno["diferencia_recepcion_clp"],
        }
        componentes = [{"concepto_id": c["concepto_id"], "nombre": c["nombre"], **(vigentes.get(c["concepto_id"]) or {"monto_clp": None, "cantidad": None})}
                       for c in conceptos.values() if c["rol"] == "componente_tarjeta"]
        suma_componentes = sum(c["monto_clp"] for c in componentes if c["monto_clp"] is not None) if any(c["monto_clp"] is not None for c in componentes) else None
        total_voucher = valor("total_tarjeta")
        sistema_tarjeta = totales["por_medio_clp"]["tarjeta"]
        propina_t, propina_e = valor("propina_tarjeta"), valor("propina_efectivo")
        fuera_pos = valor("fundacion") or 0                     # lo anotado a mano: ventas de terceros que no pasaron por el POS
        terceros_pos = self.terceros_del_turno(empresa_id, turno)   # lo que el POS ya sabe por titular de cada producto
        en_pos = sum(t["monto_clp"] for t in terceros_pos)
        fundacion = en_pos + fuera_pos
        personas = [{"usuario_id": i, "nombre": n} for i, n in self.c.execute(
            "SELECT u.id, u.nombre FROM caja_turno_personas p JOIN usuarios u ON u.id = p.usuario_id WHERE p.empresa_id = %s AND p.turno_id = %s "
            "ORDER BY u.nombre", (empresa_id, turno_id)).fetchall()]
        tarjeta = {
            "sistema_clp": sistema_tarjeta, "sistema_cantidad": self._conteo_tarjeta(empresa_id, turno),
            "voucher": {"componentes": componentes, "suma_componentes_clp": suma_componentes, "total_declarado_clp": total_voucher,
                        "cantidad": total_cantidad("total_tarjeta") if total_cantidad("total_tarjeta") is not None else total_cantidad("componente_tarjeta"),
                        "anulaciones_clp": valor("anulaciones"), "vueltos_clp": valor("vueltos")},
        }
        transferencia = {"sistema_clp": totales["por_medio_clp"]["transferencia"],
                         "declarado_clp": (cuadratura.get("transferencia") or {}).get("declarado_clp") if isinstance(cuadratura, dict) and cerrado else None}
        propinas = {"tarjeta_clp": propina_t, "efectivo_clp": propina_e, "total_clp": (propina_t or 0) + (propina_e or 0)}
        lectura = self._lectura_vigente(empresa_id, turno_id)
        ventana = None
        if lectura:
            tarjeta["voucher"]["lectura"] = lectura
            r = lectura["resultado"]
            if r.get("fecha_cierre") and r.get("cierre_anterior"):
                ventana = {**self._tarjeta_en_ventana(empresa_id, turno["sucursal_id"], r["cierre_anterior"], r["fecha_cierre"]),
                           "voucher_clp": r["compras"]["total"]["monto_clp"], "voucher_cantidad": r["compras"]["total"]["cantidad"]}
                tarjeta["ventana"] = ventana
        validaciones = self._validar(turno, efectivo, tarjeta, propinas, personas, fundacion, ventana)
        total_sistema = totales["total_ventas_clp"]
        planilla = {  # lo mismo que la planilla en papel, calculado
            "inicio_caja_conteo_clp": turno["efectivo_contado_clp"], "efectivo_clp": efectivo["ventas_efectivo_clp"],
            "getnet_clp": total_voucher if total_voucher is not None else sistema_tarjeta, "transferencia_clp": transferencia["sistema_clp"],
            "fundacion_clp": fundacion, "deposito_clp": retiro_cierre if cerrado else None, "propinas_clp": propinas["total_clp"],
            "terceros_en_pos_clp": en_pos, "terceros_fuera_pos_clp": fuera_pos,
        }
        # Lo vendido de terceros en el POS ya está dentro de efectivo, tarjeta y transferencias; solo lo anotado aparte se suma.
        planilla["venta_segun_caja_clp"] = planilla["efectivo_clp"] + planilla["getnet_clp"] + planilla["transferencia_clp"] + fuera_pos
        planilla["venta_propia_clp"] = planilla["venta_segun_caja_clp"] - fundacion
        planilla["total_clp"] = planilla["venta_segun_caja_clp"] + (planilla["inicio_caja_conteo_clp"] or 0)
        return {
            "turno": {k: turno[k] for k in ("turno_id", "sucursal_id", "caja", "estado", "fecha_negocio", "abierto_por", "abierto_en", "cerrado_por", "cerrado_en")},
            "efectivo": efectivo, "tarjeta": tarjeta, "transferencia": transferencia,
            "terceros": [{"titular_id": t["titular_id"], "nombre": f"{t['nombre']} (en el POS)", "monto_clp": t["monto_clp"], "por_medio_clp": t["por_medio_clp"],
                          "unidades": t["unidades"]} for t in terceros_pos]
            + [{"concepto_id": c["concepto_id"], "nombre": c["nombre"], **(vigentes.get(c["concepto_id"]) or {"monto_clp": None, "cantidad": None})}
               for c in conceptos.values() if c["naturaleza"] == "venta_tercero"],
            "propinas": propinas, "personas": personas,
            "total_ventas_sistema_clp": total_sistema,
            "planilla": planilla, "validaciones": validaciones,
            "conceptos": list(conceptos.values()), "partidas": vigentes, "correcciones": correcciones,
            "evidencias": [{"evidencia_id": i, "tipo": t, "nombre": n, "mime": m, "tamano": s, "sha256": h, "nota": no, "subido_por": por, "en": _iso(en)}
                           for i, t, n, m, s, h, no, por, en in self.c.execute(
                               "SELECT id, tipo, nombre, mime, tamano, sha256, nota, subido_por, creado_en FROM caja_evidencias "
                               "WHERE empresa_id = %s AND turno_id = %s ORDER BY creado_en", (empresa_id, turno_id)).fetchall()],
        }

    def _validar(self, turno: dict, efectivo: dict, tarjeta: dict, propinas: dict, personas: list, fundacion: int | None, ventana: dict | None = None) -> list[dict]:
        """Las verificaciones que hoy hace la cajera con calculadora, hechas por el sistema."""
        out: list[dict] = []

        def v(codigo: str, nivel: str, texto: str):
            out.append({"codigo": codigo, "nivel": nivel, "texto": texto})

        vc = tarjeta["voucher"]
        if vc["suma_componentes_clp"] is not None and vc["total_declarado_clp"] is not None:
            d = vc["total_declarado_clp"] - vc["suma_componentes_clp"]
            if d:
                v("voucher_suma", "error", f"Las partes del voucher (crédito, débito y prepago) suman {_pesos(vc['suma_componentes_clp'])} y el total dice "
                  f"{_pesos(vc['total_declarado_clp'])}: diferencia de {_pesos(abs(d))}. Revisa si se leyó mal algún monto.")
            else:
                v("voucher_suma", "ok", "El voucher cuadra consigo mismo: las partes suman su total.")
        total_ref = vc["total_declarado_clp"] if vc["total_declarado_clp"] is not None else vc["suma_componentes_clp"]
        if ventana is not None and ventana["voucher_clp"] is not None:
            # El voucher informa su período (cierre anterior -> cierre actual): se compara contra lo que el sistema cobró en ESE lapso, no contra el turno.
            desde, hasta = _hora(ventana["desde"]), _hora(ventana["hasta"])
            d = ventana["voucher_clp"] - ventana["sistema_clp"]
            if d == 0:
                v("voucher_ventana", "ok", f"Del {desde} al {hasta} (lo que cubre el voucher) el sistema registró lo mismo que Getnet: {_pesos(ventana['sistema_clp'])}.")
            else:
                pista = " La diferencia es igual a las propinas: es probable que el total del voucher las incluya." if propinas["tarjeta_clp"] and abs(d) == propinas["tarjeta_clp"] else ""
                v("voucher_ventana", "error", f"Del {desde} al {hasta} (lo que cubre el voucher) Getnet informa {_pesos(ventana['voucher_clp'])} y el sistema registró "
                  f"{_pesos(ventana['sistema_clp'])}: diferencia de {_pesos(abs(d))}.{pista}")
            if ventana["voucher_cantidad"] is not None and ventana["voucher_cantidad"] != ventana["sistema_cantidad"]:
                v("voucher_cantidad", "aviso", f"En ese período el voucher informa {ventana['voucher_cantidad']} operaciones y el sistema {ventana['sistema_cantidad']}.")
            if total_ref is None:
                v("voucher_sin_confirmar", "aviso", "Leí el voucher pero falta confirmar y guardar los montos en el cierre.")
        elif total_ref is None:
            if tarjeta["sistema_clp"]:
                v("voucher_falta", "aviso", f"Hay {_pesos(tarjeta['sistema_clp'])} cobrados con tarjeta y falta anotar el voucher de Getnet.")
        else:
            d = total_ref - tarjeta["sistema_clp"]
            if d == 0:
                v("voucher_vs_sistema", "ok", f"El voucher coincide con lo cobrado con tarjeta en el sistema ({_pesos(total_ref)}).")
            else:
                pista = ""
                if propinas["tarjeta_clp"] and abs(d) == propinas["tarjeta_clp"]:
                    pista = " La diferencia es igual a las propinas: es probable que el total del voucher las incluya."
                v("voucher_vs_sistema", "error", f"El voucher informa {_pesos(total_ref)} y el sistema registró {_pesos(tarjeta['sistema_clp'])} con tarjeta "
                  f"(diferencia de {_pesos(abs(d))}).{pista}")
            if vc["cantidad"] is not None and vc["cantidad"] != tarjeta["sistema_cantidad"]:
                v("voucher_cantidad", "aviso", f"El voucher informa {vc['cantidad']} operaciones y el sistema {tarjeta['sistema_cantidad']}.")
        if efectivo["diferencia_clp"]:
            v("efectivo_diferencia", "aviso", f"El efectivo contado difiere del esperado en {_pesos(abs(efectivo['diferencia_clp']))} "
              f"({'sobra' if efectivo['diferencia_clp'] > 0 else 'falta'}).")
        if efectivo["diferencia_recepcion_clp"]:
            v("apertura_vs_entrega", "aviso", f"El fondo con que se abrió difiere en {_pesos(abs(efectivo['diferencia_recepcion_clp']))} de lo que dejó el turno anterior.")
        if propinas["total_clp"] and not personas:
            v("propinas_sin_personas", "aviso", "Hay propinas y no se indicó quiénes trabajaron el turno: no se podrán repartir.")
        if fundacion:
            v("fundacion_aparte", "ok", f"{_pesos(fundacion)} son de terceros (Fundación): se rinden aparte y no son venta de Fadwa.")
        return out

    # ------------------------------------------------------------------ propinas del mes
    def propinas_mes(self, actor: Actor, empresa_id: str, sucursal_id: str, mes: str) -> dict:
        """Propinas del mes: lo contado por turno se reparte entre las personas de ese turno (partes iguales; el resto de pesos, de a uno,
        a las primeras por orden alfabético, para que la suma cuadre exacta). Reparto mensual, sin pagar nada por sí solo."""
        actor.exigir("ver_caja", empresa_id, sucursal_id)
        if not isinstance(mes, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", mes):
            raise DatoInvalido("el mes se indica como AAAA-MM")
        self.asegurar_conceptos(empresa_id)
        desde = date.fromisoformat(mes + "-01")
        hasta = date(desde.year + (desde.month == 12), desde.month % 12 + 1, 1)
        turnos = self.c.execute(
            "SELECT t.id, t.fecha_negocio, t.abierto_por FROM caja_turnos t WHERE t.empresa_id = %s AND t.sucursal_id = %s "
            "AND t.fecha_negocio >= %s AND t.fecha_negocio < %s ORDER BY t.fecha_negocio, t.abierto_en", (empresa_id, sucursal_id, desde, hasta)).fetchall()
        por_persona: dict[str, dict] = {}
        detalle, sin_asignar, total = [], 0, 0
        for turno_id, fecha, _ in turnos:
            pool = {rol: 0 for rol in ("propina_tarjeta", "propina_efectivo")}
            for rol, monto in self.c.execute(
                    "SELECT c.rol, p.monto_clp FROM caja_cierre_partidas p JOIN caja_conceptos c ON c.empresa_id = p.empresa_id AND c.id = p.concepto_id "
                    "WHERE p.empresa_id = %s AND p.turno_id = %s AND c.rol IN ('propina_tarjeta', 'propina_efectivo') AND NOT EXISTS "
                    "(SELECT 1 FROM caja_cierre_partidas q WHERE q.empresa_id = p.empresa_id AND q.reemplaza_id = p.id)", (empresa_id, turno_id)).fetchall():
                pool[rol] += int(monto)
            monto = sum(pool.values())
            if not monto:
                continue
            personas = self.c.execute(
                "SELECT u.id, u.nombre FROM caja_turno_personas p JOIN usuarios u ON u.id = p.usuario_id WHERE p.empresa_id = %s AND p.turno_id = %s "
                "ORDER BY u.nombre, u.id", (empresa_id, turno_id)).fetchall()
            total += monto
            reparto = []
            if not personas:
                sin_asignar += monto
            else:
                base, resto = divmod(monto, len(personas))
                for i, (uid, nombre) in enumerate(personas):
                    parte = base + (1 if i < resto else 0)
                    reparto.append({"usuario_id": uid, "nombre": nombre, "monto_clp": parte})
                    acc = por_persona.setdefault(uid, {"usuario_id": uid, "nombre": nombre, "total_clp": 0, "turnos": 0})
                    acc["total_clp"] += parte
                    acc["turnos"] += 1
            detalle.append({"turno_id": turno_id, "fecha_negocio": _iso(fecha), "tarjeta_clp": pool["propina_tarjeta"], "efectivo_clp": pool["propina_efectivo"],
                            "total_clp": monto, "reparto": reparto})
        return {"mes": mes, "sucursal_id": sucursal_id, "total_clp": total, "sin_asignar_clp": sin_asignar,
                "personas": sorted(por_persona.values(), key=lambda x: x["nombre"]), "turnos": detalle}

    # ------------------------------------------------------------------ plantillas de impresión
    def plantilla(self, actor: Actor, empresa_id: str, tipo: str, sucursal_id: str) -> dict:
        actor.exigir("ver_caja", empresa_id, sucursal_id)
        return self._plantilla(empresa_id, tipo)

    def _plantilla(self, empresa_id: str, tipo: str) -> dict:
        if tipo not in TIPOS_PLANTILLA:
            raise DatoInvalido(f"el documento es {', '.join(TIPOS_PLANTILLA)}")
        fila = self.c.execute("SELECT config FROM documento_plantillas WHERE empresa_id = %s AND tipo = %s", (empresa_id, tipo)).fetchone()
        base = {**PLANTILLA_BASE, "secciones": dict(PLANTILLA_BASE["secciones"]), "etiquetas": {}}
        if fila:
            guardada = fila[0]
            base.update({k: guardada[k] for k in ("papel", "copias", "encabezado", "pie", "etiquetas") if k in guardada})
            base["secciones"].update(guardada.get("secciones") or {})
        return {"tipo": tipo, **base}

    def definir_plantilla(self, actor: Actor, empresa_id: str, tipo: str, config: dict) -> dict:
        """Papel, copias, textos de encabezado y pie, qué secciones lleva y cómo se llama cada campo. Gerencia y Administración."""
        actor.exigir("configurar_estructura", empresa_id, None)
        if tipo not in TIPOS_PLANTILLA:
            raise DatoInvalido(f"el documento es {', '.join(TIPOS_PLANTILLA)}")
        if not isinstance(config, dict) or set(config) - {"papel", "copias", "encabezado", "pie", "secciones", "etiquetas"}:
            raise DatoInvalido("la plantilla lleva papel, copias, encabezado, pie, secciones y etiquetas")
        actual = self._plantilla(empresa_id, tipo)
        nueva = {k: actual[k] for k in ("papel", "copias", "encabezado", "pie", "secciones", "etiquetas")}
        if "papel" in config:
            if config["papel"] not in PAPELES:
                raise DatoInvalido(f"el papel es {', '.join(PAPELES)}")
            nueva["papel"] = config["papel"]
        if "copias" in config:
            nueva["copias"] = _entero(config["copias"], "las copias", minimo=1, maximo=5)
        for k in ("encabezado", "pie"):
            if k in config:
                lineas = config[k]
                if not isinstance(lineas, list) or len(lineas) > 6 or any(not isinstance(x, str) or len(x) > 80 for x in lineas):
                    raise DatoInvalido(f"{k}: hasta 6 líneas de 80 caracteres")
                nueva[k] = [x.strip() for x in lineas if x.strip()]
        if "secciones" in config:
            s = config["secciones"]
            if not isinstance(s, dict) or set(s) - set(SECCIONES) or any(not isinstance(x, bool) for x in s.values()):
                raise DatoInvalido(f"secciones: {', '.join(SECCIONES)} con verdadero o falso")
            nueva["secciones"] = {**nueva["secciones"], **s}
        if "etiquetas" in config:
            e = config["etiquetas"]
            if (not isinstance(e, dict) or len(e) > 60 or any(not isinstance(k, str) or not re.fullmatch(r"[a-z0-9_.]{1,60}", k)
                                                              or not isinstance(x, str) or not 1 <= len(x.strip()) <= 40 for k, x in e.items())):
                raise DatoInvalido("etiquetas: hasta 60, con clave en minúsculas y texto de hasta 40 caracteres")
            nueva["etiquetas"] = {k: x.strip() for k, x in e.items()}
        with self.c.transaction():
            self.c.execute(
                "INSERT INTO documento_plantillas (empresa_id, tipo, config, actualizado_por) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (empresa_id, tipo) DO UPDATE SET config = EXCLUDED.config, actualizado_por = EXCLUDED.actualizado_por, "
                "actualizado_en = clock_timestamp()",
                (empresa_id, tipo, Json(nueva), actor.usuario_id))
            self._auditar(actor, empresa_id, None, "definir_plantilla_documento", "documento_plantilla", tipo, datos={"antes": actual, "despues": nueva})
        return self._plantilla(empresa_id, tipo)
