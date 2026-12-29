"""Seguridad del servicio: claves argon2id, sesiones server-side y regla de empresa.

- La clave nunca se guarda ni viaja en claro: solo hash argon2id.
- El administrador inicial nace de variables de entorno al arrancar
  (spec-api-v1); ningún SQL del repositorio lleva credenciales.
- La regla 403 se resuelve antes que cualquier existencia: una sesión de otra
  empresa recibe el mismo rechazo con o sin recurso.
"""
import logging
import threading
import time
import uuid
from dataclasses import dataclass

import psycopg
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from . import roles, totp

_HASHER = PasswordHasher(type=Type.ID)
_log_auditoria = logging.getLogger("servicio.auditoria")


class ErrorPermiso(Exception):
    """403: la sesión no pertenece a la empresa del recurso."""


@dataclass(frozen=True)
class SesionActiva:
    sid: str
    usuario_id: str
    empresa_id: str
    rol: str
    nombre: str


_SENUELO: list[str] = []


def _hash_senuelo() -> str:
    """Hash argon2id de una clave aleatoria, calculado una vez por proceso."""
    if not _SENUELO:
        _SENUELO.append(_HASHER.hash(uuid.uuid4().hex))
    return _SENUELO[0]


def hashear_clave(clave: str) -> str:
    return _HASHER.hash(clave)


def verificar_clave(hash_guardado: str, clave: str) -> bool:
    try:
        return _HASHER.verify(hash_guardado, clave)
    except (VerifyMismatchError, InvalidHashError):
        return False


def crear_usuario(conexion: psycopg.Connection, empresa_id: str, nombre: str, rol: str, clave: str,
                  email: str | None = None) -> str:
    usuario_id = f"USR-{uuid.uuid4().hex}"
    conexion.execute(
        "INSERT INTO usuarios (id, empresa_id, nombre, rol, clave_hash, email) VALUES (%s, %s, %s, %s, %s, %s)",
        (usuario_id, empresa_id, nombre, rol, hashear_clave(clave), email),
    )
    return usuario_id


def email_en_uso(conexion: psycopg.Connection, email: str, salvo_usuario: str | None = None) -> bool:
    return conexion.execute(
        "SELECT 1 FROM usuarios WHERE email = %s AND id IS DISTINCT FROM %s", (email, salvo_usuario)
    ).fetchone() is not None


def asegurar_empresa_para_usuarios(
    conexion: psycopg.Connection,
    empresa_id: str,
    *,
    nombre: str | None = None,
    rut: str | None = None,
    sintetica: bool = False,
) -> None:
    """Garantiza la fila en empresas antes de insertar usuarios (FK de 0147). No inventa RUT real:
    solo usa un RUT sintético si el ambiente está marcado como sintético."""
    if conexion.execute("SELECT 1 FROM empresas WHERE id = %s", (empresa_id,)).fetchone():
        return
    if not rut:
        if not sintetica:
            raise RuntimeError(
                f"la empresa {empresa_id} no existe y falta EMPRESA_RUT (o EMPRESA_ES_SINTETICA=1 en ambientes de prueba)"
            )
        rut = f"sintetico-{empresa_id}"[:40]
    conexion.execute(
        "INSERT INTO empresas (id, rut, razon_social) VALUES (%s, %s, %s)",
        (empresa_id, rut, nombre or "Cafetería Fadwa"),
    )


def asegurar_admin_inicial(
    conexion: psycopg.Connection,
    empresa_id: str,
    admin_usuario: str | None,
    admin_clave: str | None,
    *,
    empresa_nombre: str | None = None,
    empresa_rut: str | None = None,
    empresa_es_sintetica: bool = False,
) -> None:
    """Si no hay usuarios, crea el administrador desde variables de entorno."""
    (n_usuarios,) = conexion.execute("SELECT count(*) FROM usuarios").fetchone()
    if n_usuarios > 0:
        return
    if not admin_usuario or not admin_clave:
        raise RuntimeError(
            "la tabla usuarios está vacía y faltan ADMIN_USUARIO/ADMIN_CLAVE en el entorno"
        )
    asegurar_empresa_para_usuarios(
        conexion, empresa_id, nombre=empresa_nombre, rut=empresa_rut, sintetica=empresa_es_sintetica,
    )
    crear_usuario(conexion, empresa_id=empresa_id, nombre=admin_usuario, rol="administrador", clave=admin_clave)


