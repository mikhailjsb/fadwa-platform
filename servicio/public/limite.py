"""Control de tasa por IP y monitoreo de abuso para /api/v1/public.

Defensa propia de platform independiente del borde de la landing:
- Limita ráfagas de lectura y de envío de pedidos por IP (memoria + PostgreSQL).
- Registra eventos de abuso (qr_invalido, pin_invalido, mesa_bloqueada, limite_tasa, …).
- Emite alerta estructurada al cruzar el umbral y persiste en eventos_seguridad_publica.
"""
from __future__ import annotations

import logging
import math
import os
import threading
import time
from collections import defaultdict, deque

from .. import observabilidad
from . import eventos_seguridad

DEFAULT_ORDERS_RATE_MAX = 60
DEFAULT_READ_RATE_MAX = 180
DEFAULT_ORDERS_IP_MAX = 10
DEFAULT_ORDERS_IP_HORA = 30
DEFAULT_ORDERS_MESA_HORA = 15
DEFAULT_ORDERS_PHONE_HORA = 10
DEFAULT_ABUSE_ALERT_UMBRAL = 10
DEFAULT_ABUSE_ALERT_VENTANA_S = 300.0

_PESO_EVENTO = {
    "mesa_bloqueada": 3,
    "circuit_breaker_mesa": 3,
    "saturacion_sucursal": 3,
    "limite_tasa": 3,
    "pin_bloqueado_ip": 2,
    "ip_bloqueada": 3,
    "origen_invalido": 3,
    "geo_bloqueado": 6,
    "monto_excedido": 2,
    "mesa_inactiva": 1,
    "qr_invalido": 1,
    "pin_incorrecto": 1,
    "pin_invalido": 1,
    "mesa_ocupada": 1,
    "qr_cerrado": 1,
    "geo_fuera_zona": 0,
    "alerta_umbral": 3,
    "autoban_ip": 0,
    "escaner": 1,
}


class VentanaTasa:
    """Ventana deslizante en memoria por clave (IP), segura entre hilos y acotada en memoria."""

    def __init__(self, maximo: int, segundos: float = 60.0, reloj=time.monotonic) -> None:
        self.maximo = maximo
        self.segundos = float(segundos)
        self.reloj = reloj
        self._eventos: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def permitir(self, clave: str) -> tuple[bool, int]:
        if self.maximo <= 0:
            return True, 0
        ahora = self.reloj()
        with self._lock:
            cola = self._eventos[clave]
            while cola and ahora - cola[0] >= self.segundos:
                cola.popleft()
            if len(cola) >= self.maximo:
                restante = max(1, math.ceil(self.segundos - (ahora - cola[0])))
                return False, restante
            cola.append(ahora)
            if len(self._eventos) > 10000:
                inactivas = [k for k, v in self._eventos.items() if not v or ahora - v[-1] >= self.segundos]
                for k in inactivas:
                    del self._eventos[k]
            return True, 0


class LimitadorPublico:
    """Presupuestos separados de lectura y escritura para la API pública."""

    def __init__(
        self,
        max_pedidos_min: int = DEFAULT_ORDERS_RATE_MAX,
        max_lecturas_min: int = DEFAULT_READ_RATE_MAX,
        max_pedidos_ip_min: int | None = None,
        max_pedidos_ip_hora: int | None = None,
        ventana_s: float = 60.0,
        reloj=time.monotonic,
    ) -> None:
        self.max_pedidos_min = max_pedidos_min
        self.max_lecturas_min = max_lecturas_min
        if max_pedidos_ip_min is None:
            try:
                max_pedidos_ip_min = int(os.environ.get("PUBLIC_ORDERS_IP_MAX") or DEFAULT_ORDERS_IP_MAX)
            except ValueError:
                max_pedidos_ip_min = DEFAULT_ORDERS_IP_MAX
        if max_pedidos_ip_hora is None:
            try:
                max_pedidos_ip_hora = int(os.environ.get("PUBLIC_ORDERS_IP_HORA") or DEFAULT_ORDERS_IP_HORA)
            except ValueError:
                max_pedidos_ip_hora = DEFAULT_ORDERS_IP_HORA
        self.max_pedidos_ip_min = max_pedidos_ip_min
        self.max_pedidos_ip_hora = max_pedidos_ip_hora
        self.ventana_s = float(ventana_s)
        self.reloj = reloj
        self.pedidos = VentanaTasa(max_pedidos_min, ventana_s, reloj=reloj)
        self.lecturas = VentanaTasa(max_lecturas_min, ventana_s, reloj=reloj)
        self.pedidos_ip = VentanaTasa(self.max_pedidos_ip_min, ventana_s, reloj=reloj)

    def _persistente(self, conexion, clave: str, maximo: int, ventana_s: int) -> tuple[bool, int]:
        return eventos_seguridad.incrementar_tasa(
            conexion, clave, ventana_s=ventana_s, maximo=maximo,
            ahora=time.time(),
        )

    def permitir_pedido(self, ip: str, conexion=None) -> tuple[bool, int]:
        ok, espera = self.pedidos.permitir(ip)
        if not ok:
            return ok, espera
        ok, espera = self.pedidos_ip.permitir(f"ip-min:{ip}")
        if not ok:
            return ok, espera
        if conexion is not None:
            ok, espera = self._persistente(
                conexion, f"orders:ip:{ip}", self.max_pedidos_min, int(self.ventana_s),
            )
            if not ok:
                return ok, espera
            ok, espera = self._persistente(
                conexion, f"orders:ip-strict:{ip}", self.max_pedidos_ip_min, 60,
            )
            if not ok:
                return ok, espera
            ok, espera = self._persistente(
                conexion, f"orders:ip-hora:{ip}", self.max_pedidos_ip_hora, 3600,
            )
            if not ok:
                return ok, espera
        return True, 0

    def permitir_lectura(self, ip: str, conexion=None) -> tuple[bool, int]:
        ok, espera = self.lecturas.permitir(ip)
        if not ok:
            return ok, espera
        if conexion is not None:
            return self._persistente(
                conexion, f"read:ip:{ip}", self.max_lecturas_min, int(self.ventana_s),
            )
        return True, 0

    def permitir_pedido_mesa(self, mesa_id: str, conexion=None) -> tuple[bool, int]:
        maximo = int(os.environ.get("PUBLIC_ORDERS_MESA_MAX") or DEFAULT_ORDERS_MESA_HORA)
        if conexion is None:
            return True, 0
        return self._persistente(conexion, f"orders:mesa:{mesa_id}", maximo, 3600)

    def permitir_pedido_telefono(self, telefono: str, conexion=None) -> tuple[bool, int]:
        maximo = int(os.environ.get("PUBLIC_ORDERS_PHONE_MAX") or DEFAULT_ORDERS_PHONE_HORA)
        if conexion is None or not telefono:
            return True, 0
        return self._persistente(conexion, f"orders:tel:{telefono}", maximo, 3600)


