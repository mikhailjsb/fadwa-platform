"""Defensa en profundidad del canal público: PIN por IP, mesa distribuida, QR, edge, observabilidad."""
from __future__ import annotations

import os
import uuid

import psycopg
import pytest

from servicio.public import mesa_qr
from servicio.public.tests.test_api_publica import EMP, TOKEN, _auth, _publicar_revision, clientes  # noqa: F401

SECRETO = "secreto-de-prueba-del-qr-de-mesa-0123456789"
pytestmark = [pytest.mark.postgres]


def _pedido(clientes, token=None, pin=None, clave=None, headers=None, **extra):
    cuerpo = {"items": [{"id": "espresso", "quantity": 1}], "name": "Cliente", "phone": "+56912345678", **extra}
    if token is not None:
        cuerpo["mesaToken"] = token
    if pin is not None:
        cuerpo["mesaPin"] = pin
    cab = {**_auth(), "Idempotency-Key": clave or uuid.uuid4().hex}
    if headers:
        cab.update(headers)
    return clientes["cliente"].post("/api/v1/public/orders", json=cuerpo, headers=cab)


def _codigo(r):
    detalle = r.json().get("detail")
    return detalle.get("codigo") if isinstance(detalle, dict) else None


def _nucleo(clientes, usuario="ger_id"):
    from servicio.cafeteria.operacion import Nucleo
    from servicio.core.permisos import cargar_actor
    c = psycopg.connect(clientes["url"], autocommit=True)
    return c, Nucleo(c), cargar_actor(c, clientes[usuario])


def _emitir(clientes, mesa="M1"):
    c, n, actor = _nucleo(clientes)
    with c:
        return mesa_qr.emitir(n, SECRETO, actor, EMP, "CENTRO", mesa)


def _liberar(clientes, mesa="M1"):
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE cuentas SET estado = 'anulada' WHERE mesa_id = %s AND estado = 'abierta'", (mesa,))
        c.execute("UPDATE mesas_qr SET fallos = 0, bloqueada_hasta = NULL WHERE mesa_id = %s", (mesa,))
        c.execute("DELETE FROM limites_tasa_publico WHERE clave LIKE 'pinfail:%'")
        c.execute("UPDATE mesas SET activa = true WHERE id = %s", (mesa,))


@pytest.fixture(scope="module", autouse=True)
def _carta(clientes):
    _publicar_revision(clientes, motivo="carta seguridad publica")


def test_bloqueo_pin_por_ip_no_afecta_otra_ip(clientes):
    _liberar(clientes)
    qr = _emitir(clientes)
    malo = "0000" if qr["pin"] != "0000" else "1111"
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        for _ in range(mesa_qr.MAX_FALLOS_IP):
            try:
                mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], malo, ip="203.0.113.10")
            except mesa_qr.PinIncorrecto:
                pass
            except mesa_qr.PinBloqueadoIp:
                break
        with pytest.raises(mesa_qr.PinBloqueadoIp):
            mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], qr["pin"], ip="203.0.113.10")
        # Otra IP legítima no se ve afectada
        assert mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], qr["pin"], ip="198.51.100.2") == "M1"
    _liberar(clientes)


def test_bloqueo_mesa_requiere_ips_distintas(clientes):
    _liberar(clientes)
    qr = _emitir(clientes)
    malo = "0000" if qr["pin"] != "0000" else "1111"
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        # 3 IPs × 4 fallos = 12 → bloqueo de mesa
        for i, ip in enumerate(("203.0.113.1", "203.0.113.2", "203.0.113.3")):
            for _ in range(4):
                try:
                    mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], malo, ip=ip)
                except mesa_qr.PinIncorrecto:
                    pass
                except mesa_qr.PinBloqueadoIp:
                    pass
                except mesa_qr.MesaBloqueada:
                    break
        with pytest.raises(mesa_qr.MesaBloqueada):
            mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], qr["pin"], ip="203.0.113.9")
    _liberar(clientes)


def test_mesa_inactiva_rechaza_pedido_qr(clientes):
    _liberar(clientes)
    qr = _emitir(clientes)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE mesas SET activa = false WHERE empresa_id = %s AND id = 'M1'", (EMP,))
    r = _pedido(clientes, qr["token"], qr["pin"])
    assert r.status_code == 409 and _codigo(r) == "mesa_inactiva"
    _liberar(clientes)


