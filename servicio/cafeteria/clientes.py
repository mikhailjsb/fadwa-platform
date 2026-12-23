"""Identificación unificada de clientes, Club Fadwa y vínculo a cuentas operativas.

Une los silos existentes (socios Club, crédito empresas, contacto web) en la ficha
`clientes` sin romper `cuentas.socio_fidelizacion_id` ni `cuentas.cliente_id` (crédito).
"""
from __future__ import annotations

import re

from ..core.permisos import Actor, NoEncontrado
from .. import fidelizacion as fid_reglas
from .fidelizacion_match import socio_id_por_telefono, variantes_identificador_telefono
from .operacion import Nucleo, TransicionInvalida, _id
from .telefono_cl import es_telefono_cl, normalizar_telefono_cl


def _norm_correo(valor: str | None) -> str | None:
    if valor is None:
        return None
    t = valor.strip().lower()
    return t or None


def _norm_rut(valor: str | None) -> str | None:
    if valor is None:
        return None
    t = re.sub(r"[^0-9kK]", "", valor.strip()).upper()
    return t or None


def _parece_rut(consulta: str) -> bool:
    limpio = re.sub(r"[^0-9kK]", "", consulta)
    return 7 <= len(limpio) <= 9


class Clientes(Nucleo):
    """Alta, búsqueda y vínculo de clientes unificados + inscripción Club Fadwa."""

    def _exigir_identificar(self, actor: Actor, empresa_id: str, sucursal_id: str | None = None) -> None:
        """Caja opera por sucursal: si no se pasa sucursal, basta con tener el permiso en alguna del empresa."""
        from ..core.permisos import PERMISOS, Denegado, NoEncontrado
        aplicables = actor._aplicables(empresa_id, sucursal_id)
        if not aplicables:
            # Alta/búsqueda globales: acepta membresía de cualquier sucursal de la empresa.
            aplicables = [m for m in actor.membresias if m.empresa_id == empresa_id]
        if not aplicables:
            raise NoEncontrado("recurso no encontrado")
        if any(
            "identificar_cliente" in PERMISOS.get(m.rol, ())
            or "operar_fidelizacion" in PERMISOS.get(m.rol, ())
            or "ver_caja" in PERMISOS.get(m.rol, ())
            or "ver_fidelizacion" in PERMISOS.get(m.rol, ())
            for m in aplicables
        ):
            return
        raise Denegado("el rol no permite 'identificar_cliente'")

    def _exigir_alta(self, actor: Actor, empresa_id: str, sucursal_id: str | None = None) -> None:
        """Alta rápida: caja con membresía de sucursal puede inscribir aunque la ruta sea de empresa."""
        from ..core.permisos import PERMISOS, Denegado, NoEncontrado
        aplicables = actor._aplicables(empresa_id, sucursal_id) or [
            m for m in actor.membresias if m.empresa_id == empresa_id
        ]
        if not aplicables:
            raise NoEncontrado("recurso no encontrado")
        if any(
            "identificar_cliente" in PERMISOS.get(m.rol, ())
            or "operar_fidelizacion" in PERMISOS.get(m.rol, ())
            for m in aplicables
        ):
            return
        raise Denegado("el rol no permite 'identificar_cliente'")

    def _ficha(self, empresa_id: str, cliente_id: str) -> dict:
        fila = self.c.execute(
            "SELECT id, nombre, telefono_e164, correo, rut, notas_preferencias, creado_en, actualizado_en "
            "FROM clientes WHERE empresa_id = %s AND id = %s",
            (empresa_id, cliente_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        base = {
            "cliente_id": fila[0],
            "nombre": fila[1],
            "telefono_e164": fila[2],
            "correo": fila[3],
            "rut": fila[4],
            "notas_preferencias": fila[5],
            "creado_en": fila[6].isoformat() if fila[6] else None,
            "actualizado_en": fila[7].isoformat() if fila[7] else None,
        }
        socio = self.c.execute(
            "SELECT id, identificador, nombre, nivel, saldo_puntos, opt_out_campanas "
            "FROM fidelizacion_socios WHERE empresa_id = %s AND cliente_id = %s "
            "ORDER BY creado_en DESC LIMIT 1",
            (empresa_id, cliente_id),
        ).fetchone()
        if socio is None and fila[2]:
            sid = socio_id_por_telefono(self.c, empresa_id, fila[2])
            if sid:
                socio = self.c.execute(
                    "SELECT id, identificador, nombre, nivel, saldo_puntos, opt_out_campanas "
                    "FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
                    (empresa_id, sid),
                ).fetchone()
        base["club"] = None
        if socio is not None:
            base["club"] = {
                "socio_id": socio[0],
                "identificador": socio[1],
                "nombre": socio[2],
                "nivel": socio[3],
                "saldo_puntos": int(socio[4] or 0),
                "opt_out_campanas": bool(socio[5]),
            }
        rut_cli = fila[4]
        if rut_cli:
            credito = self.c.execute(
                "SELECT id, rut, razon_social, tipo, credito_autorizado FROM clientes_credito "
                "WHERE empresa_id = %s AND ("
                "  cliente_unificado_id = %s OR lower(rut) = lower(%s)"
                ") ORDER BY razon_social LIMIT 1",
                (empresa_id, cliente_id, rut_cli),
            ).fetchone()
        else:
            credito = self.c.execute(
                "SELECT id, rut, razon_social, tipo, credito_autorizado FROM clientes_credito "
                "WHERE empresa_id = %s AND cliente_unificado_id = %s "
                "ORDER BY razon_social LIMIT 1",
                (empresa_id, cliente_id),
            ).fetchone()
        base["credito"] = None
        if credito is not None:
            cargos = self.c.execute(
                "SELECT COALESCE(sum(g.monto_clp), 0) FROM guias g "
                "WHERE g.empresa_id = %s AND g.cliente_id = %s",
                (empresa_id, credito[0]),
            ).fetchone()
            abonado = self.c.execute(
                "SELECT COALESCE(sum(a.monto_clp), 0) FROM abonos_credito a "
                "JOIN facturas_mensuales f ON f.empresa_id = a.empresa_id AND f.id = a.factura_id "
                "WHERE f.empresa_id = %s AND f.cliente_id = %s AND f.estado <> 'anulada'",
                (empresa_id, credito[0]),
            ).fetchone()
            base["credito"] = {
                "cliente_credito_id": credito[0],
                "rut": credito[1],
                "nombre": credito[2],
                "tipo": credito[3],
                "autorizado": bool(credito[4]),
                "saldo_pendiente_clp": int(cargos[0] or 0) - int(abonado[0] or 0),
            }
        socio_id = base["club"]["socio_id"] if base["club"] else None
        if socio_id:
            stats = self.c.execute(
                """
                SELECT
                  COUNT(*) FILTER (WHERE estado = 'liquidada'),
                  COALESCE(SUM(pagado_clp) FILTER (WHERE estado = 'liquidada'), 0)
                FROM cuentas c
                WHERE c.empresa_id = %s
                  AND (c.cliente_unificado_id = %s OR c.socio_fidelizacion_id = %s)
                """,
                (empresa_id, cliente_id, socio_id),
            ).fetchone()
            canal = self.c.execute(
                """
                SELECT canal FROM (
                  SELECT CASE
                           WHEN EXISTS (
                             SELECT 1 FROM pedidos_web_contacto pw
                             WHERE pw.empresa_id = c.empresa_id AND pw.cuenta_id = c.id
                           ) THEN 'web'
                           WHEN c.mesa_id IS NOT NULL THEN 'salon'
                           ELSE 'mostrador'
                         END AS canal
                  FROM cuentas c
                  WHERE c.empresa_id = %s AND c.estado = 'liquidada'
                    AND (c.cliente_unificado_id = %s OR c.socio_fidelizacion_id = %s)
                ) x
                GROUP BY canal
                ORDER BY COUNT(*) DESC, canal
                LIMIT 1
                """,
                (empresa_id, cliente_id, socio_id),
            ).fetchone()
        else:
            stats = self.c.execute(
                """
                SELECT
                  COUNT(*) FILTER (WHERE estado = 'liquidada'),
                  COALESCE(SUM(pagado_clp) FILTER (WHERE estado = 'liquidada'), 0)
                FROM cuentas c
                WHERE c.empresa_id = %s AND c.cliente_unificado_id = %s
                """,
                (empresa_id, cliente_id),
            ).fetchone()
            canal = self.c.execute(
                """
                SELECT canal FROM (
                  SELECT CASE
                           WHEN EXISTS (
                             SELECT 1 FROM pedidos_web_contacto pw
                             WHERE pw.empresa_id = c.empresa_id AND pw.cuenta_id = c.id
                           ) THEN 'web'
                           WHEN c.mesa_id IS NOT NULL THEN 'salon'
                           ELSE 'mostrador'
                         END AS canal
                  FROM cuentas c
                  WHERE c.empresa_id = %s AND c.estado = 'liquidada'
                    AND c.cliente_unificado_id = %s
                ) x
                GROUP BY canal
                ORDER BY COUNT(*) DESC, canal
                LIMIT 1
                """,
                (empresa_id, cliente_id),
            ).fetchone()
        base["visitas"] = int(stats[0] or 0)
        base["gasto_historico_clp"] = int(stats[1] or 0)
        base["canal_habitual"] = canal[0] if canal else None
        return base

    def obtener(self, actor: Actor, empresa_id: str, cliente_id: str) -> dict:
        self._exigir_identificar(actor, empresa_id, None)
        with self.c.transaction():
            return self._ficha(empresa_id, cliente_id)

    def buscar(self, actor: Actor, empresa_id: str, consulta: str, *, limite: int = 20,
               sucursal_id: str | None = None) -> dict:
        self._exigir_identificar(actor, empresa_id, sucursal_id)
        q = (consulta or "").strip()
        if len(q) < 2:
            raise TransicionInvalida("escribe al menos 2 letras para buscar")
        limite = max(1, min(int(limite or 20), 40))
        like = f"%{q.lower()}%"
        telefono = None
        if es_telefono_cl(q) or re.sub(r"\D", "", q).startswith(("9", "56", "569")):
            try:
                telefono = normalizar_telefono_cl(q)
            except TransicionInvalida:
                telefono = None
        rut_q = _norm_rut(q) if _parece_rut(q) else None
        with self.c.transaction():
            ids: list[str] = []
            if telefono:
                for ident in variantes_identificador_telefono(telefono):
                    fila = self.c.execute(
                        "SELECT cliente_id, id FROM fidelizacion_socios "
                        "WHERE empresa_id = %s AND identificador = %s",
                        (empresa_id, ident),
                    ).fetchone()
                    if fila and fila[0] and fila[0] not in ids:
                        ids.append(fila[0])
                    elif fila and not fila[0]:
                        # Socio sin ficha: créala al vuelo para devolver resultado unificado.
                        cid = self._asegurar_cliente_de_socio(empresa_id, fila[1])
                        if cid and cid not in ids:
                            ids.append(cid)
                fila = self.c.execute(
                    "SELECT id FROM clientes WHERE empresa_id = %s AND telefono_e164 = %s",
                    (empresa_id, telefono),
                ).fetchone()
                if fila and fila[0] not in ids:
                    ids.append(fila[0])
            if telefono and rut_q:
                filas = self.c.execute(
                    "SELECT id FROM clientes WHERE empresa_id = %s AND ("
                    "  lower(nombre) LIKE %s OR lower(coalesce(correo, '')) LIKE %s"
                    "  OR telefono_e164 = %s OR lower(coalesce(rut, '')) LIKE %s"
                    ") ORDER BY actualizado_en DESC LIMIT %s",
                    (empresa_id, like, like, telefono, f"%{rut_q.lower()}%", limite),
                ).fetchall()
            elif telefono:
                filas = self.c.execute(
                    "SELECT id FROM clientes WHERE empresa_id = %s AND ("
                    "  lower(nombre) LIKE %s OR lower(coalesce(correo, '')) LIKE %s"
                    "  OR telefono_e164 = %s"
                    ") ORDER BY actualizado_en DESC LIMIT %s",
                    (empresa_id, like, like, telefono, limite),
                ).fetchall()
            elif rut_q:
                filas = self.c.execute(
                    "SELECT id FROM clientes WHERE empresa_id = %s AND ("
                    "  lower(nombre) LIKE %s OR lower(coalesce(correo, '')) LIKE %s"
                    "  OR lower(coalesce(rut, '')) LIKE %s"
                    ") ORDER BY actualizado_en DESC LIMIT %s",
                    (empresa_id, like, like, f"%{rut_q.lower()}%", limite),
                ).fetchall()
            else:
                filas = self.c.execute(
                    "SELECT id FROM clientes WHERE empresa_id = %s AND ("
                    "  lower(nombre) LIKE %s OR lower(coalesce(correo, '')) LIKE %s"
                    ") ORDER BY actualizado_en DESC LIMIT %s",
                    (empresa_id, like, like, limite),
                ).fetchall()
            for (cid,) in filas:
                if cid not in ids:
                    ids.append(cid)
            # También socios Club aún no enlazados a clientes (email / nombre).
            socios = self.c.execute(
                "SELECT id, cliente_id FROM fidelizacion_socios WHERE empresa_id = %s "
                "AND (lower(coalesce(nombre, '')) LIKE %s OR lower(coalesce(identificador, '')) LIKE %s) "
                "ORDER BY actualizado_en DESC LIMIT %s",
                (empresa_id, like, like, limite),
            ).fetchall()
            for sid, cid in socios:
                if cid and cid not in ids:
                    ids.append(cid)
                elif not cid:
                    creado = self._asegurar_cliente_de_socio(empresa_id, sid)
                    if creado and creado not in ids:
                        ids.append(creado)
            resultados = [self._ficha(empresa_id, cid) for cid in ids[:limite]]
        return {"consulta": q, "clientes": resultados}

    def _asegurar_cliente_de_socio(self, empresa_id: str, socio_id: str) -> str | None:
        fila = self.c.execute(
            "SELECT id, identificador, nombre, cliente_id FROM fidelizacion_socios "
            "WHERE empresa_id = %s AND id = %s",
            (empresa_id, socio_id),
        ).fetchone()
        if fila is None:
            return None
        if fila[3]:
            return fila[3]
        telefono = None
        if es_telefono_cl(fila[1]):
            telefono = normalizar_telefono_cl(fila[1])
        correo = _norm_correo(fila[1]) if "@" in (fila[1] or "") else None
        if telefono:
            existe = self.c.execute(
                "SELECT id FROM clientes WHERE empresa_id = %s AND telefono_e164 = %s",
                (empresa_id, telefono),
            ).fetchone()
            if existe:
                self.c.execute(
                    "UPDATE fidelizacion_socios SET cliente_id = %s, actualizado_en = clock_timestamp() "
                    "WHERE empresa_id = %s AND id = %s AND cliente_id IS NULL",
                    (existe[0], empresa_id, socio_id),
                )
                return existe[0]
        cid = _id("CLI")
        self.c.execute(
            "INSERT INTO clientes (empresa_id, id, nombre, telefono_e164, correo) VALUES (%s, %s, %s, %s, %s)",
            (empresa_id, cid, (fila[2] or "Cliente Club").strip(), telefono, correo),
        )
        self.c.execute(
            "UPDATE fidelizacion_socios SET cliente_id = %s, actualizado_en = clock_timestamp() "
            "WHERE empresa_id = %s AND id = %s",
            (cid, empresa_id, socio_id),
        )
        return cid

    def alta_rapida(
        self,
        actor: Actor,
        empresa_id: str,
        nombre: str,
        *,
        telefono: str | None = None,
        correo: str | None = None,
        rut: str | None = None,
        notas_preferencias: str | None = None,
        inscribir_club: bool = True,
        clave: str | None = None,
        sucursal_id: str | None = None,
    ) -> dict:
        """Crea o actualiza ficha de cliente; por defecto inscribe/vincula Club Fadwa."""
        self._exigir_alta(actor, empresa_id, sucursal_id)
        nom = (nombre or "").strip()
        if len(nom) < 2:
            raise TransicionInvalida("indica el nombre del cliente")
        e164 = normalizar_telefono_cl(telefono) if telefono else None
        mail = _norm_correo(correo)
        rut_n = _norm_rut(rut)
        if not e164 and not mail and not rut_n:
            raise TransicionInvalida("indica al menos un celular (+56 9), correo o RUT")

        def operacion():
            cliente_id = None
            if e164:
                fila = self.c.execute(
                    "SELECT id, nombre FROM clientes WHERE empresa_id = %s AND telefono_e164 = %s FOR UPDATE",
                    (empresa_id, e164),
                ).fetchone()
                if fila:
                    cliente_id = fila[0]
                    self.c.execute(
                        "UPDATE clientes SET nombre = %s, correo = COALESCE(%s, correo), rut = COALESCE(%s, rut), "
                        "notas_preferencias = COALESCE(%s, notas_preferencias), actualizado_en = clock_timestamp() "
                        "WHERE empresa_id = %s AND id = %s",
                        (nom, mail, rut_n, notas_preferencias, empresa_id, cliente_id),
                    )
            if cliente_id is None and rut_n:
                fila = self.c.execute(
                    "SELECT id FROM clientes WHERE empresa_id = %s AND lower(rut) = lower(%s) FOR UPDATE",
                    (empresa_id, rut_n),
                ).fetchone()
                if fila:
                    cliente_id = fila[0]
                    self.c.execute(
                        "UPDATE clientes SET nombre = %s, telefono_e164 = COALESCE(%s, telefono_e164), "
                        "correo = COALESCE(%s, correo), notas_preferencias = COALESCE(%s, notas_preferencias), "
                        "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s",
                        (nom, e164, mail, notas_preferencias, empresa_id, cliente_id),
                    )
            creado = False
            if cliente_id is None:
                cliente_id = _id("CLI")
                self.c.execute(
                    "INSERT INTO clientes (empresa_id, id, nombre, telefono_e164, correo, rut, notas_preferencias) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (empresa_id, cliente_id, nom, e164, mail, rut_n, notas_preferencias),
                )
                creado = True

            socio_id = None
            socio_creado = False
            if inscribir_club:
                ident = (e164 or mail or rut_n or "").lower()
                if not ident:
                    raise TransicionInvalida("para inscribir al Club Fadwa hace falta celular o correo")
                # Preferir socio existente por teléfono (variantes) o identificador exacto.
                if e164:
                    socio_id = socio_id_por_telefono(self.c, empresa_id, e164)
                if socio_id is None:
                    fila = self.c.execute(
                        "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND identificador = %s",
                        (empresa_id, ident),
                    ).fetchone()
                    socio_id = fila[0] if fila else None
                if socio_id is None:
                    # Socio ya ligado a esta ficha.
                    fila = self.c.execute(
                        "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND cliente_id = %s LIMIT 1",
                        (empresa_id, cliente_id),
                    ).fetchone()
                    socio_id = fila[0] if fila else None
                if socio_id is None:
                    socio_id = _id("SOC")
                    self.c.execute(
                        "INSERT INTO fidelizacion_socios "
                        "(empresa_id, id, identificador, nombre, nivel, cliente_id) "
                        "VALUES (%s, %s, %s, %s, 'bronce', %s)",
                        (empresa_id, socio_id, ident, nom, cliente_id),
                    )
                    socio_creado = True
                    # Bono de bienvenida si hay regla publicada.
                    activa = fid_reglas.obtener_activa(self.c, empresa_id)
                    bono = int((activa.reglas.get("bonos") or {}).get("bienvenida") or 0) if activa else 0
                    if bono > 0:
                        ref = f"bienvenida:{socio_id}"
                        previo = self.c.execute(
                            "SELECT 1 FROM fidelizacion_movimientos "
                            "WHERE empresa_id = %s AND tipo = 'acumulacion' AND referencia_venta = %s",
                            (empresa_id, ref),
                        ).fetchone()
                        if previo is None:
                            self.c.execute(
                                "INSERT INTO fidelizacion_movimientos "
                                "(empresa_id, id, socio_id, tipo, puntos, referencia_venta, version_reglas, motivo, actor) "
                                "VALUES (%s, %s, %s, 'acumulacion', %s, %s, %s, %s, %s)",
                                (empresa_id, _id("FMO"), socio_id, bono, ref,
                                 activa.version if activa else None, "bono de bienvenida Club Fadwa",
                                 actor.usuario_id),
                            )
                            self.c.execute(
                                "UPDATE fidelizacion_socios SET saldo_puntos = saldo_puntos + %s, "
                                "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s",
                                (bono, empresa_id, socio_id),
                            )
                else:
                    self.c.execute(
                        "UPDATE fidelizacion_socios SET nombre = %s, cliente_id = COALESCE(cliente_id, %s), "
                        "identificador = CASE WHEN %s IS NOT NULL AND identificador <> %s THEN %s ELSE identificador END, "
                        "actualizado_en = clock_timestamp() WHERE empresa_id = %s AND id = %s",
                        (nom, cliente_id, e164, e164 or ident, e164 or ident, empresa_id, socio_id),
                    )
                # Enlazar crédito por RUT si existe.
                if rut_n:
                    self.c.execute(
                        "UPDATE clientes_credito SET cliente_unificado_id = COALESCE(cliente_unificado_id, %s) "
                        "WHERE empresa_id = %s AND lower(rut) = lower(%s)",
                        (cliente_id, empresa_id, rut_n),
                    )

            self._auditar(
                actor, empresa_id, sucursal_id, "alta_cliente", "cliente", cliente_id,
                datos={"creado": creado, "socio_id": socio_id, "inscribir_club": inscribir_club},
            )
            ficha = self._ficha(empresa_id, cliente_id)
            ficha["creado"] = creado
            ficha["socio_creado"] = socio_creado
            return ficha

        with self.c.transaction():
            return self._ejecutar(
                actor, empresa_id, clave, "alta_cliente",
                {"nombre": nom, "telefono": e164, "correo": mail, "rut": rut_n, "club": inscribir_club},
                operacion,
            )

    def vincular_cuenta(
        self,
        actor: Actor,
        empresa_id: str,
        cuenta_id: str,
        *,
        cliente_id: str | None = None,
        socio_id: str | None = None,
        telefono: str | None = None,
        desvincular: bool = False,
        clave: str | None = None,
    ) -> dict:
        """Vincula o desvincula cliente/socio Club a cualquier cuenta abierta (mesa, mostrador, web)."""
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "identificar_cliente")

            def operacion():
                if cuenta["estado"] != "abierta":
                    raise TransicionInvalida("solo se vincula cliente en una cuenta abierta")
                destino_socio = None
                destino_cliente = None
                if desvincular:
                    destino_socio = None
                    destino_cliente = None
                else:
                    if cliente_id:
                        fila = self.c.execute(
                            "SELECT id FROM clientes WHERE empresa_id = %s AND id = %s",
                            (empresa_id, cliente_id),
                        ).fetchone()
                        if fila is None:
                            raise NoEncontrado("recurso no encontrado")
                        destino_cliente = cliente_id
                        s = self.c.execute(
                            "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND cliente_id = %s LIMIT 1",
                            (empresa_id, cliente_id),
                        ).fetchone()
                        if s:
                            destino_socio = s[0]
                        else:
                            tel = self.c.execute(
                                "SELECT telefono_e164 FROM clientes WHERE empresa_id = %s AND id = %s",
                                (empresa_id, cliente_id),
                            ).fetchone()
                            if tel and tel[0]:
                                destino_socio = socio_id_por_telefono(self.c, empresa_id, tel[0])
                    elif socio_id:
                        ok = self.c.execute(
                            "SELECT id, cliente_id FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
                            (empresa_id, socio_id),
                        ).fetchone()
                        if ok is None:
                            raise NoEncontrado("recurso no encontrado")
                        destino_socio = socio_id
                        destino_cliente = ok[1] or self._asegurar_cliente_de_socio(empresa_id, socio_id)
                    elif telefono:
                        e164 = normalizar_telefono_cl(telefono)
                        destino_socio = socio_id_por_telefono(self.c, empresa_id, e164)
                        if destino_socio is None:
                            raise TransicionInvalida(
                                "ese celular no está registrado; usa alta rápida de cliente / Club"
                            )
                        destino_cliente = self._asegurar_cliente_de_socio(empresa_id, destino_socio)
                    else:
                        raise TransicionInvalida("indica cliente_id, socio_id, telefono o desvincular")

                previo_socio = self.c.execute(
                    "SELECT socio_fidelizacion_id, cliente_unificado_id FROM cuentas "
                    "WHERE empresa_id = %s AND id = %s",
                    (empresa_id, cuenta_id),
                ).fetchone()
                self.c.execute(
                    "UPDATE cuentas SET socio_fidelizacion_id = %s, cliente_unificado_id = %s, "
                    "version = version + 1 WHERE empresa_id = %s AND id = %s",
                    (destino_socio, destino_cliente, empresa_id, cuenta_id),
                )
                # Historial de desvínculo / vínculo (salón, mostrador y web).
                self.c.execute(
                    "INSERT INTO mesa_sesion_eventos "
                    "(empresa_id, sucursal_id, mesa_id, cuenta_id, tipo, valor, valor_previo, actor) "
                    "VALUES (%s, %s, %s, %s, 'cliente', %s, %s, %s)",
                    (
                        empresa_id, cuenta["sucursal_id"], cuenta.get("mesa_id"), cuenta_id,
                        destino_socio or "nuevo", previo_socio[0] if previo_socio else None,
                        actor.usuario_id,
                    ),
                )
                self._auditar(
                    actor, empresa_id, cuenta["sucursal_id"], "vincular_cliente_cuenta", "cuenta", cuenta_id,
                    datos={"socio_id": destino_socio, "cliente_id": destino_cliente, "desvincular": desvincular},
                )
                club = None
                if destino_socio:
                    s = self.c.execute(
                        "SELECT id, nombre, nivel, saldo_puntos FROM fidelizacion_socios "
                        "WHERE empresa_id = %s AND id = %s",
                        (empresa_id, destino_socio),
                    ).fetchone()
                    if s:
                        club = {
                            "socio_id": s[0], "nombre": s[1], "nivel": s[2],
                            "saldo_puntos": int(s[3] or 0),
                        }
                return {
                    "cuenta_id": cuenta_id,
                    "cliente_unificado_id": destino_cliente,
                    "socio_fidelizacion_id": destino_socio,
                    "club": club,
                    "desvinculado": bool(desvincular or destino_socio is None),
                }

            return self._ejecutar(
                actor, empresa_id, clave, "vincular_cliente_cuenta",
                {"cuenta": cuenta_id, "cliente": cliente_id, "socio": socio_id, "tel": telefono,
                 "desvincular": desvincular},
                operacion,
            )

    def directorio(self, actor: Actor, empresa_id: str, *, consulta: str | None = None, limite: int = 100) -> dict:
        """Directorio unificado para gestión: visitas, gasto, canal, Club."""
        actor.exigir("ver_fidelizacion", empresa_id, None)
        limite = max(1, min(int(limite or 100), 200))
        q = (consulta or "").strip()
        with self.c.transaction():
            if q and len(q) >= 2:
                return self.buscar(actor, empresa_id, q, limite=limite)
            filas = self.c.execute(
                "SELECT id FROM clientes WHERE empresa_id = %s ORDER BY actualizado_en DESC LIMIT %s",
                (empresa_id, limite),
            ).fetchall()
            return {"consulta": q or None, "clientes": [self._ficha(empresa_id, f[0]) for f in filas]}
