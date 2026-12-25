"""Lectura del voucher de Getnet: la IA solo transcribe, el sistema valida y la persona confirma; la foto se guarda siempre tal cual."""
from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta

import pytest

from servicio import vision
from servicio.cafeteria import lectura_voucher
from servicio.cafeteria.cierre_estructurado import CierreEstructurado
from servicio.cafeteria.tests.test_caja import EMP, URL_SERVIDOR, actor, c, cobrar, cuenta_con, k, sucursal, url  # noqa: F401
from servicio.cafeteria.tests.test_cierre_estructurado import JPG
from servicio.core.permisos import Denegado

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]


def _bloque(cantidad, monto):
    return {"cantidad": cantidad, "monto": monto}


# El voucher de la foto del 23-12-2026 tal como se lee: las partes suman $307.584 y el total dice $307.604.
FOTO_23_12 = {
    "tipo": "cierre_terminal", "terminal": "20270607", "razon_social": "HERENCIA SPA",
    "fecha_cierre": "23/12/2026 20:30:08", "cierre_anterior": "22/12/2026 21:00:42",
    "compras": {"credito": _bloque(5, 37760), "debito": _bloque(40, 248644), "efectivo": _bloque(0, 0), "prepago": _bloque(4, 21180), "total": _bloque(49, 307604)},
    "anulaciones": {m: _bloque(0, 0) for m in ("credito", "debito", "efectivo", "prepago", "total")},
    "propinas": _bloque(7, 9194), "vueltos": _bloque(0, 0),
}


def proveedor(respuesta: dict | Exception, capturas: list | None = None):
    def post(url_, cabeceras, cuerpo):
        if capturas is not None:
            capturas.append((url_, cabeceras, cuerpo))
        if isinstance(respuesta, Exception):
            raise respuesta
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(respuesta)}]}}]}
    p = vision.ProveedorGemini("clave-de-prueba", post=post)
    p.espera_reintento = 0
    return p


@pytest.fixture
def n(c):  # noqa: F811
    return CierreEstructurado(c)


def turno_con_tarjeta(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    turno = n.abrir_turno(caja, EMP, sucursal, 0, clave=k())["turno_id"]
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 1}], mesa="M1"), "tarjeta", 4000)
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "sandwich", "cantidad": 1}], mesa="M2"), "tarjeta", 6000)
    return turno


def test_el_voucher_de_la_foto_se_lee_y_se_detecta_su_error_de_20_pesos(n, c, sucursal):  # noqa: F811
    turno = turno_con_tarjeta(n, c, sucursal)
    envios: list = []
    r = n.leer_voucher(actor(c, "u-caja"), EMP, turno, "cierre.jpg", "image/jpeg", JPG, proveedor=proveedor(FOTO_23_12, envios))
    assert r["leido"] is True and r["evidencia_id"]
    lec = r["lectura"]
    assert (lec["terminal"], lec["razon_social"]) == ("20270607", "HERENCIA SPA")
    assert lec["fecha_cierre"].startswith("2026-12-23T20:30:08") and lec["cierre_anterior"].startswith("2026-12-22T21:00:42")
    assert lec["compras"]["debito"] == {"cantidad": 40, "monto_clp": 248644} and lec["propinas"] == {"cantidad": 7, "monto_clp": 9194}
    assert lec["coherencia"] == {"suma_partes_clp": 307584, "total_leido_clp": 307604, "cuadra": False}
    assert any("$307.584" in a and "$307.604" in a for a in r["avisos"]), "avisa de inmediato que el voucher no suma"
    sugeridas = {p["concepto_id"]: p for p in r["partidas"]}
    assert sugeridas["tarjeta_credito"] == {"concepto_id": "tarjeta_credito", "monto_clp": 37760, "cantidad": 5}
    assert sugeridas["tarjeta_total_voucher"]["monto_clp"] == 307604 and sugeridas["propina_tarjeta"]["monto_clp"] == 9194
    # La imagen viaja tal cual al proveedor (sin recortes) y se pide solo transcribir.
    # Como no cuadraba, hubo una relectura (más llamadas); la primera lleva la imagen original.
    (_, cabeceras, cuerpo) = envios[0]
    assert cabeceras == {"x-goog-api-key": "clave-de-prueba"}
    assert cuerpo["contents"][0]["parts"][1]["inline_data"]["data"] == base64.b64encode(JPG).decode()
    assert "NUNCA inventes" in cuerpo["systemInstruction"]["parts"][0]["text"]
    # Leer no cambia el cierre: nada entra hasta confirmar.
    assert n.estado(actor(c, "u-caja"), EMP, turno)["partidas"] == {}