def test_monto_excedido_en_pedido_qr(clientes, monkeypatch):
    _liberar(clientes)
    monkeypatch.setenv("PUBLIC_QR_MAX_MONTO_CLP", "100")
    qr = _emitir(clientes)
    r = _pedido(clientes, qr["token"], qr["pin"])
    assert r.status_code == 422 and _codigo(r) == "monto_excedido"
    monkeypatch.delenv("PUBLIC_QR_MAX_MONTO_CLP", raising=False)
    _liberar(clientes)


def test_expira_pedido_qr_abandonado_libera_mesa(clientes, monkeypatch):
    _liberar(clientes)
    monkeypatch.setenv("PUBLIC_QR_EXPIRA_MINUTOS", "20")
    qr = _emitir(clientes)
    r1 = _pedido(clientes, qr["token"], qr["pin"])
    assert r1.status_code in (200, 202), r1.text
    # Simula abandono: cuenta abierta sin pago, abierta hace 30 min
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "UPDATE cuentas SET abierta_en = NOW() - interval '30 minutes' "
            "WHERE mesa_id = 'M1' AND estado = 'abierta'"
        )
        c.execute(
            "UPDATE pedidos_web_contacto SET pago_confirmado = false "
            "WHERE cuenta_id IN (SELECT id FROM cuentas WHERE mesa_id = 'M1' AND estado = 'abierta')"
        )
    r2 = _pedido(clientes, qr["token"], qr["pin"], phone="+56987654321", name="Otro")
    assert r2.status_code in (200, 202), r2.text
    _liberar(clientes)


def test_ip_bloqueada_rechaza_orders(clientes):
    _liberar(clientes)
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO ips_bloqueadas_publico (ip, motivo, creado_por, activa) "
            "VALUES ('testclient', 'prueba', 'test', TRUE) "
            "ON CONFLICT (ip) DO UPDATE SET activa = TRUE, bloqueada_hasta = NULL"
        )
    try:
        r = _pedido(clientes)
        # TestClient peer suele ser "testclient"
        assert r.status_code == 403 and _codigo(r) == "ip_bloqueada"
    finally:
        with psycopg.connect(clientes["url"], autocommit=True) as c:
            c.execute("UPDATE ips_bloqueadas_publico SET activa = FALSE WHERE ip = 'testclient'")


def test_edge_shared_secret_exige_cabecera(clientes, monkeypatch):
    monkeypatch.setenv("EDGE_SHARED_SECRET", "borde-secreto-xyz")
    try:
        r = clientes["cliente"].get("/api/v1/public/catalog", headers=_auth())
        assert r.status_code == 403
        assert r.json()["detail"]["codigo"] == "origen_invalido"
        r2 = clientes["cliente"].get(
            "/api/v1/public/catalog",
            headers={**_auth(), "X-Fadwa-Edge": "borde-secreto-xyz"},
        )
        assert r2.status_code == 200
    finally:
        monkeypatch.delenv("EDGE_SHARED_SECRET", raising=False)


def test_api_observabilidad_seguridad(clientes):
    from fastapi.testclient import TestClient

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO eventos_seguridad_publica "
            "(tipo, severidad, ip, pais, region, ciudad, bloqueado, puntaje) "
            "VALUES ('pin_invalido', 'media', '203.0.113.8', 'CL', 'Ñuble', 'Chillán', false, 1), "
            "('limite_tasa', 'media', '203.0.113.8', 'CL', 'Ñuble', 'Chillán', true, 3), "
            "('geo_fuera_zona', 'baja', '198.51.100.1', 'AR', 'BA', 'Buenos Aires', false, 1)"
        )
        c.execute("UPDATE usuarios SET totp_activado = false WHERE id = %s", (clientes["ger_id"],))

    ger = TestClient(clientes["app"])
    r_login = ger.post("/sesion", json={"usuario": "gerente", "clave": "clave-de-prueba-larga-2"})
    assert r_login.status_code == 200, r_login.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (clientes["ger_id"],))

    r = ger.get("/seguridad/observabilidad?horas=24")
    assert r.status_code == 200, r.text
    body = r.json()
    assert "resumen" in body and "eventos" in body and "capas" in body
    assert body["capas"]["rate_limit_persistente"] is True
    assert body["resumen"]["total_eventos"] >= 3
    assert body["eventos"]["pagina"] == 1

    rb = ger.post("/seguridad/ips-bloqueadas", json={"ip": "203.0.113.99", "motivo": "prueba", "minutos": 30})
    assert rb.status_code == 200, rb.text
    rd = ger.delete("/seguridad/ips-bloqueadas/203.0.113.99")
    assert rd.status_code == 200 and rd.json()["desbloqueada"] is True


