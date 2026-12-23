"""Identificación unificada Club Fadwa sobre `fidelizacion_socios` (canónico).

No usa tablas sin prefijo (`clientes`/`recompensas`/…). La API conserva
`cliente_id` como alias de `socio_id` para caja/salón/gestión.
Absorbe RUN módulo 11, E.164, consentimiento WhatsApp y código/QR.
"""
from __future__ import annotations

import json
import re
import secrets

from .fidelizacion_ledger import saldo_vigente_sql
from ..core.permisos import Actor, NoEncontrado
from .. import fidelizacion as fid_reglas
from .fidelizacion_match import socio_id_por_telefono, variantes_identificador_telefono
from .operacion import Nucleo, TransicionInvalida, _id
from .run_cl import normalizar_run, parece_run
from .telefono_cl import es_telefono_cl, normalizar_telefono_cl

# Canje en pesos (fadwa-fidelizacion-main).
PESOS_POR_PUNTO = 5
MIN_PUNTOS_CANJE_PESOS = 200


def _norm_correo(valor: str | None) -> str | None:
    if valor is None:
        return None
    t = valor.strip().lower()
    return t or None


def _codigo_socio_nuevo() -> str:
    return "CF-" + secrets.token_hex(5).upper()


def _equivalente_pesos(puntos: int) -> int:
    return max(0, int(puntos)) * PESOS_POR_PUNTO