def autenticar(conexion: psycopg.Connection, nombre: str, clave: str) -> tuple[str, str, str, bool] | None:
    fila = conexion.execute(
        "SELECT id, empresa_id, rol, clave_hash, totp_activado FROM usuarios "
        "WHERE nombre = %s AND activo = true",
        (nombre,),
    ).fetchone()
    if fila is None:
        # SA-ENUM-01: se paga el mismo argon2 que con un usuario real, así el
        # tiempo de respuesta no revela qué nombres existen.
        verificar_clave(_hash_senuelo(), clave)
        return None
    if not verificar_clave(fila[3], clave):
        return None
    return fila[0], fila[1], fila[2], fila[4]


def buscar_usuario_por_email(conexion: psycopg.Connection, email: str) -> tuple[str, str, str, str] | None:
    """Identidad vinculada a Google: (id, empresa_id, rol, nombre) o None.

    SEC-A01 (#326): solo cuentas activas; una baja debe comportarse como un
    email sin vínculo (el callback redirige a «cuenta_sin_vinculo» y no abre
    sesión), jamás como una cuenta recuperable."""
    fila = conexion.execute(
        "SELECT id, empresa_id, rol, nombre FROM usuarios WHERE email = %s AND activo = true", (email,)
    ).fetchone()
    if fila is None:
        return None
    return fila[0], fila[1], fila[2], fila[3]


def vincular_email(conexion: psycopg.Connection, nombre: str, email: str) -> None:
    """Asigna el email al usuario (arranque, desde ADMIN_EMAIL). No pisa a otro dueño."""
    dueno = conexion.execute(
        "SELECT nombre FROM usuarios WHERE email = %s", (email,)
    ).fetchone()
    if dueno is not None and dueno[0] != nombre:
        return
    conexion.execute(
        "UPDATE usuarios SET email = %s WHERE nombre = %s AND email IS DISTINCT FROM %s",
        (email, nombre, email),
    )


def crear_sesion(conexion: psycopg.Connection, usuario_id: str, empresa_id: str, horas_vigencia: int = 12) -> str:
    sid = uuid.uuid4().hex
    conexion.execute(
        "INSERT INTO sesiones (id, usuario_id, empresa_id, expira_en) VALUES (%s, %s, %s, now() + (%s || ' hours')::interval)",
        (sid, usuario_id, empresa_id, str(horas_vigencia)),
    )
    purgar_sesiones_viejas(conexion)
    return sid


DIAS_RETENCION_SESIONES = 30


def purgar_sesiones_viejas(conexion: psycopg.Connection, limite: int = 500) -> int:
    """Borra sesiones vencidas o revocadas hace más de 30 días (tope por llamada: el borrado nunca frena un inicio de sesión).

    La tabla solo crecía: cada inicio de sesión agregaba una fila y ninguna se borraba. Una sesión vencida ya no autentica
    (`obtener_sesion_activa` exige `expira_en > now()` y `revocada_en IS NULL`), así que borrarla no cambia ningún acceso."""
    return conexion.execute(
        "DELETE FROM sesiones WHERE id IN (SELECT id FROM sesiones WHERE "
        "COALESCE(revocada_en, expira_en) < now() - make_interval(days => %s) LIMIT %s)",
        (DIAS_RETENCION_SESIONES, limite),
    ).rowcount


