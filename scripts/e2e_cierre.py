"""Cierre de caja estructurado con navegador real contra la demo local (datos sintéticos).

    # La demo debe arrancar con VISION_PROVEEDOR=openai VISION_API_KEY=prueba VISION_URL_BASE=http://127.0.0.1:8899/v1 VISION_MODELO=simulado
    # (este script levanta ese proveedor de visión simulado en el puerto 8899).
    FADWA_FRONT=http://127.0.0.1:3001 DEMO_CLAVE=... DEMO_TOTP=... python -u scripts/e2e_cierre.py

La cajera abre turno y cobra (efectivo y tarjeta); anota el voucher de Getnet (con un error a propósito que el sistema detecta), sube la foto
tal cual, anota propinas y quiénes trabajaron; imprime. Gerencia cambia el papel, el encabezado y el nombre de un ítem desde el mantenedor y el
cambio se ve en el documento de la cajera; y las propinas del mes quedan repartidas. Falla con código distinto de cero si algo no se comporta."""
from __future__ import annotations

import base64
import datetime as dt
import json
import re
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import expect, sync_playwright

import e2e_bodega as b
from e2e_bodega import FRONT, comprobar

# PNG mínimo válido (1x1): la evidencia se guarda tal cual, sin tocarla.
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")


class ProveedorSimulado:
    """Proveedor de visión simulado (compatible con OpenAI). El servicio lo usa con VISION_PROVEEDOR=openai y VISION_URL_BASE=http://127.0.0.1:8899/v1.
    Responde como si hubiera leído el voucher de Getnet de este recorrido y anota qué imagen le llegó."""
    recibidas: list[bytes] = []
    inicio = dt.datetime.now().astimezone() - dt.timedelta(seconds=2)   # el período del voucher parte justo antes de esta corrida (la demo guarda corridas anteriores)

    @classmethod
    def iniciar(cls, puerto: int = 8899):
        class Manejador(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                for parte in cuerpo["messages"][1]["content"]:
                    if parte.get("type") == "image_url":
                        cls.recibidas.append(base64.b64decode(parte["image_url"]["url"].split(",", 1)[1]))
                ahora = dt.datetime.now().astimezone().replace(microsecond=0)
                voucher = {"tipo": "cierre_terminal", "terminal": "20270607", "razon_social": "HERENCIA SPA",
                           "fecha_cierre": (ahora + dt.timedelta(hours=1)).isoformat(), "cierre_anterior": cls.inicio.replace(microsecond=0).isoformat(),
                           "compras": {"credito": {"cantidad": 1, "monto": 5900}, "debito": {"cantidad": 1, "monto": 3500}, "efectivo": {"cantidad": 0, "monto": 0},
                                       "prepago": {"cantidad": 0, "monto": 0}, "total": {"cantidad": 2, "monto": 9400}},
                           "anulaciones": {k: {"cantidad": 0, "monto": 0} for k in ("credito", "debito", "efectivo", "prepago", "total")},
                           "propinas": {"cantidad": 1, "monto": 900}, "vueltos": {"cantidad": 0, "monto": 0}}
                salida = json.dumps({"choices": [{"message": {"content": json.dumps(voucher)}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(salida)))
                self.end_headers()
                self.wfile.write(salida)

            def log_message(self, *a):  # silencio
                pass
        servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        return servidor


def cabeceras():
    return {"Idempotency-Key": uuid.uuid4().hex}


def cobrar(ctx, producto: str, medio: str, monto: int, mesa: str) -> None:
    api = FRONT + "/api"
    cuenta = ctx.request.post(f"{api}/cafeteria/cuentas", data={"sucursal_id": "CENTRO", "modalidad": "ordinaria", "mesa_id": mesa}, headers=cabeceras()).json()["cuenta_id"]
    ctx.request.post(f"{api}/cafeteria/cuentas/{cuenta}/lineas", data={"items": [{"producto_id": producto, "cantidad": 1}]}, headers=cabeceras())
    r = ctx.request.post(f"{api}/cafeteria/cuentas/{cuenta}/pagos", data={"medio": medio, "monto_clp": monto, "referencia_externa": f"{medio}-{uuid.uuid4().hex[:8]}"}, headers=cabeceras())
    assert r.status == 200, r.text()


def restablecer_mantenedor(ger) -> None:
    """Deja el mantenedor como de fábrica para que la prueba se pueda repetir."""
    api = f"{FRONT}/api/cafeteria/cierre"
    ger.request.put(f"{api}/conceptos/tarjeta_debito", data={"nombre": "Débito"})
    ger.request.put(f"{api}/productos/pie/titular", data={"titular_id": "fadwa"})
    ger.request.put(f"{api}/plantillas/cierre", data={"papel": "termico80", "copias": 1, "encabezado": ["Cafetería Fadwa"], "pie": ["Documento de control interno"]})


def arqueo_exacto(monto: int) -> dict:
    """Billetes y monedas, de mayor a menor, que suman exactamente `monto` (múltiplo de $10)."""
    arqueo = {}
    for d in (20000, 10000, 5000, 2000, 1000, 500, 100, 50, 10):
        arqueo[str(d)], monto = divmod(monto, d)
    assert monto == 0
    return arqueo


def cerrar_si_hay_abierto(ctx) -> None:
    """Corridas repetidas: si quedó un turno abierto de antes, se cierra contando exactamente lo esperado (billetes y monedas de mayor a menor)."""
    estado = ctx.request.get(f"{FRONT}/api/cafeteria/caja/CENTRO/estado").json()
    turno = estado.get("turno")
    if not turno:
        return
    resto, arqueo = int(turno["totales"]["efectivo_esperado_clp"]), {}
    for d in (20000, 10000, 5000, 2000, 1000, 500, 100, 50, 10):
        arqueo[str(d)], resto = divmod(resto, d)
    assert resto == 0, "el efectivo esperado debe ser múltiplo de $10 para contarlo"
    r = ctx.request.post(f"{FRONT}/api/cafeteria/caja/turnos/{turno['turno_id']}/cierre", data={"arqueo": arqueo}, headers=cabeceras())
    assert r.status == 200, r.text()


def main() -> int:
    b.SALIDA.mkdir(parents=True, exist_ok=True)
    simulado = ProveedorSimulado.iniciar()
    with sync_playwright() as pw:
        nav = pw.chromium.launch(headless=True)
        ctx = nav.new_context(viewport={"width": 1440, "height": 1000})
        ctx.add_init_script("window.__impresiones = []; window.print = () => window.__impresiones.push({clase: document.body.className, papel: document.querySelector('.cierre-imprimible')?.dataset.papel, texto: document.querySelector('.cierre-imprimible')?.innerText || ''})")
        caja = ctx.new_page()
        caja.set_default_timeout(15000)

        print("\n== 1. La cajera abre turno y cobra", flush=True)
        b.entrar(caja, "cajera", False)
        ger = nav.new_context(viewport={"width": 1440, "height": 1000}).new_page(); ger.set_default_timeout(15000)
        b.entrar(ger, "gerente", True)
        restablecer_mantenedor(ger)
        mes = ger.evaluate("new Date().toISOString().slice(0, 7)")
        base = {p["nombre"]: p["total_clp"] for p in ger.request.get(f"{FRONT}/api/cafeteria/cierre/CENTRO/propinas?mes={mes}").json()["personas"]}
        cerrar_si_hay_abierto(ctx)
        caja.goto(FRONT + "/caja")
        caja.get_by_role("tab", name="Turno", exact=True).click()
        expect(caja.get_by_role("heading", name=re.compile("Abrir caja|Turno abierto"))).to_be_visible()
        if caja.get_by_role("button", name="Abrir turno").count():
            caja.get_by_label("Fondo inicial (pesos)").fill("114180")
            caja.get_by_label("Nota", exact=False).fill("apertura de prueba")
            caja.get_by_role("button", name="Abrir turno").click()
        expect(caja.get_by_text("Turno abierto")).to_be_visible()
        # Gerencia declara que el pie de limón es de la Fundación (desde el mantenedor) y la cajera lo vende junto con lo de Fadwa.
        ger.goto(FRONT + "/gestion?seccion=finanzas&pestana=cierre")
        titular_pie = ger.get_by_label("Titular de Pie de limón")
        expect(titular_pie).to_be_visible()
        titular_pie.select_option("fundacion")
        expect(ger.locator(".aviso").first).to_contain_text("ahora es de Fundación")
        comprobar(True, "gerencia pasa el «Pie de limón» a la Fundación desde el mantenedor")
        cobrar(ctx, "capuccino", "efectivo", 3200, "M1")
        cobrar(ctx, "pie", "efectivo", 3300, "M4")
        cobrar(ctx, "sandwich", "tarjeta", 5900, "M2")
        cobrar(ctx, "jugo", "tarjeta", 3500, "M3")
        caja.reload(); caja.get_by_role("tab", name="Turno", exact=True).click()
        cierre = caja.get_by_test_id("datos-cierre")
        expect(cierre).to_be_visible()
        resumen = cierre.inner_text()
        comprobar("Debería haber $120.680" in resumen and "$9.400" in resumen, "el sistema ya calculó el efectivo esperado ($114.180 + $3.200 + $3.300) y la tarjeta ($9.400) sin que la cajera anote nada")
        comprobar("falta anotar el voucher" in caja.get_by_test_id("validaciones-cierre").inner_text(), "y avisa que falta el voucher de Getnet")
        comprobar("Fundación (en el POS): se rinde aparte, no es venta de Fadwa" in resumen and "$3.300" in resumen, "lo vendido de la Fundación se separa solo: $3.300 que se rinden aparte")
        comprobar("Venta propia de Fadwa" in resumen and "$12.600" in resumen, "y la venta propia de Fadwa es lo demás: $12.600 (café $3.200 + tarjeta $9.400)")

        print("\n== 2. Voucher de Getnet con un error a propósito", flush=True)
        def monto(nombre: str, valor: str, cantidad: str | None = None):
            fila = cierre.locator("div.fila", has=caja.get_by_label(f"{nombre} $", exact=False)).first
            fila.get_by_label(f"{nombre} $").fill(valor)
            if cantidad is not None:
                fila.get_by_label("N.º").fill(cantidad)
        monto("Crédito", "5.900", "1"); monto("Débito", "3.500", "1"); monto("Prepago", "0", "0"); monto("Total ventas del voucher", "9.420", "2")
        cierre.get_by_role("button", name="Guardar datos del cierre").click()
        expect(caja.get_by_test_id("validaciones-cierre")).to_contain_text("No cuadra")
        validaciones = caja.get_by_test_id("validaciones-cierre").inner_text()
        comprobar("suman $9.400" in validaciones and "$9.420" in validaciones, "las partes del voucher suman $9.400 y el total dice $9.420: el sistema lo detecta solo")
        comprobar("diferencia de $20" in validaciones, "y dice cuánto: $20")
        monto("Total ventas del voucher", "9.400", "2")
        cierre.get_by_role("button", name="Guardar datos del cierre").click()
        comprobar(cierre.get_by_label("Motivo de la corrección", exact=False).is_visible(), "corregir un monto ya anotado pide el motivo")
        cierre.get_by_role("button", name="Guardar datos del cierre").click()
        comprobar("motivo" in cierre.locator("[role=alert]").first.inner_text().lower(), "y no deja guardar sin él")
        cierre.get_by_label("Motivo de la corrección", exact=False).fill("se leyó mal el total")
        cierre.get_by_role("button", name="Guardar datos del cierre").click()
        expect(caja.get_by_test_id("validaciones-cierre")).to_contain_text("cuadra consigo mismo")
        comprobar("coincide con lo cobrado" in caja.get_by_test_id("validaciones-cierre").inner_text(), "corregido: el voucher cuadra consigo mismo y con lo cobrado")
        comprobar("1 corrección" in cierre.inner_text() or "1 corrección(es)" in cierre.inner_text(), "el historial de la corrección queda registrado")

        print("\n== 3. Foto del voucher, propinas y personas", flush=True)
        cierre.get_by_test_id("subir-voucher").set_input_files({"name": "cierre-getnet.png", "mimeType": "image/png", "buffer": PNG})
        expect(cierre.get_by_role("link", name="cierre-getnet.png")).to_be_visible()
        comprobar(True, "la foto del voucher se guarda y queda a la vista")
        expect(caja.locator(".aviso").first).to_contain_text("leí el voucher")
        comprobar(bool(ProveedorSimulado.recibidas) and ProveedorSimulado.recibidas[-1] == PNG, "el proveedor de visión recibió la imagen idéntica, sin recortes ni censura")
        comprobar(cierre.locator("[data-leido=si]").count() >= 4, "los montos leídos quedan marcados para que la cajera los confirme (crédito, débito, total y propinas)")
        expect(caja.get_by_test_id("validaciones-cierre")).to_contain_text("lo que cubre el voucher")
        comprobar("mismo que Getnet" in caja.get_by_test_id("validaciones-cierre").inner_text(),
                  "con el período que informa el voucher, el sistema compara lo cobrado en esa misma ventana y coincide")
        href = cierre.get_by_role("link", name="cierre-getnet.png").get_attribute("href")
        bajada = ctx.request.get(FRONT + href if href.startswith("/") else href)
        comprobar(bajada.status == 200 and bajada.body() == PNG, "y vuelve idéntica a como se subió (sin recortes ni censura)")
        monto("Propinas con tarjeta (Getnet)", "900", "1"); monto("Propinas en efectivo", "1.000")
        cierre.get_by_label("cajera").check(); cierre.get_by_label("cocina").check()
        cierre.get_by_role("button", name="Guardar datos del cierre").click()
        expect(caja.get_by_text("Datos del cierre guardados")).to_be_visible()
        comprobar("propinas_sin_personas" not in cierre.inner_html() and "no se indicó quiénes" not in cierre.inner_text(), "con las dos personas del turno ya no avisa que falta asignarlas")

        print("\n== 4. Imprimir", flush=True)
        cierre.get_by_test_id("imprimir-cierre").click()
        imp = caja.evaluate("window.__impresiones")
        comprobar(len(imp) == 1 and "imprime-cierre" in imp[0]["clase"], "imprimir activa solo el documento del cierre")
        comprobar(imp[0]["papel"] == "termico80" and "Crédito (1)" in imp[0]["texto"] and "$5.900" in imp[0]["texto"], "el papel es térmico 80 mm y lleva el voucher anotado")
        caja.screenshot(path=str(b.SALIDA / "30-cierre-cajera.png"), full_page=True)

        print("\n== 5. Gerencia configura desde el mantenedor", flush=True)
        ger.goto(FRONT + "/gestion?seccion=finanzas&pestana=cierre")
        expect(ger.get_by_role("heading", name="Cierre de caja", exact=True)).to_be_visible()
        ger.get_by_role("tab", name="Ítems", exact=True).click()   # el mantenedor ahora son hojas
        fila = ger.get_by_test_id("concepto-tarjeta_debito")
        fila.get_by_label("Nombre de tarjeta_debito").fill("Débito (Redcompra)")
        fila.get_by_role("button", name="Guardar").click()
        expect(ger.locator(".aviso").first).to_contain_text("guardado")
        comprobar(True, "gerencia renombra un ítem desde el mantenedor")
        ger.get_by_role("tab", name="Impresión", exact=True).click()
        form = ger.locator("form", has=ger.get_by_role("heading", name="Cómo se imprime"))
        form.get_by_label("Papel").select_option("termico58")
        form.get_by_label("Encabezado", exact=False).fill("Cafetería Fadwa\nHerencia SpA\nChillán")
        form.get_by_role("button", name="Guardar documento").click()
        expect(ger.locator(".aviso").first).to_contain_text("guardado")
        comprobar(True, "y cambia el papel y el encabezado del documento")
        ger.get_by_role("tab", name="Propinas", exact=True).click()
        propinas = ger.locator("section", has=ger.get_by_role("heading", name="Propinas del mes"))
        expect(propinas.get_by_role("cell", name="cajera")).to_be_visible()
        despues = {p["nombre"]: p["total_clp"] for p in ger.request.get(f"{FRONT}/api/cafeteria/cierre/CENTRO/propinas?mes={mes}").json()["personas"]}
        comprobar(despues["cajera"] - base.get("cajera", 0) == 950 and despues["cocina"] - base.get("cocina", 0) == 950,
                  "las propinas del turno ($1.900) quedan repartidas en partes iguales: $950 para cada una")
        ger.screenshot(path=str(b.SALIDA / "31-cierre-mantenedor.png"), full_page=True)

        print("\n== 6. La cajera ve el cambio", flush=True)
        caja.reload(); caja.get_by_role("tab", name="Turno", exact=True).click()
        cierre = caja.get_by_test_id("datos-cierre")
        expect(cierre.get_by_label("Débito (Redcompra) $")).to_be_visible()
        comprobar(True, "el ítem renombrado aparece con su nuevo nombre")
        cierre.get_by_test_id("imprimir-cierre").click()
        imp = caja.evaluate("window.__impresiones")[-1]
        comprobar(imp["papel"] == "termico58" and "Herencia SpA" in imp["texto"] and "Chillán" in imp["texto"], "el documento sale en 58 mm con el encabezado nuevo")
        # Deja la demo lista para otra corrida: cierra el turno con el efectivo que el sistema esperaba (5×20.000 + 10.000 + 5.000 + 2.000 + 3×100 + 50 + 3×10).
        turno = caja.evaluate("fetch('/api/cafeteria/caja/CENTRO/estado', {credentials: 'include'}).then(r => r.json()).then(d => d.turno.turno_id)")
        cierre_api = ctx.request.post(f"{FRONT}/api/cafeteria/caja/turnos/{turno}/cierre", headers=cabeceras(),
                                      data={"arqueo": arqueo_exacto(120680), "declarado": {"tarjeta": 9400}})
        comprobar(cierre_api.status == 200, "el turno se cierra con el efectivo contado")
        planilla = ctx.request.get(f"{FRONT}/api/cafeteria/cierre/turnos/{turno}").json()["planilla"]
        comprobar(planilla["venta_segun_caja_clp"] == 3200 + 3300 + 9400 and planilla["venta_propia_clp"] == 3200 + 9400 and planilla["inicio_caja_conteo_clp"] == 120680, "la planilla en papel sale calculada: venta según caja $15.900, de la cual $3.300 son de la Fundación y $12.600 son de Fadwa")
        ger.goto(FRONT + "/gestion?seccion=finanzas&pestana=cierre")
        liq = ger.get_by_test_id("titulares")
        expect(liq).to_contain_text("Total a rendir")
        texto = " ".join(liq.inner_text().split())
        total_rendir = int(re.search(r"Total a rendir \d+ \$([\d.]+)", texto).group(1).replace(".", ""))
        comprobar("Pie de limón" in texto and total_rendir >= 3300 and total_rendir % 3300 == 0,
                  f"la liquidación del mes de la Fundación muestra el Pie de limón y un total a rendir de ${total_rendir:,}".replace(",", "."))
        restablecer_mantenedor(ger)
        nav.close()
    simulado.shutdown()
    print(f"\n{'FALLARON ' + str(len(b.fallos)) if b.fallos else 'TODO OK'} · capturas en {b.SALIDA}", flush=True)
    return 1 if b.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