class Clientes(Nucleo):
    """Alta, búsqueda y vínculo de socios Club Fadwa (ficha canónica)."""

    def _exigir_identificar(self, actor: Actor, empresa_id: str, sucursal_id: str | None = None) -> None:
        from ..core.permisos import PERMISOS, Denegado, NoEncontrado
        aplicables = actor._aplicables(empresa_id, sucursal_id) or [
            m for m in actor.membresias if m.empresa_id == empresa_id
        ]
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

    def _puntos_por_vencer_30d(self, empresa_id: str, socio_id: str) -> int:
        fila = self.c.execute(
            """
            SELECT COALESCE(SUM(puntos_disponibles), 0)
            FROM fidelizacion_lotes_puntos
            WHERE empresa_id = %s AND socio_id = %s
              AND puntos_disponibles > 0
              AND vence_en > clock_timestamp()
              AND vence_en <= clock_timestamp() + interval '30 days'
            """,
            (empresa_id, socio_id),
        ).fetchone()
        return int(fila[0] or 0)

    def _puede_ver_credito(self, actor: Actor | None, empresa_id: str) -> bool:
        if actor is None:
            return False
        from ..core.permisos import PERMISOS
        aplicables = actor._aplicables(empresa_id, None) or [
            m for m in actor.membresias if m.empresa_id == empresa_id
        ]
        return any("ver_credito" in PERMISOS.get(m.rol, ()) for m in aplicables)

    def _ficha(self, empresa_id: str, socio_id: str, *, actor: Actor | None = None) -> dict:
        fila = self.c.execute(
            f"""
            SELECT id, identificador, nombre, nivel, {saldo_vigente_sql()}, opt_out_campanas,
                   telefono_e164, run_normalizado, email, codigo_socio,
                   consentimiento_whatsapp, consentimiento_whatsapp_en,
                   notas_preferencias, creado_en, actualizado_en
            FROM fidelizacion_socios
            WHERE empresa_id = %s AND id = %s
            """,
            (empresa_id, socio_id),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        saldo = int(fila[4] or 0)
        por_vencer = self._puntos_por_vencer_30d(empresa_id, socio_id)
        base = {
            "cliente_id": fila[0],  # alias API = socio_id
            "socio_id": fila[0],
            "nombre": fila[2],
            "telefono_e164": fila[6],
            "correo": fila[8],
            "email": fila[8],
            "rut": fila[7],
            "run_normalizado": fila[7],
            "codigo_socio": fila[9],
            "consentimiento_whatsapp": bool(fila[10]),
            "consentimiento_whatsapp_en": fila[11].isoformat() if fila[11] else None,
            "notas_preferencias": fila[12],
            "creado_en": fila[13].isoformat() if fila[13] else None,
            "actualizado_en": fila[14].isoformat() if fila[14] else None,
            "puntos_por_vencer_30d": por_vencer,
            "equivalente_pesos_clp": _equivalente_pesos(saldo),
            "club": {
                "socio_id": fila[0],
                "identificador": fila[1],
                "nombre": fila[2],
                "nivel": fila[3],
                "saldo_puntos": saldo,
                "opt_out_campanas": bool(fila[5]),
                "codigo_socio": fila[9],
                "puntos_por_vencer_30d": por_vencer,
                "equivalente_pesos_clp": _equivalente_pesos(saldo),
            },
        }
        # PII de crédito (razón social, RUT empresa, saldo fiado): solo ver_credito.
        base["credito"] = None
        if self._puede_ver_credito(actor, empresa_id):
            run_cli = fila[7]
            if run_cli:
                credito = self.c.execute(
                    "SELECT id, rut, razon_social, tipo, credito_autorizado FROM clientes_credito "
                    "WHERE empresa_id = %s AND (socio_id = %s OR lower(rut) = lower(%s)) "
                    "ORDER BY razon_social LIMIT 1",
                    (empresa_id, socio_id, run_cli),
                ).fetchone()
            else:
                credito = self.c.execute(
                    "SELECT id, rut, razon_social, tipo, credito_autorizado FROM clientes_credito "
                    "WHERE empresa_id = %s AND socio_id = %s ORDER BY razon_social LIMIT 1",
                    (empresa_id, socio_id),
                ).fetchone()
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
        stats = self.c.execute(
            """
            SELECT
              COUNT(*) FILTER (WHERE estado = 'liquidada'),
              COALESCE(SUM(pagado_clp) FILTER (WHERE estado = 'liquidada'), 0)
            FROM cuentas c
            WHERE c.empresa_id = %s AND c.socio_fidelizacion_id = %s
            """,
            (empresa_id, socio_id),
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
                AND c.socio_fidelizacion_id = %s
            ) x
            GROUP BY canal
            ORDER BY COUNT(*) DESC, canal
            LIMIT 1
            """,
            (empresa_id, socio_id),
        ).fetchone()
        base["visitas"] = int(stats[0] or 0)
        base["gasto_historico_clp"] = int(stats[1] or 0)
        base["canal_habitual"] = canal[0] if canal else None
        return base

    def obtener(self, actor: Actor, empresa_id: str, cliente_id: str) -> dict:
        self._exigir_identificar(actor, empresa_id, None)
        with self.c.transaction():
            return self._ficha(empresa_id, cliente_id, actor=actor)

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
        run_q = None
        if parece_run(q):
            try:
                run_q = normalizar_run(q)
            except TransicionInvalida:
                run_q = re.sub(r"[^0-9Kk]", "", q).upper()
        codigo_q = q.upper() if q.upper().startswith("CF-") or len(q) >= 8 else None
        with self.c.transaction():
            ids: list[str] = []
            if telefono:
                for ident in variantes_identificador_telefono(telefono):
                    fila = self.c.execute(
                        "SELECT id FROM fidelizacion_socios "
                        "WHERE empresa_id = %s AND (identificador = %s OR telefono_e164 = %s)",
                        (empresa_id, ident, telefono if ident == telefono.lower() else None),
                    ).fetchone()
                    if fila and fila[0] not in ids:
                        ids.append(fila[0])
                fila = self.c.execute(
                    "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND telefono_e164 = %s",
                    (empresa_id, telefono),
                ).fetchone()
                if fila and fila[0] not in ids:
                    ids.append(fila[0])
            if run_q:
                fila = self.c.execute(
                    "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND run_normalizado = %s",
                    (empresa_id, run_q if "-" in str(run_q) else None),
                ).fetchone()
                if fila and fila[0] not in ids:
                    ids.append(fila[0])
                # Búsqueda laxa por dígitos si aún no es RUN válido completo.
                filas = self.c.execute(
                    "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s "
                    "AND replace(coalesce(run_normalizado, ''), '-', '') ILIKE %s "
                    "ORDER BY actualizado_en DESC LIMIT %s",
                    (empresa_id, f"%{re.sub(r'[^0-9Kk]', '', q).upper()}%", limite),
                ).fetchall()
                for (sid,) in filas:
                    if sid not in ids:
                        ids.append(sid)
            if codigo_q:
                fila = self.c.execute(
                    "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND upper(codigo_socio) = %s",
                    (empresa_id, codigo_q),
                ).fetchone()
                if fila and fila[0] not in ids:
                    ids.append(fila[0])
            filas = self.c.execute(
                """
                SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND (
                  lower(coalesce(nombre, '')) LIKE %s
                  OR lower(coalesce(email, '')) LIKE %s
                  OR lower(coalesce(identificador, '')) LIKE %s
                  OR upper(coalesce(codigo_socio, '')) LIKE %s
                ) ORDER BY actualizado_en DESC LIMIT %s
                """,
                (empresa_id, like, like, like, f"%{q.upper()}%", limite),
            ).fetchall()
            for (sid,) in filas:
                if sid not in ids:
                    ids.append(sid)
            resultados = [self._ficha(empresa_id, sid, actor=actor) for sid in ids[:limite]]
        return {"consulta": q, "clientes": resultados}

    def alta_rapida(
        self,
        actor: Actor,
        empresa_id: str,
        nombre: str,
        *,
        telefono: str | None = None,
        correo: str | None = None,
        rut: str | None = None,
        run: str | None = None,
        notas_preferencias: str | None = None,
        consentimiento_whatsapp: bool = False,
        inscribir_club: bool = True,
        clave: str | None = None,
        sucursal_id: str | None = None,
    ) -> dict:
        """Crea o actualiza socio Club; consentimiento WhatsApp desmarcado por defecto."""
        self._exigir_alta(actor, empresa_id, sucursal_id)
        nom = (nombre or "").strip()
        if len(nom) < 2:
            raise TransicionInvalida("indica el nombre del cliente")
        e164 = normalizar_telefono_cl(telefono) if telefono else None
        mail = _norm_correo(correo)
        run_n = None
        run_raw = run or rut
        if run_raw:
            run_n = normalizar_run(run_raw)
        if not e164 and not mail and not run_n:
            raise TransicionInvalida("indica al menos un celular (+56 9), correo o RUN")
        wa = bool(consentimiento_whatsapp)

        def operacion():
            socio_id = None
            if e164:
                socio_id = socio_id_por_telefono(self.c, empresa_id, e164)
                if socio_id is None:
                    fila = self.c.execute(
                        "SELECT id FROM fidelizacion_socios "
                        "WHERE empresa_id = %s AND telefono_e164 = %s FOR UPDATE",
                        (empresa_id, e164),
                    ).fetchone()
                    socio_id = fila[0] if fila else None
            if socio_id is None and run_n:
                fila = self.c.execute(
                    "SELECT id FROM fidelizacion_socios "
                    "WHERE empresa_id = %s AND run_normalizado = %s FOR UPDATE",
                    (empresa_id, run_n),
                ).fetchone()
                socio_id = fila[0] if fila else None
            if socio_id is None and mail:
                fila = self.c.execute(
                    "SELECT id FROM fidelizacion_socios "
                    "WHERE empresa_id = %s AND lower(email) = %s FOR UPDATE",
                    (empresa_id, mail),
                ).fetchone()
                socio_id = fila[0] if fila else None

            creado = False
            socio_creado = False
            if socio_id is None:
                if not inscribir_club:
                    raise TransicionInvalida("sin Club Fadwa no hay ficha de cliente")
                socio_id = _id("SOC")
                ident = (e164 or mail or run_n or "").lower()
                codigo = _codigo_socio_nuevo()
                self.c.execute(
                    """
                    INSERT INTO fidelizacion_socios (
                      empresa_id, id, identificador, nombre, nivel,
                      telefono_e164, run_normalizado, email, codigo_socio,
                      consentimiento_whatsapp, consentimiento_whatsapp_en, notas_preferencias
                    ) VALUES (
                      %s, %s, %s, %s, 'bronce',
                      %s, %s, %s, %s,
                      %s, CASE WHEN %s THEN clock_timestamp() ELSE NULL END, %s
                    )
                    """,
                    (
                        empresa_id, socio_id, ident, nom,
                        e164, run_n, mail, codigo,
                        wa, wa, notas_preferencias,
                    ),
                )
                creado = True
                socio_creado = True
                self.c.execute(
                    "INSERT INTO fidelizacion_identidad_eventos "
                    "(empresa_id, id, tipo, socio_id, actor, datos) "
                    "VALUES (%s, %s, 'alta', %s, %s, %s::jsonb)",
                    (
                        empresa_id, _id("FIE"), socio_id, actor.usuario_id,
                        json.dumps({"telefono": e164, "run": run_n, "wa": wa}),
                    ),
                )
                activa = fid_reglas.obtener_activa(self.c, empresa_id)
                bono = int((activa.reglas.get("bonos") or {}).get("bienvenida") or 0) if activa else 0
                if bono > 0:
                    from .fidelizacion_ledger import FidelizacionLedger
                    FidelizacionLedger(self.c).acumular_lote(
                        actor, empresa_id, socio_id, bono,
                        referencia_venta=f"bienvenida:{socio_id}",
                        motivo="bono de bienvenida Club Fadwa",
                        version_reglas=activa.version if activa else None,
                    )
            else:
                self.c.execute(
                    """
                    UPDATE fidelizacion_socios SET
                      nombre = %s,
                      telefono_e164 = COALESCE(%s, telefono_e164),
                      run_normalizado = COALESCE(%s, run_normalizado),
                      email = COALESCE(%s, email),
                      notas_preferencias = COALESCE(%s, notas_preferencias),
                      consentimiento_whatsapp = CASE
                        WHEN %s AND NOT consentimiento_whatsapp THEN true
                        ELSE consentimiento_whatsapp END,
                      consentimiento_whatsapp_en = CASE
                        WHEN %s AND NOT consentimiento_whatsapp THEN clock_timestamp()
                        ELSE consentimiento_whatsapp_en END,
                      codigo_socio = COALESCE(codigo_socio, %s),
                      actualizado_en = clock_timestamp()
                    WHERE empresa_id = %s AND id = %s
                    """,
                    (
                        nom, e164, run_n, mail, notas_preferencias,
                        wa, wa, _codigo_socio_nuevo(),
                        empresa_id, socio_id,
                    ),
                )
                self.c.execute(
                    "INSERT INTO fidelizacion_identidad_eventos "
                    "(empresa_id, id, tipo, socio_id, actor, datos) "
                    "VALUES (%s, %s, 'actualizacion', %s, %s, '{}'::jsonb)",
                    (empresa_id, _id("FIE"), socio_id, actor.usuario_id),
                )

            if run_n:
                self.c.execute(
                    "UPDATE clientes_credito SET socio_id = COALESCE(socio_id, %s) "
                    "WHERE empresa_id = %s AND lower(rut) = lower(%s)",
                    (socio_id, empresa_id, run_n),
                )

            self._auditar(
                actor, empresa_id, sucursal_id, "alta_cliente", "socio_fidelizacion", socio_id,
                datos={"creado": creado, "socio_id": socio_id, "consentimiento_whatsapp": wa},
            )
            ficha = self._ficha(empresa_id, socio_id, actor=actor)
            ficha["creado"] = creado
            ficha["socio_creado"] = socio_creado
            return ficha

        with self.c.transaction():
            return self._ejecutar(
                actor, empresa_id, clave, "alta_cliente",
                {
                    "nombre": nom, "telefono": e164, "correo": mail, "run": run_n,
                    "club": inscribir_club, "wa": wa,
                },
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
        """Vincula o desvincula socio Club a cualquier cuenta abierta."""
        with self.c.transaction():
            cuenta = self._cuenta(actor, empresa_id, cuenta_id, "identificar_cliente")

            def operacion():
                if cuenta["estado"] != "abierta":
                    raise TransicionInvalida("solo se vincula cliente en una cuenta abierta")
                destino_socio = None
                if desvincular:
                    destino_socio = None
                elif cliente_id or socio_id:
                    sid = socio_id or cliente_id
                    ok = self.c.execute(
                        "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s AND id = %s",
                        (empresa_id, sid),
                    ).fetchone()
                    if ok is None:
                        raise NoEncontrado("recurso no encontrado")
                    destino_socio = sid
                elif telefono:
                    e164 = normalizar_telefono_cl(telefono)
                    destino_socio = socio_id_por_telefono(self.c, empresa_id, e164)
                    if destino_socio is None:
                        fila = self.c.execute(
                            "SELECT id FROM fidelizacion_socios "
                            "WHERE empresa_id = %s AND telefono_e164 = %s",
                            (empresa_id, e164),
                        ).fetchone()
                        destino_socio = fila[0] if fila else None
                    if destino_socio is None:
                        raise TransicionInvalida(
                            "ese celular no está registrado; usa alta rápida de cliente / Club"
                        )
                else:
                    raise TransicionInvalida("indica cliente_id, socio_id, telefono o desvincular")

                previo = self.c.execute(
                    "SELECT socio_fidelizacion_id FROM cuentas "
                    "WHERE empresa_id = %s AND id = %s",
                    (empresa_id, cuenta_id),
                ).fetchone()
                self.c.execute(
                    "UPDATE cuentas SET socio_fidelizacion_id = %s, version = version + 1 "
                    "WHERE empresa_id = %s AND id = %s",
                    (destino_socio, empresa_id, cuenta_id),
                )
                self.c.execute(
                    "INSERT INTO mesa_sesion_eventos "
                    "(empresa_id, sucursal_id, mesa_id, cuenta_id, tipo, valor, valor_previo, actor) "
                    "VALUES (%s, %s, %s, %s, 'cliente', %s, %s, %s)",
                    (
                        empresa_id, cuenta["sucursal_id"], cuenta.get("mesa_id"), cuenta_id,
                        destino_socio or "nuevo", previo[0] if previo else None,
                        actor.usuario_id,
                    ),
                )
                if destino_socio:
                    self.c.execute(
                        "INSERT INTO fidelizacion_identidad_eventos "
                        "(empresa_id, id, tipo, socio_id, actor, datos) "
                        "VALUES (%s, %s, 'vinculo_cuenta', %s, %s, %s::jsonb)",
                        (
                            empresa_id, _id("FIE"), destino_socio, actor.usuario_id,
                            json.dumps({"cuenta_id": cuenta_id}),
                        ),
                    )
                self._auditar(
                    actor, empresa_id, cuenta["sucursal_id"], "vincular_cliente_cuenta", "cuenta", cuenta_id,
                    datos={"socio_id": destino_socio, "desvincular": desvincular},
                )
                club = None
                if destino_socio:
                    s = self.c.execute(
                        f"SELECT id, nombre, nivel, {saldo_vigente_sql()} FROM fidelizacion_socios "
                        "WHERE empresa_id = %s AND id = %s",
                        (empresa_id, destino_socio),
                    ).fetchone()
                    if s:
                        club = {
                            "socio_id": s[0], "nombre": s[1], "nivel": s[2],
                            "saldo_puntos": int(s[3] or 0),
                            "puntos_por_vencer_30d": self._puntos_por_vencer_30d(empresa_id, s[0]),
                            "equivalente_pesos_clp": _equivalente_pesos(int(s[3] or 0)),
                        }
                return {
                    "cuenta_id": cuenta_id,
                    "cliente_id": destino_socio,
                    "cliente_unificado_id": destino_socio,  # compat tests/UI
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
        actor.exigir("ver_fidelizacion", empresa_id, None)
        limite = max(1, min(int(limite or 100), 200))
        q = (consulta or "").strip()
        with self.c.transaction():
            if q and len(q) >= 2:
                return self.buscar(actor, empresa_id, q, limite=limite)
            filas = self.c.execute(
                "SELECT id FROM fidelizacion_socios WHERE empresa_id = %s "
                "ORDER BY actualizado_en DESC LIMIT %s",
                (empresa_id, limite),
            ).fetchall()
            return {
                "consulta": q or None,
                "clientes": [self._ficha(empresa_id, f[0], actor=actor) for f in filas],
            }

    def configurar_consentimiento_whatsapp(
        self, actor: Actor, empresa_id: str, socio_id: str, consentimiento: bool,
    ) -> dict:
        self._exigir_identificar(actor, empresa_id, None)
        with self.c.transaction():
            fila = self.c.execute(
                """
                UPDATE fidelizacion_socios SET
                  consentimiento_whatsapp = %s,
                  consentimiento_whatsapp_en = CASE WHEN %s THEN clock_timestamp() ELSE NULL END,
                  actualizado_en = clock_timestamp()
                WHERE empresa_id = %s AND id = %s
                RETURNING id, consentimiento_whatsapp, consentimiento_whatsapp_en
                """,
                (bool(consentimiento), bool(consentimiento), empresa_id, socio_id),
            ).fetchone()
            if fila is None:
                raise NoEncontrado("recurso no encontrado")
            self.c.execute(
                "INSERT INTO fidelizacion_identidad_eventos "
                "(empresa_id, id, tipo, socio_id, actor, datos) "
                "VALUES (%s, %s, 'consentimiento_whatsapp', %s, %s, %s::jsonb)",
                (
                    empresa_id, _id("FIE"), socio_id, actor.usuario_id,
                    json.dumps({"consentimiento": bool(consentimiento)}),
                ),
            )
            return {
                "socio_id": fila[0],
                "consentimiento_whatsapp": bool(fila[1]),
                "consentimiento_whatsapp_en": fila[2].isoformat() if fila[2] else None,
            }