def iniciar_alta_totp(conexion: psycopg.Connection, usuario_id: str) -> str:
    """Genera el secreto TOTP PENDIENTE: jamás toca el factor activo.

    SEC-A02 (#327): antes esta función escribía el secreto nuevo en la
    columna única y ponía totp_activado=false, dejando la cuenta sin 2FA
    hasta confirmar el reemplazo. La protección vigente se mantiene hasta
    que `activar_totp` mueve el pendiente a activo."""
    secreto = totp.generar_secreto()
    conexion.execute(
        "UPDATE usuarios SET totp_secreto_pendiente = %s WHERE id = %s",
        (secreto, usuario_id),
    )
    return secreto


def secreto_totp(conexion: psycopg.Connection, usuario_id: str) -> str | None:
    fila = conexion.execute(
        "SELECT totp_secreto FROM usuarios WHERE id = %s", (usuario_id,)
    ).fetchone()
    return fila[0] if fila else None


def secreto_totp_pendiente(conexion: psycopg.Connection, usuario_id: str) -> str | None:
    fila = conexion.execute(
        "SELECT totp_secreto_pendiente FROM usuarios WHERE id = %s", (usuario_id,)
    ).fetchone()
    return fila[0] if fila else None


def activar_totp(conexion: psycopg.Connection, usuario_id: str, paso: int | None = None) -> None:
    """Mueve el secreto pendiente a activo (idempotente tras verificar el código).

    SA-TOTP-01: `paso` es el del código de activación; queda consumido para
    que ese mismo código no abra sesión después."""
    conexion.execute(
        "UPDATE usuarios SET totp_secreto = totp_secreto_pendiente, "
        "totp_secreto_pendiente = NULL, totp_activado = TRUE, totp_ultimo_paso = %s WHERE id = %s",
        (paso, usuario_id),
    )


def consumir_totp(conexion: psycopg.Connection, usuario_id: str, codigo_usuario: str | None) -> bool:
    """Verifica el código contra el secreto activo y lo consume (SA-TOTP-01).

    Un código ya aceptado (mismo paso de 30 s o anterior) se rechaza: el
    UPDATE condicional es atómico, así dos logins simultáneos con el mismo
    código no abren dos sesiones.

    Si el texto parece un código de respaldo (XXXX-XXXX), se intenta consumir
    uno de un solo uso en `totp_codigos_respaldo`."""
    if not codigo_usuario:
        return False
    if totp.parece_codigo_respaldo(codigo_usuario):
        return consumir_codigo_respaldo(conexion, usuario_id, codigo_usuario)
    secreto = secreto_totp(conexion, usuario_id)
    if secreto is None:
        return False
    paso = totp.paso_verificado(secreto, codigo_usuario)
    if paso is None:
        # Último recurso: un respaldo pegado sin guion/formato ambiguo.
        if len(totp.normalizar_codigo_respaldo(codigo_usuario)) == 8:
            return consumir_codigo_respaldo(conexion, usuario_id, codigo_usuario)
        return False
    fila = conexion.execute(
        "UPDATE usuarios SET totp_ultimo_paso = %s WHERE id = %s "
        "AND (totp_ultimo_paso IS NULL OR totp_ultimo_paso < %s) RETURNING id",
        (paso, usuario_id, paso),
    ).fetchone()
    return fila is not None


def emitir_codigos_respaldo(conexion: psycopg.Connection, usuario_id: str) -> list[str]:
    """Invalida los códigos previos e inserta 8 nuevos. Devuelve el texto en claro una vez."""
    planos = totp.generar_codigos_respaldo()
    conexion.execute("DELETE FROM totp_codigos_respaldo WHERE usuario_id = %s", (usuario_id,))
    for plano in planos:
        conexion.execute(
            "INSERT INTO totp_codigos_respaldo (id, usuario_id, codigo_hash) VALUES (%s, %s, %s)",
            (str(uuid.uuid4()), usuario_id, totp.hash_codigo_respaldo(plano)),
        )
    return planos