def test_tasa_persistente_fallback_memoria():
    from servicio.public import eventos_seguridad as es
    ok1, _ = es.incrementar_tasa(None, "unit:test:a", ventana_s=60, maximo=2)
    ok2, _ = es.incrementar_tasa(None, "unit:test:a", ventana_s=60, maximo=2)
    ok3, espera = es.incrementar_tasa(None, "unit:test:a", ventana_s=60, maximo=2)
    assert ok1 and ok2 and not ok3 and espera >= 1


def test_minutos_autoban_progresivo():
    from servicio.public import eventos_seguridad as es
    assert es.minutos_autoban_por_reincidencias(0) == 30
    assert es.minutos_autoban_por_reincidencias(1) == 360
    assert es.minutos_autoban_por_reincidencias(2) == 1440
    assert es.minutos_autoban_por_reincidencias(5) == 1440


def test_loopback_nunca_autoban(clientes, monkeypatch):
    from servicio.public import eventos_seguridad as es
    monkeypatch.setenv("PUBLIC_AUTOBAN_ACTIVO", "1")
    monkeypatch.setenv("PUBLIC_AUTOBAN_PUNTAJE", "3")
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        for _ in range(4):
            es.registrar_evento(
                c, tipo="limite_tasa", ip="127.0.0.1", puntaje=2, bloqueado=True,
            )
        assert not es.ip_esta_bloqueada(c, "127.0.0.1")
        assert es.es_loopback("127.0.0.1")
        assert es.es_loopback("::1")
        assert es.es_loopback("localhost")
        assert not es.ip_elegible_autoban("127.0.0.1")
        assert not es.ip_elegible_autoban("testclient")
        assert es.ip_elegible_autoban("203.0.113.10")
        c.execute("DELETE FROM eventos_seguridad_publica WHERE ip = '127.0.0.1'")


def test_autoban_progresivo_30m_6h_24h(clientes, monkeypatch):
    from servicio.public import eventos_seguridad as es
    monkeypatch.setenv("PUBLIC_AUTOBAN_ACTIVO", "1")
    monkeypatch.setenv("PUBLIC_AUTOBAN_PUNTAJE", "6")
    ip = "203.0.113.77"
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("DELETE FROM ips_bloqueadas_publico WHERE ip = %s", (ip,))
        c.execute("DELETE FROM eventos_seguridad_publica WHERE ip = %s", (ip,))

        # 1ª oleada → 30 min
        for _ in range(3):
            es.registrar_evento(c, tipo="limite_tasa", ip=ip, puntaje=3, bloqueado=True)
        assert es.ip_esta_bloqueada(c, ip)
        fila = c.execute(
            "SELECT motivo, bloqueada_hasta, creado_por FROM ips_bloqueadas_publico WHERE ip = %s AND activa",
            (ip,),
        ).fetchone()
        assert fila[2] == "sistema:autoban"
        assert "30 min" in fila[0]
        hasta1 = fila[1]
        # Desbloquea para simular vencimiento y reincidencia
        c.execute("UPDATE ips_bloqueadas_publico SET activa = FALSE WHERE ip = %s", (ip,))

        # 2ª oleada → 6 h (1 autoban previo en 24h)
        for _ in range(3):
            es.registrar_evento(c, tipo="geo_bloqueado", ip=ip, puntaje=6, bloqueado=True, severidad="alta")
        assert es.ip_esta_bloqueada(c, ip)
        fila2 = c.execute(
            "SELECT motivo, bloqueada_hasta FROM ips_bloqueadas_publico WHERE ip = %s AND activa",
            (ip,),
        ).fetchone()
        assert "360 min" in fila2[0] or "6" in fila2[0]
        assert fila2[1] > hasta1
        c.execute("UPDATE ips_bloqueadas_publico SET activa = FALSE WHERE ip = %s", (ip,))

        # 3ª oleada → 24 h
        for _ in range(3):
            es.registrar_evento(c, tipo="origen_invalido", ip=ip, puntaje=3, bloqueado=True)
        assert es.ip_esta_bloqueada(c, ip)
        fila3 = c.execute(
            "SELECT motivo FROM ips_bloqueadas_publico WHERE ip = %s AND activa", (ip,),
        ).fetchone()
        assert "1440 min" in fila3[0] or "24" in fila3[0]
        autobans = c.execute(
            "SELECT COUNT(*) FROM eventos_seguridad_publica WHERE ip = %s AND tipo = 'autoban_ip'",
            (ip,),
        ).fetchone()[0]
        assert autobans >= 3
        c.execute("UPDATE ips_bloqueadas_publico SET activa = FALSE WHERE ip = %s", (ip,))


