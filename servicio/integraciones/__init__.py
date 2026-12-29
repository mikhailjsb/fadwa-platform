"""Integraciones externas seguras y cola transaccional (outbox)."""

from .cliente_seguro import (
    CircuitoAbierto,
    UrlInsegura,
    cifrar_credenciales,
    descifrar_credenciales,
    enmascarar_huella,
    solicitar_con_resiliencia,
    validar_url_externa,
    verificar_webhook_hmac,
)

__all__ = [
    "CircuitoAbierto",
    "UrlInsegura",
    "cifrar_credenciales",
    "descifrar_credenciales",
    "enmascarar_huella",
    "solicitar_con_resiliencia",
    "validar_url_externa",
    "verificar_webhook_hmac",
]