def consumir_codigo_respaldo(conexion: psycopg.Connection, usuario_id: str, codigo: str) -> bool:
    """Marca usado_en = NOW() del primer hash coincidente aún libre. Atómico."""
    digest = totp.hash_codigo_respaldo(codigo)
    fila = conexion.execute(
        "UPDATE totp_codigos_respaldo SET usado_en = NOW() "
        "WHERE id = ("
        "  SELECT id FROM totp_codigos_respaldo "
        "  WHERE usuario_id = %s AND codigo_hash = %s AND usado_en IS NULL "
        "  LIMIT 1 FOR UPDATE"
        ") RETURNING id",
        (usuario_id, digest),
    ).fetchone()
    return fila is not None


def contar_codigos_respaldo_restantes(conexion: psycopg.Connection, usuario_id: str) -> int:
    (n,) = conexion.execute(
        "SELECT count(*) FROM totp_codigos_respaldo "
        "WHERE usuario_id = %s AND usado_en IS NULL",
        (usuario_id,),
    ).fetchone()
    return int(n)


def desactivar_totp(conexion: psycopg.Connection, usuario_id: str) -> None:
    conexion.execute(
        "UPDATE usuarios SET totp_activado = FALSE, totp_secreto = NULL, "
        "totp_secreto_pendiente = NULL, totp_ultimo_paso = NULL WHERE id = %s",
        (usuario_id,),
    )
    conexion.execute("DELETE FROM totp_codigos_respaldo WHERE usuario_id = %s", (usuario_id,))


def reautenticar_clave(conexion: psycopg.Connection, usuario_id: str, clave: str) -> bool:
    """SEC-A02 (#327): verifica la clave actual para operaciones sensibles
    del segundo factor (reemplazar/desactivar)."""
    fila = conexion.execute(
        "SELECT clave_hash FROM usuarios WHERE id = %s", (usuario_id,)
    ).fetchone()
    return fila is not None and verificar_clave(fila[0], clave)


def obtener_sesion_activa(conexion: psycopg.Connection, sid: str) -> SesionActiva | None:
    """SEC-A01 (#326): el JOIN exige `u.activo` — una baja mata las sesiones
    vivas aunque la revocación por filas no haya corrido (carrera o baja por
    SQL directo)."""
    fila = conexion.execute(
        "SELECT s.id, s.usuario_id, s.empresa_id, u.rol, u.nombre "
        "FROM sesiones s JOIN usuarios u ON u.id = s.usuario_id "
        "WHERE s.id = %s AND s.revocada_en IS NULL AND u.activo = true "
        "AND (s.expira_en IS NULL OR s.expira_en > now())",
        (sid,),
    ).fetchone()
    if fila is None:
        return None
    return SesionActiva(sid=fila[0], usuario_id=fila[1], empresa_id=fila[2], rol=fila[3], nombre=fila[4])


_RESULTADOS_OK = ("ok", "activado", "alta iniciada", "creado", "desactivado")


def auditar(
    conexion: psycopg.Connection,
    actor: str,
    accion: str,
    recurso: str,
    resultado: str,
    *,
    ip: str | None = None,
) -> None:
    """Fila en `auditoria` y espejo en el log (servicio.auditoria).

    El espejo deja rastro aunque la transacción se revierta después y
    permite alertar desde el agregador de logs sin consultar la base. El
    actor se recorta: en un login fallido es lo que el cliente escribió."""
    aud_id = f"AUD-{uuid.uuid4().hex}"
    conexion.execute(
        "INSERT INTO auditoria (id, actor, accion, recurso, resultado, ip) VALUES (%s, %s, %s, %s, %s, %s)",
        (aud_id, actor, accion, recurso, resultado, ip),
    )
    exito = resultado.startswith(_RESULTADOS_OK)
    _log_auditoria.log(
        logging.INFO if exito else logging.WARNING,
        "auditoria",
        extra={
            "auditoria_id": aud_id,
            "actor": (actor or "")[:64],
            "accion": accion,
            "recurso": recurso,
            "resultado": resultado,
            "ip": ip,
        },
    )


