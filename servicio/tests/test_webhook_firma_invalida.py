"""#389 (solo webhook): una firma inválida responde 401, NO persiste el nonce y no se registra como evento recibido.

Antes, una petición con firma inválida guardaba el nonce que ELIGIÓ quien la mandaba (UNIQUE por proveedor y nonce): después, el webhook
legítimo con ese mismo nonce recibía 409 «nonce ya utilizado», y cualquiera podía llenar la tabla con nonces distintos."""
from __future__ import annotations

import hashlib
import hmac
import os
import time
import uuid
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

from servicio.integraciones import cliente_seguro as seg
from servicio.migracion import aplicar_migraciones

URL_SERVIDOR = os.environ.get("DATABASE_URL_TEST")
pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]
SECRETO = "secreto-de-prueba-del-webhook"
CUERPO = b'{"estado":"aprobado","referencia":"R1"}'


def _url(nombre):
    p = urlsplit(URL_SERVIDOR)
    return urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))


@pytest.fixture(scope="module")
def conexion():
    nombre = f"fadwa_whfirma_{uuid.uuid4().hex[:8]}_test"
    with psycopg.connect(_url("postgres"), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(_url(nombre))
        with psycopg.connect(_url(nombre), autocommit=True) as c:
            yield c
    finally:
        with psycopg.connect(_url("postgres"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


def _firma(ts, cuerpo=CUERPO):
    return hmac.new(SECRETO.encode(), f"{ts}.".encode() + cuerpo, hashlib.sha256).hexdigest()


def _filas(conexion, nonce):
    return conexion.execute("SELECT count(*) FROM integraciones_webhooks_log WHERE nonce = %s", (nonce,)).fetchone()[0]


def _verificar(conexion, nonce, firma, ts):
    seg.verificar_webhook_hmac(CUERPO, firma=firma, timestamp=ts, secreto=SECRETO, nonce=nonce, proveedor="getnet",
                               conexion=conexion, empresa_id=None, ip_origen="198.51.100.9")


def test_la_firma_invalida_no_guarda_el_nonce_y_el_webhook_legitimo_con_ese_nonce_pasa(conexion):
    ts, nonce = str(int(time.time())), uuid.uuid4().hex
    with pytest.raises(seg.FirmaWebhookInvalida):
        _verificar(conexion, nonce, "firma-falsa", ts)
    assert _filas(conexion, nonce) == 0, "el nonce elegido por el atacante no se guarda"
    _verificar(conexion, nonce, _firma(ts), ts)          # antes: NonceReplay (409) porque el nonce ya estaba «usado»
    assert _filas(conexion, nonce) == 1


def test_la_firma_ausente_o_el_timestamp_fuera_de_ventana_tampoco_persisten(conexion):
    nonce = uuid.uuid4().hex
    with pytest.raises(seg.FirmaWebhookInvalida):
        _verificar(conexion, nonce, "", str(int(time.time())))
    viejo = str(int(time.time()) - 9999)
    with pytest.raises(seg.FirmaWebhookInvalida):
        _verificar(conexion, nonce, _firma(viejo), viejo)
    assert _filas(conexion, nonce) == 0


def test_un_flujo_de_nonces_con_firma_invalida_no_hace_crecer_la_tabla(conexion):
    antes = conexion.execute("SELECT count(*) FROM integraciones_webhooks_log").fetchone()[0]
    ts = str(int(time.time()))
    for _ in range(25):
        with pytest.raises(seg.FirmaWebhookInvalida):
            _verificar(conexion, uuid.uuid4().hex, "x", ts)
    assert conexion.execute("SELECT count(*) FROM integraciones_webhooks_log").fetchone()[0] == antes


def test_el_replay_de_un_webhook_valido_sigue_dando_409(conexion):
    ts, nonce = str(int(time.time())), uuid.uuid4().hex
    _verificar(conexion, nonce, _firma(ts), ts)
    with pytest.raises(seg.NonceReplay):
        _verificar(conexion, nonce, _firma(ts), ts)


def test_el_rechazo_queda_en_el_log_de_seguridad_sin_el_cuerpo(conexion, caplog):
    import logging
    with caplog.at_level(logging.WARNING, logger="servicio.integraciones"):
        with pytest.raises(seg.FirmaWebhookInvalida):
            _verificar(conexion, uuid.uuid4().hex, "firma-falsa", str(int(time.time())))
    assert any("webhook rechazado" in r.getMessage() for r in caplog.records)
    assert not any("aprobado" in r.getMessage() for r in caplog.records), "el cuerpo no va al log"