def test_confirmar_lo_leido_activa_las_validaciones_en_la_ventana_del_voucher(n, c, sucursal):  # noqa: F811
    turno = turno_con_tarjeta(n, c, sucursal)
    caja = actor(c, "u-caja")
    ahora = datetime.now().astimezone()
    voucher = {**FOTO_23_12, "fecha_cierre": (ahora + timedelta(hours=1)).isoformat(), "cierre_anterior": (ahora - timedelta(days=1)).isoformat(),
               "compras": {"credito": _bloque(1, 4000), "debito": _bloque(1, 6000), "efectivo": _bloque(0, 0), "prepago": _bloque(0, 0), "total": _bloque(2, 10000)},
               "propinas": _bloque(0, 0)}
    r = n.leer_voucher(caja, EMP, turno, "cierre.jpg", "image/jpeg", JPG, proveedor=proveedor(voucher))
    assert r["avisos"] == [] and r["lectura"]["coherencia"]["cuadra"] is True
    antes = {v["codigo"] for v in n.estado(caja, EMP, turno)["validaciones"]}
    assert "voucher_sin_confirmar" in antes, "leído pero sin confirmar: lo dice"
    n.registrar_partidas(caja, EMP, turno, r["partidas"], origen="voucher")
    e = n.estado(caja, EMP, turno)
    v = {x["codigo"]: x for x in e["validaciones"]}
    assert v["voucher_ventana"]["nivel"] == "ok" and "$10.000" in v["voucher_ventana"]["texto"] and v["voucher_suma"]["nivel"] == "ok"
    assert "voucher_cantidad" not in v and "voucher_vs_sistema" not in v, "con el período del voucher se compara en su ventana, no contra el turno"
    assert e["tarjeta"]["ventana"]["sistema_clp"] == 10000 and e["tarjeta"]["voucher"]["lectura"]["proveedor"] == "gemini"
    # El total de Getnet no coincide con lo cobrado en esa ventana: error con la diferencia.
    n.leer_voucher(caja, EMP, turno, "otro.jpg", "image/jpeg", JPG, proveedor=proveedor({**voucher, "compras": {**voucher["compras"], "total": _bloque(3, 12500)}}))
    v = {x["codigo"]: x for x in n.estado(caja, EMP, turno)["validaciones"]}
    assert v["voucher_ventana"]["nivel"] == "error" and "$2.500" in v["voucher_ventana"]["texto"]
    assert v["voucher_cantidad"]["nivel"] == "aviso"
    # Un voucher de un período anterior (sin cobros del sistema en esa ventana) se compara contra ese período, no contra el turno de hoy.
    pasado = {**voucher, "fecha_cierre": (ahora - timedelta(days=2)).isoformat(), "cierre_anterior": (ahora - timedelta(days=5)).isoformat(),
              "compras": {**voucher["compras"], "total": _bloque(0, 0)}}
    n.leer_voucher(caja, EMP, turno, "tercero.jpg", "image/jpeg", JPG, proveedor=proveedor(pasado))
    e = n.estado(caja, EMP, turno)
    assert {x["codigo"]: x for x in e["validaciones"]}["voucher_ventana"]["nivel"] == "ok" and e["tarjeta"]["ventana"]["sistema_clp"] == 0