def test_geo_bloqueado_rechaza_pais_extranjero(clientes, monkeypatch):
    monkeypatch.setenv("PUBLIC_GEO_PAISES_PERMITIDOS", "CL")
    _liberar(clientes)
    r = _pedido(clientes, headers={
        "X-Fadwa-Client-Country": "AR",
        # sin firma → cae a proxy; forzamos contexto firmado vía monkeypatch de ctx
    })
    # Sin cabeceras firmadas el país llega vacío y se permite. Simulamos vía núcleo directo.
    from servicio.public import pedidos as ped
    c, n, _actor = _nucleo(clientes)
    with c:
        nucleo = ped.PedidosPublicos(c)
        with pytest.raises(mesa_qr.GeoBloqueado) as ei:
            nucleo.recibir(
                EMP, "CENTRO",
                {"items": [{"id": "espresso", "quantity": 1}], "name": "X", "phone": "+56912345678"},
                uuid.uuid4().hex,
                SECRETO,
                contexto={"ip": "198.51.100.50", "pais": "AR", "region": "BA", "ciudad": "BA"},
            )
        assert ei.value.codigo == "geo_bloqueado"
        assert "Chile" in ei.value.mensaje
        ev = c.execute(
            "SELECT tipo, severidad, puntaje, bloqueado FROM eventos_seguridad_publica "
            "WHERE ip = '198.51.100.50' AND tipo = 'geo_bloqueado' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert ev and ev[1] == "alta" and ev[2] == 6 and ev[3] is True


def test_geo_pais_vacio_permite(clientes, monkeypatch):
    monkeypatch.setenv("PUBLIC_GEO_PAISES_PERMITIDOS", "CL")
    from servicio.public import pedidos as ped
    from servicio.public import eventos_seguridad as es
    assert es.pais_permitido(None) is True
    assert es.pais_permitido("") is True
    assert es.pais_permitido("CL") is True
    assert es.pais_permitido("AR") is False
    monkeypatch.setenv("PUBLIC_GEO_PAISES_PERMITIDOS", "")
    assert es.paises_permitidos() is None
    assert es.pais_permitido("AR") is True


def test_saturacion_sucursal_rechaza(clientes, monkeypatch):
    monkeypatch.setenv("PUBLIC_QR_MAX_ABIERTOS_SUCURSAL", "2")
    monkeypatch.setenv("PUBLIC_QR_EXPIRA_MINUTOS", "20")
    _liberar(clientes)
    from servicio.public import pedidos as ped
    c, _n, _actor = _nucleo(clientes)
    with c:
        # Una cuenta abierta por mesa: crea M2/M3 para saturar el tope de sucursal.
        c.execute(
            "INSERT INTO mesas VALUES (%s, 'CENTRO', 'M2', 'Mesa 2') ON CONFLICT DO NOTHING",
            (EMP,),
        )
        c.execute(
            "INSERT INTO mesas VALUES (%s, 'CENTRO', 'M3', 'Mesa 3') ON CONFLICT DO NOTHING",
            (EMP,),
        )
        for i, mesa in enumerate(("M2", "M3")):
            cuenta = f"CTA-SAT-{i}-{uuid.uuid4().hex[:6]}"
            token = f"tok-sat-{uuid.uuid4().hex}"
            codigo = f"SAT{['A', 'B'][i]}2"  # alfabeto sin 0/1/I/L/O
            c.execute(
                "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, mesa_id, responsable, "
                "abierta_por, canal_servicio, estado) "
                "VALUES (%s, 'CENTRO', %s, 'ordinaria', %s, 'sat', 'servicio:landing', 'web_mesa', 'abierta')",
                (EMP, cuenta, mesa),
            )
            c.execute(
                "INSERT INTO pedidos_web_contacto (empresa_id, cuenta_id, token, telefono_e164, "
                "pago_confirmado, comanda_liberada) VALUES (%s, %s, %s, '+56911111111', false, false)",
                (EMP, cuenta, token),
            )
            c.execute(
                "INSERT INTO pedidos_publicos (empresa_id, token, sucursal_id, cuenta_id, catalogo_revision, codigo_retiro) "
                "VALUES (%s, %s, 'CENTRO', %s, 1, %s) ON CONFLICT DO NOTHING",
                (EMP, token, cuenta, codigo),
            )
        nucleo = ped.PedidosPublicos(c)
        qr = _emitir(clientes, mesa="M1")
        with pytest.raises(mesa_qr.SaturacionSucursal) as ei:
            nucleo.recibir(
                EMP, "CENTRO",
                {
                    "items": [{"id": "espresso", "quantity": 1}],
                    "name": "Saturado",
                    "phone": "+56987654321",
                    "mesaToken": qr["token"],
                    "mesaPin": qr["pin"],
                },
                uuid.uuid4().hex,
                SECRETO,
                contexto={"ip": "203.0.113.40", "pais": "CL"},
            )
        assert ei.value.codigo == "saturacion_sucursal"
        ev = c.execute(
            "SELECT tipo, severidad, bloqueado FROM eventos_seguridad_publica "
            "WHERE tipo = 'saturacion_sucursal' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert ev and ev[1] == "critica" and ev[2] is True
        c.execute("UPDATE cuentas SET estado = 'anulada' WHERE id LIKE 'CTA-SAT-%%'")
    _liberar(clientes)


def test_observabilidad_acciones_autonomas(clientes):
    from fastapi.testclient import TestClient

    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute(
            "INSERT INTO eventos_seguridad_publica "
            "(tipo, severidad, ip, pais, bloqueado, puntaje, detalle) VALUES "
            "('autoban_ip', 'alta', '203.0.113.1', 'CL', true, 12, 'auto'), "
            "('geo_bloqueado', 'alta', '203.0.113.2', 'AR', true, 6, 'geo'), "
            "('circuit_breaker_mesa', 'critica', '203.0.113.3', 'CL', true, 12, 'cb'), "
            "('saturacion_sucursal', 'critica', '203.0.113.4', 'CL', true, 30, 'sat')"
        )
        # Evita que un TOTP activado por otra prueba bloquee el login de gerente.
        c.execute("UPDATE usuarios SET totp_activado = false WHERE id = %s", (clientes["ger_id"],))

    ger = TestClient(clientes["app"])
    r_login = ger.post("/sesion", json={"usuario": "gerente", "clave": "clave-de-prueba-larga-2"})
    assert r_login.status_code == 200, r_login.text
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        c.execute("UPDATE usuarios SET totp_activado = true WHERE id = %s", (clientes["ger_id"],))

    r = ger.get("/seguridad/observabilidad?horas=24")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["resumen"]["acciones_autonomas_24h"] >= 4
    assert body["resumen"]["ultima_accion_autonoma"] is not None
    assert body["capas"]["autoban_activo"] is True
    assert body["capas"]["autoban_puntaje"] == 12
    assert "CL" in (body["capas"].get("paises_permitidos") or ["CL"])
    assert body["capas"]["max_abiertos_sucursal"] == 30
    assert body["capas"].get("autoban_progresion")


def test_circuit_breaker_mesa_15_min(clientes):
    _liberar(clientes)
    qr = _emitir(clientes)
    malo = "0000" if qr["pin"] != "0000" else "1111"
    with psycopg.connect(clientes["url"], autocommit=True) as c:
        for ip in ("203.0.113.11", "203.0.113.12", "203.0.113.13"):
            for _ in range(4):
                try:
                    mesa_qr.verificar(c, SECRETO, EMP, "CENTRO", qr["token"], malo, ip=ip)
                except (mesa_qr.PinIncorrecto, mesa_qr.PinBloqueadoIp, mesa_qr.MesaBloqueada):
                    pass
        fila = c.execute(
            "SELECT bloqueada_hasta > NOW() + interval '12 minutes', "
            "bloqueada_hasta <= NOW() + interval '16 minutes' "
            "FROM mesas_qr WHERE mesa_id = 'M1'"
        ).fetchone()
        assert fila and fila[0] and fila[1], "circuit breaker debe bloquear ~15 min"
        ev = c.execute(
            "SELECT tipo, severidad, bloqueado FROM eventos_seguridad_publica "
            "WHERE tipo = 'circuit_breaker_mesa' AND mesa_id = 'M1' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert ev and ev[1] == "critica" and ev[2] is True
    _liberar(clientes)