class MonitorAbusoPublico:
    """Registra rechazos de QR/tasa por IP, persiste eventos y emite alerta al cruzar el umbral."""

    def __init__(
        self,
        umbral: int = DEFAULT_ABUSE_ALERT_UMBRAL,
        ventana_s: float = DEFAULT_ABUSE_ALERT_VENTANA_S,
        reloj=time.monotonic,
    ) -> None:
        self.umbral = max(1, int(umbral))
        self.ventana_s = float(ventana_s)
        self.reloj = reloj
        self._marcas: dict[str, list[float]] = {}
        self._alertado_hasta: dict[str, float] = {}
        self._totales: dict[str, int] = defaultdict(int)
        self._lock = threading.Lock()

    def registrar(
        self,
        ip: str,
        codigo: str,
        sucursal: str = "-",
        ruta: str = "/api/v1/public/orders",
        *,
        conexion=None,
        pais: str | None = None,
        region: str | None = None,
        ciudad: str | None = None,
        mesa_id: str | None = None,
        mesa_etiqueta: str | None = None,
        detalle: str | None = None,
        user_agent: str | None = None,
        bloqueado: bool = False,
        severidad: str | None = None,
    ) -> dict:
        ahora = self.reloj()
        peso = _PESO_EVENTO.get(codigo, 1)
        tipo_evento = "pin_invalido" if codigo == "pin_incorrecto" else codigo
        observabilidad.evento_seguridad(
            "abuso_publico",
            nivel=logging.WARNING,
            ip=ip,
            codigo=codigo,
            sucursal=sucursal,
            ruta=ruta[:120],
        )
        alertado = False
        puntaje = peso
        with self._lock:
            self._totales[codigo] += 1
            if len(self._marcas) > 4096:
                self._marcas = {
                    k: [t for t in v if ahora - t < self.ventana_s]
                    for k, v in self._marcas.items()
                }
                self._marcas = {k: v for k, v in self._marcas.items() if v}
                self._alertado_hasta = {k: t for k, t in self._alertado_hasta.items() if t > ahora}
            marcas = [t for t in self._marcas.get(ip, []) if ahora - t < self.ventana_s]
            marcas.extend([ahora] * max(1, peso))
            self._marcas[ip] = marcas
            puntaje = len(marcas)
            if puntaje >= self.umbral and self._alertado_hasta.get(ip, 0.0) <= ahora:
                self._alertado_hasta[ip] = ahora + self.ventana_s
                alertado = True
        if conexion is not None and peso > 0:
            eventos_seguridad.registrar_evento(
                conexion,
                tipo=tipo_evento,
                ip=ip,
                sucursal_id=None if sucursal in ("-", "", None) else sucursal,
                pais=pais, region=region, ciudad=ciudad,
                ruta=ruta, mesa_id=mesa_id, mesa_etiqueta=mesa_etiqueta,
                detalle=detalle, puntaje=peso, bloqueado=bloqueado or alertado,
                user_agent=user_agent, severidad=severidad,
            )
        if alertado:
            observabilidad.evento_seguridad(
                "alerta_abuso_publico",
                nivel=logging.ERROR,
                ip=ip,
                codigo=codigo,
                sucursal=sucursal,
                ruta=ruta[:120],
                puntaje=puntaje,
                umbral=self.umbral,
                ventana_s=int(self.ventana_s),
            )
            if conexion is not None:
                eventos_seguridad.registrar_evento(
                    conexion,
                    tipo="alerta_umbral",
                    ip=ip,
                    sucursal_id=None if sucursal in ("-", "", None) else sucursal,
                    pais=pais, region=region, ciudad=ciudad,
                    ruta=ruta, mesa_id=mesa_id,
                    detalle=f"umbral {self.umbral} cruzado (puntaje {puntaje})",
                    puntaje=puntaje, bloqueado=True, severidad="alta",
                    user_agent=user_agent,
                )
        return {"ip": ip, "codigo": codigo, "puntaje": puntaje, "alertado": alertado}

    def resumen(self) -> dict[str, int]:
        with self._lock:
            return dict(self._totales)