def test_si_no_se_puede_leer_la_foto_se_guarda_igual(n, c, sucursal, monkeypatch):  # noqa: F811
    turno = turno_con_tarjeta(n, c, sucursal)
    caja = actor(c, "u-caja")
    monkeypatch.setattr(vision, "proveedor_configurado", lambda *a, **k: None)
    r = n.leer_voucher(caja, EMP, turno, "a.jpg", "image/jpeg", JPG)
    assert r["leido"] is False and r["partidas"] == [] and "no está activa" in r["avisos"][0]
    caida = n.leer_voucher(caja, EMP, turno, "b.jpg", "image/jpeg", JPG, proveedor=proveedor(vision.VisionFallida("el proveedor de visión respondió 503", transitoria=False)))
    assert caida["leido"] is False and "No pude leer" in caida["avisos"][0]
    otra = n.leer_voucher(caja, EMP, turno, "c.jpg", "image/jpeg", JPG, proveedor=proveedor({"tipo": "otro"}))
    assert otra["leido"] is False and "no parece el voucher" in otra["avisos"][0]
    sin_total = n.leer_voucher(caja, EMP, turno, "d.jpg", "image/jpeg", JPG, proveedor=proveedor({"tipo": "cierre_terminal", "compras": {"total": {"monto": None}}}))
    assert sin_total["leido"] is False
    assert len(n.estado(caja, EMP, turno)["evidencias"]) == 4, "las cuatro fotos quedaron guardadas tal cual, aunque ninguna se pudo leer"
    assert c.execute("SELECT count(*) FROM caja_voucher_lecturas WHERE turno_id = %s", (turno,)).fetchone()[0] == 0
    with pytest.raises(Denegado):
        n.leer_voucher(actor(c, "u-caja2"), EMP, turno, "e.jpg", "image/jpeg", JPG, proveedor=proveedor(FOTO_23_12))


def test_la_normalizacion_no_inventa_ni_acepta_basura():
    lec = lectura_voucher.normalizar({"tipo": "cierre_terminal", "fecha_cierre": "mañana", "cierre_anterior": "22/12/2026 21:00",
                                      "compras": {"credito": {"cantidad": -3, "monto": "x"}, "total": {"cantidad": 2, "monto": 1000}}, "propinas": None})
    assert lec["fecha_cierre"] is None and lec["cierre_anterior"].startswith("2026-12-22T21:00:00")
    assert lec["compras"]["credito"] == {"cantidad": None, "monto_clp": None}, "un negativo o un texto no se convierte en número"
    assert lec["compras"]["total"]["monto_clp"] == 1000 and lec["propinas"] == {"cantidad": None, "monto_clp": None}
    assert lec["coherencia"] == {"suma_partes_clp": 0, "total_leido_clp": 1000, "cuadra": False}
    assert lectura_voucher.normalizar({"tipo": "inventado"})["tipo"] == "otro"


def test_el_proveedor_compatible_con_openai_tambien_lee(n, c, sucursal):  # noqa: F811
    turno = turno_con_tarjeta(n, c, sucursal)
    visto = []

    def post(url_, cabeceras, cuerpo):
        visto.append((url_, cabeceras, cuerpo))
        return {"choices": [{"message": {"content": json.dumps(FOTO_23_12)}}]}
    p = vision.ProveedorOpenAI("k", "modelo-x", "http://127.0.0.1:9", post=post)
    r = n.leer_voucher(actor(c, "u-caja"), EMP, turno, "a.jpg", "image/jpeg", JPG, proveedor=p)
    assert r["leido"] is True and visto[0][0] == "http://127.0.0.1:9/chat/completions" and visto[0][2]["model"] == "modelo-x"


def _secuencia(*respuestas, capturas=None):
    """Proveedor Gemini que contesta en orden (la lectura, luego la caja del papel, luego la relectura)."""
    cola = list(respuestas)

    def post(url_, cabeceras, cuerpo):
        if capturas is not None:
            capturas.append(cuerpo)
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(cola.pop(0))}]}}]}
    p = vision.ProveedorGemini("clave-de-prueba", post=post)
    p.espera_reintento = 0
    return p