class FrenoDeLogins:
    """Freno de fuerza bruta en memoria por proceso (se reinicia con el proceso).

    Dos contadores:
      * por (ip, usuario): 5 fallos en 5 minutos bloquean esa IP para ese usuario. El bloqueo es **progresivo**: 5, luego 15 y luego 60 minutos
        si la misma IP vuelve a pasarse del límite dentro de las 24 horas siguientes;
      * por usuario, de cualquier IP (defensa ante un ataque repartido en muchas IPs o detrás de un proxy que las rota): se activa con 3 veces
        el límite (15 fallos) y también escala. Una IP desde la que ese usuario **ya ingresó bien** (IP conocida) nunca queda fuera por este
        contador: antes, 6 claves malas de un tercero dejaban fuera al titular aunque escribiera la correcta.
    Lo vencido se purga solo, para que un escaneo de nombres de usuario no haga crecer la memoria sin límite."""

    ESCALA = (1, 3, 12)               # múltiplos de la ventana: 5, 15 y 60 minutos con la ventana por defecto
    OLVIDO_NIVEL_S = 24 * 3600        # sin nuevos bloqueos en un día, el nivel vuelve a empezar
    CONOCIDA_S = 30 * 24 * 3600       # cuánto se recuerda una IP desde la que el titular ingresó bien
    MAX_CONOCIDAS = 10                # IPs recordadas por usuario
    MAX_ENTRADAS = 20_000             # tope duro de cada diccionario

    def __init__(self, max_intentos: int = 5, ventana_segundos: int = 300, max_usuario: int | None = None) -> None:
        self._max = max_intentos
        self._max_usuario = max_usuario or 3 * max_intentos
        self._ventana = ventana_segundos
        self._fallos: dict[tuple[str, str], list[float]] = {}
        self._fallos_usuario: dict[str, list[float]] = {}
        self._bloqueos: dict[object, list[float]] = {}     # clave -> [hasta, nivel, instante del último bloqueo]
        self._conocidas: dict[str, dict[str, float]] = {}  # usuario -> {ip: instante del último ingreso correcto}
        self._registros = 0
        self._cerrojo = threading.Lock()

    def _contar(self, fallos: list[float], ahora: float) -> list[float]:
        return [t for t in fallos if ahora - t < self._ventana]

    def _frenado(self, clave, fallos: list[float], limite: int, ahora: float) -> bool:
        """¿Hay un bloqueo vigente? Si los fallos de la ventana alcanzan el límite, abre uno (más largo si hubo otros recientes)."""
        previo = self._bloqueos.get(clave)
        if previo and ahora < previo[0]:
            return True
        if len(fallos) < limite:
            return False
        nivel = previo[1] + 1 if previo and ahora - previo[2] < self.OLVIDO_NIVEL_S else 0
        nivel = min(int(nivel), len(self.ESCALA) - 1)
        self._bloqueos[clave] = [ahora + self._ventana * self.ESCALA[nivel], nivel, ahora]
        fallos.clear()   # los fallos ya se «pagaron» con este bloqueo
        return True

    # ---- por (ip, usuario)
    def bloqueado(self, ip: str, usuario: str, ahora: float) -> bool:
        with self._cerrojo:
            fallos = self._contar(self._fallos.get((ip, usuario), []), ahora)
            self._fallos[(ip, usuario)] = fallos
            return self._frenado((ip, usuario), fallos, self._max, ahora)

    def registrar_fallo(self, ip: str, usuario: str, ahora: float) -> None:
        with self._cerrojo:
            self._fallos.setdefault((ip, usuario), []).append(ahora)
            self._purgar_si_toca(ahora)

    def reiniciar(self, ip: str, usuario: str, ahora: float | None = None) -> None:
        """Ingreso correcto (autenticación completa): borra los fallos de esa IP y la recuerda como habitual del titular."""
        ahora = time.time() if ahora is None else ahora
        with self._cerrojo:
            self._fallos.pop((ip, usuario), None)
            self._bloqueos.pop((ip, usuario), None)
            conocidas = self._conocidas.setdefault(usuario, {})
            conocidas[ip] = ahora
            if len(conocidas) > self.MAX_CONOCIDAS:
                for vieja in sorted(conocidas, key=conocidas.get)[: len(conocidas) - self.MAX_CONOCIDAS]:
                    del conocidas[vieja]

    # ---- por usuario (de cualquier IP)
    def bloqueado_usuario(self, usuario: str, ahora: float, ip: str | None = None) -> bool:
        with self._cerrojo:
            fallos = self._contar(self._fallos_usuario.get(usuario, []), ahora)
            self._fallos_usuario[usuario] = fallos
            frenado = self._frenado(("usuario", usuario), fallos, self._max_usuario, ahora)
            if not frenado:
                return False
            vista = self._conocidas.get(usuario, {}).get(ip) if ip else None
            return not (vista is not None and ahora - vista < self.CONOCIDA_S)

    def registrar_fallo_usuario(self, usuario: str, ahora: float) -> None:
        with self._cerrojo:
            self._fallos_usuario.setdefault(usuario, []).append(ahora)
            self._purgar_si_toca(ahora)

    def reiniciar_usuario(self, usuario: str) -> None:
        with self._cerrojo:
            self._fallos_usuario.pop(usuario, None)
            self._bloqueos.pop(("usuario", usuario), None)

    # ---- mantenimiento
    def _purgar_si_toca(self, ahora: float) -> None:
        self._registros += 1
        if self._registros % 200 and len(self._fallos) < 5000 and len(self._fallos_usuario) < 5000:
            return
        self._fallos = {k: v for k, v in ((k, self._contar(v, ahora)) for k, v in self._fallos.items()) if v}
        self._fallos_usuario = {k: v for k, v in ((k, self._contar(v, ahora)) for k, v in self._fallos_usuario.items()) if v}
        self._bloqueos = {k: v for k, v in self._bloqueos.items() if ahora < v[0] or ahora - v[2] < self.OLVIDO_NIVEL_S}
        for usuario in list(self._conocidas):
            vigentes = {ip: t for ip, t in self._conocidas[usuario].items() if ahora - t < self.CONOCIDA_S}
            if vigentes:
                self._conocidas[usuario] = vigentes
            else:
                del self._conocidas[usuario]
        for diccionario in (self._fallos, self._fallos_usuario):   # tope duro: si aun así hay demasiados, se descartan los más viejos
            if len(diccionario) > self.MAX_ENTRADAS:
                for clave in sorted(diccionario, key=lambda c: diccionario[c][-1])[: len(diccionario) - self.MAX_ENTRADAS]:
                    del diccionario[clave]


