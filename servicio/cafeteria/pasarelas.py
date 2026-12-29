"""Configuración de pasarelas de pago seguras (#222).

Proveedores: Getnet, Webpay Plus (Transbank), Mercado Pago, Khipu y Flow.
Las credenciales se cifran en BD; GET solo devuelve estado + últimos 4.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from ..core.permisos import Actor, NoEncontrado
from .operacion import Nucleo, TransicionInvalida, _id

PROVEEDORES = ("getnet", "webpay", "mercadopago", "khipu", "flow")
ENTORNOS = ("sandbox", "produccion")

# Campos de credenciales por proveedor (solo se aceptan estos nombres).
CAMPOS_POR_PROVEEDOR: dict[str, tuple[str, ...]] = {
    "getnet": ("comercio_id", "api_key", "api_secret"),
    "webpay": ("commerce_code", "api_key", "api_secret"),
    "mercadopago": ("public_key", "access_token"),
    "khipu": ("receiver_id", "secret"),
    "flow": ("api_key", "api_secret"),
}

NOMBRES_UI = {
    "getnet": "Getnet",
    "webpay": "Webpay Plus (Transbank)",
    "mercadopago": "Mercado Pago",
    "khipu": "Transferencia verificada (Khipu)",
    "flow": "Flow",
}

_SECRETOS_CLAVE = frozenset({
    "api_key", "api_secret", "access_token", "secret", "commerce_code",
    "public_key", "receiver_id", "comercio_id",
})


class CredencialesIncompletas(TransicionInvalida):
    """Faltan credenciales o el formato no pasa la prueba de configuración."""


class ConfiguracionPasarelasIncompleta(RuntimeError):
    """Falta PASARELAS_SECRETO_MAESTRO fuera de pruebas/demo."""


def _entorno_prueba_o_demo() -> bool:
    """Permite secreto demo solo en pruebas/demo/desarrollo sintético."""
    if (os.environ.get("EMPRESA_ES_SINTETICA") or "").strip() == "1":
        return True
    app_env = (os.environ.get("APP_ENV") or os.environ.get("FADWA_ENV") or "").strip().lower()
    return app_env in ("test", "testing", "demo", "development", "dev")


def _clave_fernet() -> bytes:
    """Clave Fernet desde PASARELAS_SECRETO_MAESTRO (urlsafe 32 bytes o texto derivable)."""
    crudo = (os.environ.get("PASARELAS_SECRETO_MAESTRO") or "").strip()
    if not crudo:
        if not _entorno_prueba_o_demo():
            raise ConfiguracionPasarelasIncompleta(
                "Falta PASARELAS_SECRETO_MAESTRO: configuración requerida fuera de pruebas/demo"
            )
        # Solo pruebas/demo: derivado estable y no productivo.
        crudo = "fadwa-pasarelas-demo-no-usar-en-produccion"
    try:
        # Si ya es una clave Fernet válida (44 chars urlsafe), úsala.
        if len(crudo) == 44:
            Fernet(crudo.encode("ascii"))
            return crudo.encode("ascii")
    except (ValueError, InvalidToken, Exception):
        pass
    digest = hashlib.sha256(crudo.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def cifrar_credenciales(credenciales: dict[str, str]) -> bytes:
    return Fernet(_clave_fernet()).encrypt(json.dumps(credenciales, sort_keys=True).encode("utf-8"))


def descifrar_credenciales(blob: bytes | memoryview | None) -> dict[str, str]:
    if not blob:
        return {}
    try:
        raw = Fernet(_clave_fernet()).decrypt(bytes(blob))
        data = json.loads(raw.decode("utf-8"))
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (InvalidToken, json.JSONDecodeError, TypeError, ValueError):
        return {}


def enmascarar(valor: str | None) -> str | None:
    if not valor:
        return None
    texto = str(valor).strip()
    if len(texto) < 4:
        return "••••"
    return "••••" + texto[-4:]


def ultimos4(valor: str | None) -> str | None:
    if not valor:
        return None
    texto = re.sub(r"\s+", "", str(valor).strip())
    if len(texto) < 4:
        return texto[-4:] if texto else None
    return texto[-4:]


def webhook_path(proveedor: str) -> str:
    return f"/api/v1/public/webhooks/pasarelas/{proveedor}"


def _validar_formato_credenciales(proveedor: str, creds: dict[str, str]) -> list[str]:
    """Reglas mínimas de presencia/formato; no llama al proveedor real."""
    problemas: list[str] = []
    esperados = CAMPOS_POR_PROVEEDOR.get(proveedor, ())
    for campo in esperados:
        val = (creds.get(campo) or "").strip()
        if not val:
            problemas.append(f"falta {campo}")
            continue
        if len(val) < 6:
            problemas.append(f"{campo} demasiado corto")
        if campo in ("api_key", "api_secret", "access_token", "secret") and " " in val:
            problemas.append(f"{campo} no debe tener espacios")
    return problemas


class Pasarelas(Nucleo):
    def listar(self, actor: Actor, empresa_id: str, *, base_url: str = "") -> dict:
        actor.exigir("ver_pasarelas", empresa_id, None)
        self._asegurar_filas(empresa_id)
        politica = self.c.execute(
            "SELECT pago_online_obligatorio FROM pasarelas_politica WHERE empresa_id = %s",
            (empresa_id,),
        ).fetchone()
        filas = self.c.execute(
            "SELECT proveedor, activa, entorno, prioridad, comercio_id, api_key_ultimos4, secret_ultimos4, "
            "tiene_credenciales, ultimo_webhook_en, ultimo_webhook_ok, ultimo_webhook_detalle, actualizado_en "
            "FROM pasarelas_pago WHERE empresa_id = %s ORDER BY prioridad, proveedor",
            (empresa_id,),
        ).fetchall()
        pasarelas = []
        for fila in filas:
            (prov, activa, entorno, prioridad, comercio, ak4, sk4, tiene, wh_en, wh_ok, wh_det, act_en) = fila
            path = webhook_path(prov)
            pasarelas.append({
                "proveedor": prov,
                "nombre": NOMBRES_UI[prov],
                "activa": activa,
                "entorno": entorno,
                "prioridad": prioridad,
                "comercio_id": comercio,
                "api_key_enmascarada": ("••••" + ak4) if ak4 else None,
                "secret_enmascarado": ("••••" + sk4) if sk4 else None,
                "tiene_credenciales": bool(tiene),
                "webhook_url": (base_url.rstrip("/") + path) if base_url else path,
                "webhook_path": path,
                "ultimo_webhook_en": wh_en.isoformat() if wh_en else None,
                "ultimo_webhook_ok": wh_ok,
                "ultimo_webhook_detalle": wh_det,
                "actualizado_en": act_en.isoformat() if act_en else None,
            })
        return {
            "pago_online_obligatorio": bool(politica[0]) if politica else True,
            "pasarelas": pasarelas,
        }

    def configurar(self, actor: Actor, empresa_id: str, proveedor: str, datos: dict,
                   *, clave: str | None = None, base_url: str = "") -> dict:
        actor.exigir("configurar_pasarelas", empresa_id, None)
        if proveedor not in PROVEEDORES:
            raise TransicionInvalida("pasarela no reconocida")
        self._asegurar_filas(empresa_id)

        def operacion():
            fila = self.c.execute(
                "SELECT activa, entorno, prioridad, comercio_id, secreto_cifrado, tiene_credenciales "
                "FROM pasarelas_pago WHERE empresa_id = %s AND proveedor = %s FOR UPDATE",
                (empresa_id, proveedor),
            ).fetchone()
            if fila is None:
                raise NoEncontrado("pasarela no encontrada")
            activa, entorno, prioridad, comercio, blob, tiene = fila
            if "activa" in datos:
                if not isinstance(datos["activa"], bool):
                    raise TransicionInvalida("activa debe ser verdadero o falso")
                activa = datos["activa"]
            if "entorno" in datos:
                if datos["entorno"] not in ENTORNOS:
                    raise TransicionInvalida("el entorno debe ser sandbox o produccion")
                entorno = datos["entorno"]
            if "prioridad" in datos:
                p = datos["prioridad"]
                if not isinstance(p, int) or isinstance(p, bool) or not 1 <= p <= 999:
                    raise TransicionInvalida("prioridad inválida")
                prioridad = p
            if "comercio_id" in datos:
                comercio = (str(datos["comercio_id"]).strip() or None) if datos["comercio_id"] is not None else None

            creds = descifrar_credenciales(blob)
            nuevas = datos.get("credenciales")
            ak4 = sk4 = None
            if nuevas is not None:
                if not isinstance(nuevas, dict):
                    raise TransicionInvalida("credenciales inválidas")
                permitidos = set(CAMPOS_POR_PROVEEDOR[proveedor])
                if set(nuevas) - permitidos:
                    raise TransicionInvalida("campo de credencial no admitido para esta pasarela")
                for k, v in nuevas.items():
                    if v in (None, ""):
                        continue
                    if not isinstance(v, str):
                        raise TransicionInvalida("las credenciales deben ser texto")
                    creds[k] = v.strip()
                problemas = _validar_formato_credenciales(proveedor, creds)
                if problemas and any(creds.get(c) for c in CAMPOS_POR_PROVEEDOR[proveedor]):
                    # Solo exige formato completo si se envió al menos un secreto.
                    if all(creds.get(c) for c in CAMPOS_POR_PROVEEDOR[proveedor]):
                        if problemas:
                            raise CredencialesIncompletas("; ".join(problemas))
                blob = cifrar_credenciales(creds) if creds else None
                tiene = bool(creds) and all(creds.get(c) for c in CAMPOS_POR_PROVEEDOR[proveedor])
                # Últimos 4 de los campos secretos principales
                secreto_ref = creds.get("api_secret") or creds.get("access_token") or creds.get("secret")
                key_ref = creds.get("api_key") or creds.get("public_key") or creds.get("comercio_id") or creds.get("commerce_code")
                ak4 = ultimos4(key_ref)
                sk4 = ultimos4(secreto_ref)
            else:
                previo = self.c.execute(
                    "SELECT api_key_ultimos4, secret_ultimos4 FROM pasarelas_pago "
                    "WHERE empresa_id = %s AND proveedor = %s", (empresa_id, proveedor),
                ).fetchone()
                ak4, sk4 = (previo[0], previo[1]) if previo else (None, None)

            self.c.execute(
                "UPDATE pasarelas_pago SET activa = %s, entorno = %s, prioridad = %s, comercio_id = %s, "
                "api_key_ultimos4 = COALESCE(%s, api_key_ultimos4), secret_ultimos4 = COALESCE(%s, secret_ultimos4), "
                "secreto_cifrado = COALESCE(%s, secreto_cifrado), tiene_credenciales = %s, "
                "webhook_url_path = %s, actualizado_en = clock_timestamp(), actualizado_por = %s "
                "WHERE empresa_id = %s AND proveedor = %s",
                (activa, entorno, prioridad, comercio, ak4, sk4, blob, tiene,
                 webhook_path(proveedor), actor.usuario_id, empresa_id, proveedor),
            )
            self.c.execute(
                "INSERT INTO pasarelas_auditoria (empresa_id, proveedor, actor_id, accion, detalle) "
                "VALUES (%s, %s, %s, 'configurar', %s)",
                (empresa_id, proveedor, actor.usuario_id,
                 json.dumps({"activa": activa, "entorno": entorno, "prioridad": prioridad,
                             "credenciales_actualizadas": nuevas is not None, "tiene_credenciales": tiene},
                            ensure_ascii=False)),
            )
            self._auditar(actor, empresa_id, None, "configurar_pasarela", "pasarela", proveedor,
                          datos={"activa": activa, "entorno": entorno, "credenciales": nuevas is not None})
            return self.listar(actor, empresa_id, base_url=base_url)

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "configurar_pasarela",
                                  {"proveedor": proveedor, "datos": _sin_secretos_digest(datos)}, operacion)

    def actualizar_politica(self, actor: Actor, empresa_id: str, pago_online_obligatorio: bool,
                            *, clave: str | None = None) -> dict:
        actor.exigir("configurar_pasarelas", empresa_id, None)
        if not isinstance(pago_online_obligatorio, bool):
            raise TransicionInvalida("pago_online_obligatorio debe ser verdadero o falso")

        def operacion():
            self.c.execute(
                "INSERT INTO pasarelas_politica (empresa_id, pago_online_obligatorio, actualizado_por) "
                "VALUES (%s, %s, %s) ON CONFLICT (empresa_id) DO UPDATE SET "
                "pago_online_obligatorio = EXCLUDED.pago_online_obligatorio, "
                "actualizado_en = clock_timestamp(), actualizado_por = EXCLUDED.actualizado_por",
                (empresa_id, pago_online_obligatorio, actor.usuario_id),
            )
            self._auditar(actor, empresa_id, None, "configurar_politica_pasarelas", "pasarela", "politica",
                          datos={"pago_online_obligatorio": pago_online_obligatorio})
            return {"pago_online_obligatorio": pago_online_obligatorio}

        with self.c.transaction():
            return self._ejecutar(actor, empresa_id, clave, "configurar_politica_pasarelas",
                                  {"pago_online_obligatorio": pago_online_obligatorio}, operacion)

    def probar(self, actor: Actor, empresa_id: str, proveedor: str) -> dict:
        """Valida formato, presencia de credenciales y 'salud' local sin exponer secretos."""
        actor.exigir("configurar_pasarelas", empresa_id, None)
        if proveedor not in PROVEEDORES:
            raise TransicionInvalida("pasarela no reconocida")
        self._asegurar_filas(empresa_id)
        fila = self.c.execute(
            "SELECT activa, entorno, tiene_credenciales, secreto_cifrado FROM pasarelas_pago "
            "WHERE empresa_id = %s AND proveedor = %s",
            (empresa_id, proveedor),
        ).fetchone()
        if fila is None:
            raise NoEncontrado("pasarela no encontrada")
        activa, entorno, tiene, blob = fila
        creds = descifrar_credenciales(blob)
        problemas = _validar_formato_credenciales(proveedor, creds)
        ok = bool(tiene) and not problemas and bool(creds)
        detalle = "configuración lista para sandbox" if ok and entorno == "sandbox" else (
            "configuración lista" if ok else "; ".join(problemas) or "faltan credenciales"
        )
        self.c.execute(
            "INSERT INTO pasarelas_auditoria (empresa_id, proveedor, actor_id, accion, detalle) "
            "VALUES (%s, %s, %s, 'probar', %s)",
            (empresa_id, proveedor, actor.usuario_id,
             json.dumps({"ok": ok, "entorno": entorno, "activa": activa}, ensure_ascii=False)),
        )
        return {
            "proveedor": proveedor,
            "ok": ok,
            "activa": activa,
            "entorno": entorno,
            "tiene_credenciales": bool(tiene),
            "detalle": detalle,
            # Nunca devolver secretos ni el blob.
        }

    def pago_online_obligatorio(self, empresa_id: str) -> bool:
        fila = self.c.execute(
            "SELECT pago_online_obligatorio FROM pasarelas_politica WHERE empresa_id = %s",
            (empresa_id,),
        ).fetchone()
        return bool(fila[0]) if fila else True

    def recibir_webhook(self, empresa_id: str, proveedor: str, cuerpo: bytes,
                        firma: str | None) -> dict:
        """Receptor controlado: valida proveedor, activación y firma HMAC; nunca 404."""
        if proveedor not in PROVEEDORES:
            raise TransicionInvalida("proveedor de pasarela no admitido")
        self._asegurar_filas(empresa_id)
        fila = self.c.execute(
            "SELECT activa, tiene_credenciales, secreto_cifrado FROM pasarelas_pago "
            "WHERE empresa_id = %s AND proveedor = %s",
            (empresa_id, proveedor),
        ).fetchone()
        if fila is None:
            raise TransicionInvalida("proveedor de pasarela no admitido")
        activa, tiene, blob = fila
        if not activa:
            self._rechazar_webhook(empresa_id, proveedor, "pasarela inactiva")
            raise PermissionError("pasarela inactiva")
        if not firma or not str(firma).strip():
            self._rechazar_webhook(empresa_id, proveedor, "firma ausente")
            raise PermissionError("firma ausente")
        creds = descifrar_credenciales(blob)
        secreto = (
            creds.get("api_secret") or creds.get("access_token") or creds.get("secret") or ""
        ).strip()
        if not secreto or not tiene:
            self._rechazar_webhook(empresa_id, proveedor, "sin credenciales")
            raise PermissionError("pasarela sin credenciales para verificar firma")
        esperada = hmac.new(secreto.encode("utf-8"), cuerpo or b"", hashlib.sha256).hexdigest()
        recibida = str(firma).strip()
        if recibida.lower().startswith("sha256="):
            recibida = recibida.split("=", 1)[1].strip()
        if not hmac.compare_digest(esperada, recibida):
            self._rechazar_webhook(empresa_id, proveedor, "firma inválida")
            raise PermissionError("firma inválida")
        self._registrar_webhook(empresa_id, proveedor, ok=True, detalle="recibido")
        return {"ok": True, "proveedor": proveedor, "recibido": True}

    def _registrar_webhook(self, empresa_id: str, proveedor: str, *, ok: bool, detalle: str) -> None:
        """Solo un webhook con firma VÁLIDA actualiza «último webhook»: ese dato lo ve el administrador como señal de que la pasarela
        está conectada, y cualquiera que conozca la URL pública podría pisarlo con peticiones sin firma."""
        self.c.execute(
            "UPDATE pasarelas_pago SET ultimo_webhook_en = clock_timestamp(), "
            "ultimo_webhook_ok = %s, ultimo_webhook_detalle = %s WHERE empresa_id = %s AND proveedor = %s",
            (ok, detalle[:240], empresa_id, proveedor),
        )
        self._auditar_webhook(empresa_id, proveedor, ok, detalle)

    def _rechazar_webhook(self, empresa_id: str, proveedor: str, detalle: str) -> None:
        """Un webhook rechazado deja auditoría, pero NO toca `ultimo_webhook_*`."""
        self._auditar_webhook(empresa_id, proveedor, False, detalle)

    def _auditar_webhook(self, empresa_id: str, proveedor: str, ok: bool, detalle: str) -> None:
        self.c.execute(
            "INSERT INTO pasarelas_auditoria (empresa_id, proveedor, actor_id, accion, detalle) "
            "VALUES (%s, %s, NULL, 'webhook', %s)",
            (empresa_id, proveedor, json.dumps({"ok": ok, "detalle": detalle}, ensure_ascii=False)),
        )

    def _asegurar_filas(self, empresa_id: str) -> None:
        self.c.execute(
            "INSERT INTO pasarelas_politica (empresa_id) VALUES (%s) ON CONFLICT DO NOTHING",
            (empresa_id,),
        )
        for i, prov in enumerate(PROVEEDORES, start=1):
            self.c.execute(
                "INSERT INTO pasarelas_pago (empresa_id, proveedor, prioridad, webhook_url_path) "
                "VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
                (empresa_id, prov, i * 10, webhook_path(prov)),
            )


def _sin_secretos_digest(datos: dict) -> dict:
    """Cuerpo de idempotencia sin material secreto."""
    if not isinstance(datos, dict):
        return {}
    out: dict[str, Any] = {}
    for k, v in datos.items():
        if k == "credenciales":
            out[k] = {"actualizadas": True} if v else None
        elif k in _SECRETOS_CLAVE:
            continue
        else:
            out[k] = v
    return out
