"""QR de mesa con token opaco y PIN de presencia.

El QR no lleva el id de la mesa ni nada legible: lleva un token aleatorio de 256 bits. Platform guarda solo su HMAC y
resuelve la mesa por esa huella. Además cada mesa tiene un PIN de 4 dígitos (guardado solo como HMAC). Un pedido con
mesa exige las dos cosas. Nada de este módulo imprime ni registra el token, el PIN ni el secreto.

Bloqueo anti-abuso (defensa en profundidad):
- 5 fallos de PIN desde la misma IP sobre una mesa → bloquea esa IP para esa mesa 10 min (no la mesa entera).
- ≥3 IPs distintas con ≥12 fallos acumulados en 10 min sobre la misma mesa → circuit breaker 15 min
  (auto-recupera al vencer `bloqueada_hasta`, sin desbloqueo manual).
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time

from ..core.permisos import NoEncontrado
from . import eventos_seguridad

VIGENCIA_DIAS = 180
MAX_FALLOS_IP = 5
MAX_FALLOS_MESA_DISTRIBUIDO = 12
MIN_IPS_DISTINTAS = 3
BLOQUEO_SEGUNDOS = 600  # ventana de fallos PIN / IP (10 min)
CIRCUIT_BREAKER_SEGUNDOS = 900  # bloqueo autónomo de mesa (15 min)
SECRETO_MIN = 32
_PIN = re.compile(r"^\d{4}$")


class ErrorPublico(Exception):
    """Error de negocio de la API pública: lleva estado HTTP y código estable (nunca detalle interno)."""

    estado = 422
    codigo = "error"

    def __init__(self, mensaje: str = ""):
        super().__init__(mensaje or self.codigo)
        self.mensaje = mensaje or self.codigo


class QrInvalido(ErrorPublico):
    estado, codigo = 422, "qr_invalido"


class QrCerrado(ErrorPublico):
    estado, codigo = 409, "qr_cerrado"


class PinIncorrecto(ErrorPublico):
    estado, codigo = 422, "pin_incorrecto"


class PinBloqueadoIp(ErrorPublico):
    estado, codigo = 429, "pin_bloqueado_ip"


class MesaBloqueada(ErrorPublico):
    estado, codigo = 429, "mesa_bloqueada"


class MesaOcupada(ErrorPublico):
    estado, codigo = 409, "mesa_ocupada"


class MesaInactiva(ErrorPublico):
    estado, codigo = 409, "mesa_inactiva"


class MontoExcedido(ErrorPublico):
    estado, codigo = 422, "monto_excedido"


class GeoBloqueado(ErrorPublico):
    estado, codigo = 403, "geo_bloqueado"


class SaturacionSucursal(ErrorPublico):
    estado, codigo = 429, "saturacion_sucursal"


class QrNoConfigurado(ErrorPublico):
    estado, codigo = 503, "qr_no_configurado"


def _exigir_secreto(secreto: str | None) -> bytes:
    if not secreto or len(secreto) < SECRETO_MIN:
        raise QrNoConfigurado("MESA_QR_SECRET no está configurado (mínimo 32 caracteres)")
    return secreto.encode("utf-8")


def nuevo_token() -> str:
    """Token de QR: 256 bits aleatorios, sin contenido legible (no revela empresa, sucursal ni mesa)."""
    return secrets.token_urlsafe(32)


def hash_token(secreto: str | None, token: str) -> str:
    """Huella del token. En la base solo se guarda esto: una filtración de la tabla no entrega QR válidos."""
    return hmac.new(_exigir_secreto(secreto), f"tok|{token}".encode("utf-8"), hashlib.sha256).hexdigest()


def _hash_pin(secreto: str | None, empresa: str, sucursal: str, mesa: str, epoca: int, pin: str) -> str:
    clave = _exigir_secreto(secreto)
    return hmac.new(clave, f"pin|{empresa}|{sucursal}|{mesa}|{epoca}|{pin}".encode("utf-8"), hashlib.sha256).hexdigest()


def emitir(n, secreto, actor, empresa: str, sucursal: str, mesa: str, dias: int = VIGENCIA_DIAS) -> dict:
    """Emite (o rota) el QR de una mesa: sube la época, crea PIN nuevo y devuelve token y PIN UNA vez."""
    actor.exigir("rotar_qr_mesa", empresa, sucursal)
    _exigir_secreto(secreto)
    if n.c.execute("SELECT 1 FROM mesas WHERE empresa_id = %s AND sucursal_id = %s AND id = %s", (empresa, sucursal, mesa)).fetchone() is None:
        raise NoEncontrado("recurso no encontrado")
    pin = f"{secrets.randbelow(10000):04d}"
    token = nuevo_token()
    huella = hash_token(secreto, token)
    expira = int(time.time()) + dias * 86400
    with n.c.transaction():
        previa = n.c.execute("SELECT epoca FROM mesas_qr WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s FOR UPDATE",
                             (empresa, sucursal, mesa)).fetchone()
        epoca = (previa[0] + 1) if previa else 1
        pin_hash = _hash_pin(secreto, empresa, sucursal, mesa, epoca, pin)
        if previa:
            n.c.execute("UPDATE mesas_qr SET epoca = %s, pin_hash = %s, token_hash = %s, expira_en = to_timestamp(%s), activo = true, "
                        "fallos = 0, bloqueada_hasta = NULL, actualizado_por = %s, actualizado_en = clock_timestamp() "
                        "WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s",
                        (epoca, pin_hash, huella, expira, actor.usuario_id, empresa, sucursal, mesa))
        else:
            n.c.execute("INSERT INTO mesas_qr (empresa_id, sucursal_id, mesa_id, epoca, pin_hash, token_hash, expira_en, actualizado_por) "
                        "VALUES (%s, %s, %s, %s, %s, %s, to_timestamp(%s), %s)",
                        (empresa, sucursal, mesa, epoca, pin_hash, huella, expira, actor.usuario_id))
        n._auditar(actor, empresa, sucursal, "emitir_qr_mesa", "mesa", mesa, datos={"epoca": epoca, "vigencia_dias": dias})
    return {"mesa_id": mesa, "epoca": epoca, "token": token, "pin": pin, "expira": expira}


def cambiar_canal(n, actor, empresa: str, sucursal: str, mesa: str, activo: bool) -> dict:
    """Cierra o reabre el canal QR de una mesa (caja, administración, gerencia). Idempotente."""
    actor.exigir("cerrar_canal_qr", empresa, sucursal)
    with n.c.transaction():
        fila = n.c.execute("UPDATE mesas_qr SET activo = %s, actualizado_por = %s, actualizado_en = clock_timestamp() "
                           "WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s RETURNING epoca",
                           (activo, actor.usuario_id, empresa, sucursal, mesa)).fetchone()
        if fila is None:
            raise NoEncontrado("recurso no encontrado")
        n._auditar(actor, empresa, sucursal, "abrir_canal_qr" if activo else "cerrar_canal_qr", "mesa", mesa)
    return {"mesa_id": mesa, "canal_qr": "abierto" if activo else "cerrado"}


def gestionar(n, secreto, actor, empresa: str, sucursal: str, mesa: str, accion: str) -> dict:
    if accion == "emitir":
        return emitir(n, secreto, actor, empresa, sucursal, mesa)
    if accion in ("cerrar", "abrir"):
        return cambiar_canal(n, actor, empresa, sucursal, mesa, accion == "abrir")
    from ..cafeteria.operacion import TransicionInvalida
    raise TransicionInvalida("acción desconocida: usa emitir, cerrar o abrir")


# Compatibilidad con tests antiguos que referencian MAX_FALLOS
MAX_FALLOS = MAX_FALLOS_IP


def _clave_pin_ip(empresa: str, sucursal: str, mesa: str, ip: str) -> str:
    return f"pinfail:ip:{empresa}:{sucursal}:{mesa}:{ip}"


def _clave_pin_mesa(empresa: str, sucursal: str, mesa: str) -> str:
    return f"pinfail:mesa:{empresa}:{sucursal}:{mesa}"


def _clave_pin_ips_mesa(empresa: str, sucursal: str, mesa: str, ip: str) -> str:
    return f"pinfail:ips:{empresa}:{sucursal}:{mesa}:{ip}"


def _ip_bloqueada_para_mesa(conexion, empresa: str, sucursal: str, mesa: str, ip: str) -> bool:
    """True si esta IP ya acumuló MAX_FALLOS_IP fallos en la ventana de 10 min."""
    clave = _clave_pin_ip(empresa, sucursal, mesa, ip or "desconocida")
    conteo = eventos_seguridad.leer_conteo_tasa(conexion, clave, ventana_s=BLOQUEO_SEGUNDOS)
    return conteo >= MAX_FALLOS_IP


def _registrar_fallo_pin(conexion, empresa: str, sucursal: str, mesa: str, ip: str) -> str:
    """Registra fallo y decide: pin_bloqueado_ip | mesa_bloqueada | pin_incorrecto."""
    ip_k = ip or "desconocida"
    # Contador por (IP, mesa)
    ok, _ = eventos_seguridad.incrementar_tasa(
        conexion, _clave_pin_ip(empresa, sucursal, mesa, ip_k),
        ventana_s=BLOQUEO_SEGUNDOS, maximo=10_000,
    )
    # Contador global de la mesa
    eventos_seguridad.incrementar_tasa(
        conexion, _clave_pin_mesa(empresa, sucursal, mesa),
        ventana_s=BLOQUEO_SEGUNDOS, maximo=10_000,
    )
    # Marca de IP distinta (conteo 1 por IP en la ventana)
    eventos_seguridad.incrementar_tasa(
        conexion, _clave_pin_ips_mesa(empresa, sucursal, mesa, ip_k),
        ventana_s=BLOQUEO_SEGUNDOS, maximo=1,
    )

    fallos_ip = eventos_seguridad.leer_conteo_tasa(
        conexion, _clave_pin_ip(empresa, sucursal, mesa, ip_k), ventana_s=BLOQUEO_SEGUNDOS,
    )
    fallos_mesa = eventos_seguridad.leer_conteo_tasa(
        conexion, _clave_pin_mesa(empresa, sucursal, mesa), ventana_s=BLOQUEO_SEGUNDOS,
    )

    # IPs distintas: contar claves pinfail:ips:… con conteo > 0 en la ventana
    ips_distintas = 0
    try:
        prefijo = f"pinfail:ips:{empresa}:{sucursal}:{mesa}:"
        bucket = int(time.time()) // BLOQUEO_SEGUNDOS
        fila = conexion.execute(
            "SELECT COUNT(DISTINCT clave) FROM limites_tasa_publico "
            "WHERE clave LIKE %s AND ventana_inicio >= %s AND conteo > 0",
            (prefijo + "%", bucket - 1),
        ).fetchone()
        ips_distintas = int(fila[0]) if fila else 0
    except Exception:
        # Fallback memoria: no tenemos enumeración fácil; estimar por fallos_mesa
        ips_distintas = 1 if fallos_ip else 0

    if fallos_mesa >= MAX_FALLOS_MESA_DISTRIBUIDO and ips_distintas >= MIN_IPS_DISTINTAS:
        conexion.execute(
            "UPDATE mesas_qr SET fallos = 0, "
            "bloqueada_hasta = clock_timestamp() + make_interval(secs => %s) "
            "WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s",
            (CIRCUIT_BREAKER_SEGUNDOS, empresa, sucursal, mesa),
        )
        eventos_seguridad.registrar_evento(
            conexion,
            tipo="circuit_breaker_mesa",
            ip=ip_k,
            sucursal_id=sucursal,
            mesa_id=mesa,
            detalle=(
                f"circuit breaker autónomo: {fallos_mesa} fallos / "
                f"{ips_distintas} IPs en 10 min → bloqueo 15 min"
            ),
            puntaje=fallos_mesa,
            bloqueado=True,
            severidad="critica",
            evaluar_autoban=False,
        )
        return "mesa_bloqueada"

    if fallos_ip >= MAX_FALLOS_IP:
        return "pin_bloqueado_ip"

    return "pin_incorrecto"


def verificar(
    conexion,
    secreto,
    empresa: str,
    sucursal_publica: str,
    token: str,
    pin: str,
    *,
    ip: str | None = None,
) -> str:
    """Comprueba token + PIN de un pedido con mesa y devuelve el id de mesa.

    Los fallos de PIN se cuentan por (IP, mesa) primero; el bloqueo de mesa
    solo ocurre ante un ataque distribuido.
    """
    fila = conexion.execute(
        "SELECT empresa_id, sucursal_id, mesa_id, epoca, pin_hash, activo, bloqueada_hasta > clock_timestamp(), "
        "expira_en < clock_timestamp() FROM mesas_qr WHERE token_hash = %s", (hash_token(secreto, token),)).fetchone()
    if fila is None:  # token inventado, rotado o nunca emitido: mismo error para no dar pistas
        raise QrInvalido("QR no válido")
    e, s, mesa, epoca = fila[0], fila[1], fila[2], fila[3]
    if e != empresa or s != sucursal_publica:
        raise QrInvalido("QR no válido")
    if fila[7]:
        raise QrInvalido("QR vencido")
    if not fila[5]:
        raise QrCerrado("El canal QR de esta mesa está cerrado")
    if fila[6]:
        raise MesaBloqueada("Mesa bloqueada por intentos fallidos")

    ip_k = ip or "desconocida"
    if _ip_bloqueada_para_mesa(conexion, e, s, mesa, ip_k):
        raise PinBloqueadoIp(
            "demasiados intentos de PIN desde tu conexión; espera 10 minutos"
        )

    if not _PIN.match(pin or "") or not hmac.compare_digest(_hash_pin(secreto, e, s, mesa, epoca, pin), fila[4]):
        resultado = _registrar_fallo_pin(conexion, e, s, mesa, ip_k)
        if resultado == "mesa_bloqueada":
            raise MesaBloqueada("Mesa bloqueada por intentos fallidos")
        if resultado == "pin_bloqueado_ip":
            raise PinBloqueadoIp(
                "demasiados intentos de PIN desde tu conexión; espera 10 minutos"
            )
        raise PinIncorrecto("PIN incorrecto")
    conexion.execute(
        "UPDATE mesas_qr SET fallos = 0 WHERE empresa_id = %s AND sucursal_id = %s AND mesa_id = %s AND fallos > 0",
        (e, s, mesa),
    )
    # Reinicia el contador de fallos de esta IP para la mesa (acierto limpia su ventana).
    try:
        conexion.execute(
            "DELETE FROM limites_tasa_publico WHERE clave = %s",
            (_clave_pin_ip(e, s, mesa, ip_k),),
        )
    except Exception:
        pass
    return mesa