def revocar_sesion(conexion: psycopg.Connection, sid: str) -> None:
    conexion.execute(
        "UPDATE sesiones SET revocada_en = now() WHERE id = %s AND revocada_en IS NULL", (sid,)
    )


def revocar_sesiones_de_usuario(
    conexion: psycopg.Connection, usuario_id: str, conservar_sid: str | None = None
) -> int:
    """Revoca las sesiones vivas del usuario; devuelve cuántas cayeron.

    `conservar_sid` deja viva esa sesión (el cambio de clave propio, #322).
    Sin ella caen todas, que es la baja y la revocación explícita.
    """
    if conservar_sid is None:
        return conexion.execute(
            "UPDATE sesiones SET revocada_en = now() WHERE usuario_id = %s AND revocada_en IS NULL",
            (usuario_id,),
        ).rowcount
    return conexion.execute(
        "UPDATE sesiones SET revocada_en = now() "
        "WHERE usuario_id = %s AND revocada_en IS NULL AND id <> %s",
        (usuario_id, conservar_sid),
    ).rowcount


def listar_usuarios(conexion: psycopg.Connection, empresa_id: str) -> list[dict]:
    """Gestión de usuarios (spec-api-v1): jamás devuelve clave_hash."""
    filas = conexion.execute(
        "SELECT id, nombre, rol, activo, email IS NOT NULL FROM usuarios WHERE empresa_id = %s ORDER BY nombre",
        (empresa_id,),
    ).fetchall()
    # #352: solo si tiene Google vinculado; el correo no se expone en el listado.
    return [{"id": f[0], "nombre": f[1], "rol": f[2], "activo": f[3], "google_vinculado": f[4]} for f in filas]


