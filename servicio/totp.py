"""TOTP (RFC 6238) con biblioteca estándar: compatible con Google Authenticator.

No hay servicio externo ni clave de API: el secreto base32 lo genera este
módulo y la app del teléfono solo lo guarda. Ventana de tolerancia: el paso
actual y el anterior (desfase de reloj), nunca el siguiente.
"""
import base64
import hashlib
import hmac
import os
import struct
import time
from urllib.parse import quote

PASO_SEGUNDOS = 30
DIGITOS = 6


def generar_secreto(entropia: int = 20) -> str:
    """Secreto base32 sin padding, listo para otpauth:// y para la app."""
    return base64.b32encode(os.urandom(entropia)).decode("ascii").rstrip("=")


def _a_bytes(secreto: str) -> bytes:
    return base64.b32decode(secreto.upper() + "=" * (-len(secreto) % 8))


def codigo(secreto: str, en_segundos: int | None = None, digitos: int = DIGITOS) -> str:
    t = int(time.time()) if en_segundos is None else en_segundos
    contador = struct.pack(">Q", t // PASO_SEGUNDOS)
    resumen = hmac.new(_a_bytes(secreto), contador, hashlib.sha1).digest()
    desplazamiento = resumen[-1] & 0x0F
    valor = struct.unpack(">I", resumen[desplazamiento : desplazamiento + 4])[0] & 0x7FFFFFFF
    return str(valor % 10**digitos).zfill(digitos)


def paso_verificado(secreto: str, codigo_usuario: str, pasos_atras: int = 1) -> int | None:
    """Paso de 30 s (contador RFC 6238) del código si es válido; None si no.

    Permite al llamador rechazar la reutilización del mismo código
    (SA-TOTP-01, RFC 6238 §5.2)."""
    codigo_usuario = (codigo_usuario or "").strip().replace(" ", "")
    ahora = int(time.time())
    for atras in range(pasos_atras + 1):
        instante = ahora - atras * PASO_SEGUNDOS
        if hmac.compare_digest(codigo(secreto, instante), codigo_usuario):
            return instante // PASO_SEGUNDOS
    return None


def verificar(secreto: str, codigo_usuario: str, pasos_atras: int = 1) -> bool:
    return paso_verificado(secreto, codigo_usuario, pasos_atras) is not None


def uri_de_alta(secreto: str, usuario: str, emisor: str = "Fadwa") -> str:
    """URI otpauth que Google Authenticator escanea (o se teclea a mano)."""
    return (
        f"otpauth://totp/{quote(emisor)}:{quote(usuario)}"
        f"?secret={secreto}&issuer={quote(emisor)}"
    )


# --- Códigos de respaldo de un solo uso (formato XXXX-XXXX) -----------------

_ALFABETO_RESPALDO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O/1/I
CANTIDAD_CODIGOS_RESPALDO = 8


def normalizar_codigo_respaldo(codigo: str | None) -> str:
    """Quita espacios/guiones y deja A-Z0-9 en mayúsculas."""
    crudo = (codigo or "").strip().upper().replace(" ", "").replace("-", "")
    return crudo


def formatear_codigo_respaldo(codigo_plano: str) -> str:
    limpio = normalizar_codigo_respaldo(codigo_plano)
    if len(limpio) != 8:
        return limpio
    return f"{limpio[:4]}-{limpio[4:]}"


def generar_codigos_respaldo(cantidad: int = CANTIDAD_CODIGOS_RESPALDO) -> list[str]:
    """Genera N códigos en claro (XXXX-XXXX). Solo se muestran una vez."""
    out: list[str] = []
    for _ in range(cantidad):
        bruto = "".join(_ALFABETO_RESPALDO[b % len(_ALFABETO_RESPALDO)] for b in os.urandom(8))
        out.append(formatear_codigo_respaldo(bruto))
    return out


def hash_codigo_respaldo(codigo: str, sal: bytes | None = None) -> str:
    """HMAC-SHA256 del código normalizado. `sal` fija el pepper del despliegue."""
    pepper = sal if sal is not None else (os.environ.get("TOTP_RESPALDO_PEPPER") or "fadwa-totp-respaldo").encode()
    material = normalizar_codigo_respaldo(codigo).encode("ascii")
    return hmac.new(pepper, material, hashlib.sha256).hexdigest()


def parece_codigo_respaldo(codigo: str | None) -> bool:
    """True si el texto parece un código de respaldo (no un TOTP de 6 dígitos)."""
    limpio = normalizar_codigo_respaldo(codigo)
    if len(limpio) != 8:
        return False
    return limpio.isalnum() and not limpio.isdigit()