def test_si_no_cuadra_se_relee_una_vez_y_solo_se_acepta_si_ahora_cuadra():
    buena = {**FOTO_23_12, "compras": {**FOTO_23_12["compras"], "credito": _bloque(5, 37780)}}
    # Sin recorte posible (la caja no viene): la relectura va con la imagen original y la pista de que no cuadró.
    capturas: list = []
    lec = lectura_voucher.leer(_secuencia(FOTO_23_12, {"sin": "caja"}, buena, capturas=capturas), JPG, "image/jpeg")
    assert lec["coherencia"]["cuadra"] is True and lec["relectura"] is True and lec["compras"]["credito"]["monto_clp"] == 37780
    assert "no cuadran" in capturas[-1]["contents"][0]["parts"][0]["text"] and "307584" in capturas[-1]["contents"][0]["parts"][0]["text"]
    # Si la relectura sigue sin cuadrar, se conserva la primera lectura (no se acepta lo que no suma) y no se marca como releída.
    lec = lectura_voucher.leer(_secuencia(FOTO_23_12, {"sin": "caja"}, FOTO_23_12), JPG, "image/jpeg")
    assert lec["coherencia"]["cuadra"] is False and "relectura" not in lec and lec["compras"]["credito"]["monto_clp"] == 37760
    # Si cuadra a la primera, no hay segunda llamada.
    capturas = []
    lectura_voucher.leer(_secuencia(buena, capturas=capturas), JPG, "image/jpeg")
    assert len(capturas) == 1


def test_el_total_de_anulaciones_se_suma_de_sus_partes_y_no_se_lee_el_total_neto():
    # Bajo ANULACIONES el voucher imprime un «TOTAL» que es el neto de la jornada (307.604): no es el total de anulaciones.
    voucher = {**FOTO_23_12, "anulaciones": {**{m: _bloque(0, 0) for m in ("credito", "debito", "efectivo", "prepago")}, "total": _bloque(49, 307604)}}
    lec = lectura_voucher.normalizar(voucher)
    assert lec["anulaciones"]["total"] == {"cantidad": 0, "monto_clp": 0}
    con = lectura_voucher.normalizar({**FOTO_23_12, "anulaciones": {"credito": _bloque(1, 3000), "debito": _bloque(2, 5000)}})
    assert con["anulaciones"]["total"] == {"cantidad": 3, "monto_clp": 8000}
    assert lectura_voucher.normalizar({"tipo": "cierre_terminal"})["anulaciones"]["total"] == {"cantidad": None, "monto_clp": None}


def test_el_recorte_del_papel_se_amplia_y_la_relectura_lo_usa():
    import io

    from PIL import Image
    foto = io.BytesIO()
    Image.new("RGB", (960, 1280), "white").save(foto, "JPEG")
    buena = {**FOTO_23_12, "compras": {**FOTO_23_12["compras"], "credito": _bloque(5, 37780)}}
    capturas: list = []
    lec = lectura_voucher.leer(_secuencia(FOTO_23_12, {"caja": [330, 486, 903, 1000]}, buena, capturas=capturas), foto.getvalue(), "image/jpeg")
    assert lec["relectura"] is True
    enviado = base64.b64decode(capturas[-1]["contents"][0]["parts"][1]["inline_data"]["data"])
    recorte = Image.open(io.BytesIO(enviado))
    assert recorte.width > 960 * 0.5 * 2 and recorte.size != (960, 1280), "la relectura recibe solo el papel, ampliado"
    # Una caja absurda (casi nula o fuera de rango) se ignora y se relee con la foto entera.
    assert lectura_voucher._recorte_del_papel(_secuencia({"caja": [10, 10, 20, 20]}), foto.getvalue(), "image/jpeg") is None
    assert lectura_voucher._recorte_del_papel(_secuencia({"caja": [0, 0, 1500, 900]}), foto.getvalue(), "image/jpeg") is None
    assert lectura_voucher._recorte_del_papel(_secuencia({"caja": [0, 0, 900, 900]}), JPG, "application/pdf") is None