def super_admins_o_privilegiados_en_aviso(conexion: psycopg.Connection, empresa_id: str) -> int:
    """Cuentas privilegiadas activas (para el aviso de seguridad del listado)."""
    (n,) = conexion.execute(
        "SELECT count(*) FROM usuarios WHERE empresa_id = %s AND activo AND rol = ANY(%s)",
        (empresa_id, [r for r in roles.RANGO if roles.es_privilegiado(r)]),
    ).fetchone()
    return n


def buscar_usuario_en_empresa(conexion: psycopg.Connection, empresa_id: str, usuario_id: str):
    fila = conexion.execute(
        "SELECT id, nombre, rol, activo FROM usuarios WHERE id = %s AND empresa_id = %s",
        (usuario_id, empresa_id),
    ).fetchone()
    if fila is None:
        raise ErrorPermiso("acceso denegado")  # 403 sin revelar existencia
    return fila


def cambiar_clave(conexion: psycopg.Connection, usuario_id: str, clave_nueva: str) -> None:
    conexion.execute(
        "UPDATE usuarios SET clave_hash = %s WHERE id = %s",
        (hashear_clave(clave_nueva), usuario_id),
    )


def contar_administradores_activos(conexion: psycopg.Connection, empresa_id: str) -> int:
    (n,) = conexion.execute(
        "SELECT count(*) FROM usuarios WHERE empresa_id = %s AND rol = ANY(%s) AND activo = true",
        (empresa_id, sorted(roles.ROLES_ADMIN_PLATAFORMA)),
    ).fetchone()
    return n


def contar_super_admins_activos(conexion: psycopg.Connection, empresa_id: str) -> int:
    (n,) = conexion.execute(
        "SELECT count(*) FROM usuarios WHERE empresa_id = %s AND rol = %s AND activo = true",
        (empresa_id, roles.SUPER_ADMIN),
    ).fetchone()
    return n


def asegurar_super_admin_inicial(conexion: psycopg.Connection, empresa_id: str, usuario: str | None,
                                 email_requerido: str | None) -> bool:
    """Promueve a súper administrador a la cuenta SUPER_ADMIN_USUARIO, y solo si su correo vinculado es
    SUPER_ADMIN_EMAIL (la cuenta institucional). Falla cerrado: sin ambos datos, o con otro correo, no
    promueve. Solo actúa mientras no haya súper administrador; hay uno solo (índice único en la base)."""
    if not usuario or not email_requerido or contar_super_admins_activos(conexion, empresa_id) > 0:
        return False
    fila = conexion.execute(
        "SELECT id FROM usuarios WHERE empresa_id = %s AND nombre = %s AND activo = true AND rol = ANY(%s) "
        "AND lower(email) = lower(%s)",
        (empresa_id, usuario, [roles.ADMINISTRADOR, roles.ADMIN_PLATAFORMA], email_requerido),
    ).fetchone()
    if fila is None:
        return False
    conexion.execute("UPDATE usuarios SET rol = %s WHERE id = %s", (roles.SUPER_ADMIN, fila[0]))
    revocar_sesiones_de_usuario(conexion, fila[0])  # la sesión vieja no conserva el rol anterior
    auditar(conexion, "sistema", "super_admin", fila[0], "promovida la cuenta institucional (no había súper administrador)")
    return True


def dar_de_baja(conexion: psycopg.Connection, usuario_id: str) -> None:
    conexion.execute("UPDATE usuarios SET activo = false WHERE id = %s", (usuario_id,))
    revocar_sesiones_de_usuario(conexion, usuario_id)


def exigir_misma_empresa(sesion: SesionActiva, empresa_recurso: str) -> None:
    """403 antes que cualquier otra cosa: no consulta la existencia del recurso."""
    if sesion.empresa_id != empresa_recurso:
        raise ErrorPermiso("empresa ajena al recurso")
