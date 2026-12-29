"""Ciclo completo de abastecimiento en /bodega con navegador real contra la demo local (datos sintéticos).

    FADWA_FRONT=http://127.0.0.1:3001 DEMO_CLAVE=... DEMO_TOTP=... python -u scripts/e2e_bodega_ciclo.py

Recorre el trabajo de punta a punta, cada paso con quien lo hace: gerencia crea el insumo -> bodega pide la compra ->
administración la convierte en orden y la aprueba -> bodega recibe contra la orden -> administración registra la factura ->
se anota el pago -> bodega cuenta y deja una diferencia -> administración la ajusta -> bodega anota una temperatura.
Al final comprueba que el stock quedó como debe. Falla con código distinto de cero si algo no se comporta como se espera."""
from __future__ import annotations

import time
import datetime as dt
import sys
import uuid

from playwright.sync_api import expect, sync_playwright

import e2e_bodega as b
from e2e_bodega import comprobar, entrar, pestana


def sesion(nav, usuario: str, con_totp: bool):
    page = nav.new_context(viewport={"width": 1440, "height": 1000}).new_page()
    page.set_default_timeout(15000)
    entrar(page, usuario, con_totp)
    return page


def ultimo(select, patron: str) -> str:
    """Etiqueta de la última opción que contiene `patron` (la más reciente)."""
    # La lista del selector llega después de cargar la pantalla: se espera en vez de leerla en el acto.
    fin = time.time() + 10
    while True:
        coinciden = [o for o in select.locator("option").all_inner_texts() if patron in o]
        if coinciden or time.time() > fin:
            return coinciden[-1]
        select.page.wait_for_timeout(250)


def main() -> int:
    b.SALIDA.mkdir(parents=True, exist_ok=True)
    marca = uuid.uuid4().hex[:5]
    leche = f"Leche UX {marca}"
    folio = str(int(dt.datetime.now().timestamp()))[-8:]
    comprobante = f"TRF-{marca}"
    with sync_playwright() as pw:
        nav = pw.chromium.launch(headless=True)

        print("\n== 1. Gerencia crea el insumo", flush=True)
        g = sesion(nav, "gerente", True)
        pestana(g, "Insumos")
        g.get_by_label("Nombre").fill(leche)
        g.get_by_label("¿En qué se cuenta?").select_option("ml")
        g.get_by_role("button", name="Guardar insumo").click()
        expect(g.get_by_role("cell", name=leche)).to_have_count(1)
        comprobar(True, f"insumo «{leche}» creado")

        print("\n== 2. Bodega pide la compra", flush=True)
        bo = sesion(nav, "bodega", False)
        pestana(bo, "Pedir")
        comprobar(bo.get_by_role("heading", name="Pedir compra").bounding_box()["y"] < 450, "«Pedir compra» es lo primero de la pestaña, sin bajar por la pantalla")
        bo.get_by_label("Insumo").first.select_option(label=leche)
        bo.get_by_label("Cantidad (paquetes)").fill("3")
        bo.get_by_label("Para qué o por qué").fill("se acaba el viernes")
        bo.get_by_role("button", name="Enviar solicitud").click()
        comprobar("Solicitud enviada" in b.aviso(bo), "la solicitud se envía")
        expect(bo.locator("tr", has_text=leche)).to_have_count(1)
        comprobar(True, "y aparece en «Solicitudes recientes»")

        print("\n== 3. Administración la convierte en orden y la aprueba", flush=True)
        ad = sesion(nav, "administra", True)
        pestana(ad, "Por aprobar")
        sol = ad.locator("li", has_text=leche).first
        sol.get_by_label("Proveedor").select_option(index=1)
        sol.get_by_role("button", name="Crear orden").click()
        comprobar("Orden de compra creada" in b.aviso(ad), "la solicitud se convierte en orden en borrador")
        orden = ad.locator("li", has_text=leche).filter(has=ad.get_by_role("button", name="Aprobar")).first
        expect(orden).to_be_visible()
        orden.get_by_role("button", name="Aprobar").click()
        expect(ad.locator(".aviso").first).to_contain_text("Orden aprobada")
        comprobar(True, "la orden se aprueba")

        print("\n== 4. Bodega recibe contra la orden", flush=True)
        pestana(bo, "Recibir compra")
        bo.reload(); bo.wait_for_selector("h1:has-text('Bodega')"); pestana(bo, "Recibir compra")
        sel = bo.get_by_label("¿Responde a una orden o pedido?")
        sel.select_option(label=ultimo(sel, "Orden ·"))
        comprobar(bo.get_by_label("Producto").input_value() != "", "elegir la orden rellena el producto")
        comprobar(bo.get_by_label("Cuántos llegaron").input_value() == "3", "y la cantidad pedida (3)")
        bo.get_by_label("Cuántos ml trae cada uno").fill("1000")
        comprobar("3.000 ml" in bo.get_by_test_id("entrada-0").inner_text(), "la vista previa dice cuánto entra: 3.000 ml")
        bo.get_by_role("button", name="Guardar recepción").click()
        comprobar("Recepción registrada" in b.aviso(bo), "la recepción se registra")
        pestana(bo, "Qué tengo")
        bo.get_by_test_id("buscar-insumo").fill(leche)
        fila_loc = bo.locator("section", has=bo.get_by_role("heading", name="Todo el inventario")).locator("tr", has_text=leche).first
        try:
            expect(fila_loc).to_contain_text("2.500", timeout=8000)   # el inventario se repinta tras el ajuste: se espera, no se lee de inmediato
        except AssertionError:
            pass
        fila = fila_loc.inner_text()
        comprobar("3.000" in fila, f"el stock subió a 3.000 ml: {fila.splitlines()[0]} … {fila.splitlines()[-1] if len(fila.splitlines()) > 1 else ''}")

        print("\n== 5. Administración registra la factura", flush=True)
        pestana(ad, "Órdenes y facturas")
        ad.reload(); ad.wait_for_selector("h1:has-text('Bodega')"); pestana(ad, "Órdenes y facturas")
        comprobar(ad.get_by_role("heading", name="Órdenes abiertas").bounding_box()["y"] < 500, "las órdenes abiertas van primero")
        comprobar(ad.get_by_test_id("plegable-proveedores").evaluate("e => !e.open"), "«Proveedores» y la carga de XML quedan plegados")
        fac = ad.locator("section", has=ad.get_by_role("heading", name="Registrar factura de proveedor"))
        fac.get_by_label("Proveedor").select_option(index=1)
        fac.get_by_label("Folio").fill(folio)
        fac.get_by_label("Fecha de emisión").fill(dt.date.today().isoformat())
        opciones = fac.get_by_label("Orden de compra (opcional")
        etiquetas = opciones.locator("option").all_inner_texts()
        comprobar(len(etiquetas) > 1, f"la orden recibida sigue disponible para facturar ({len(etiquetas) - 1} orden(es) del proveedor)")
        if len(etiquetas) > 1:
            opciones.select_option(index=len(etiquetas) - 1)
            comprobar(fac.get_by_label("Insumo").first.input_value() != "", "elegir la orden trae sus líneas a la factura")
        else:
            fac.get_by_label("Insumo").first.select_option(label=leche)
            fac.get_by_label("Cantidad (paquetes)").first.fill("3")
        fac.get_by_label("Precio facturado por paquete $").first.fill("2400")
        comprobar(fac.get_by_role("button", name="Registrar factura").is_disabled(), "sin el total de la factura no deja registrarla (sin total no se podría pagar)")
        comprobar("7200" in (fac.get_by_label("Total de la factura").get_attribute("placeholder") or ""), "y sugiere cuánto suman las líneas sin IVA (7200)")
        fac.get_by_label("Total de la factura").fill("8568")
        fac.get_by_label("Vence el").fill((dt.date.today() + dt.timedelta(days=30)).isoformat())
        fac.get_by_role("button", name="Registrar factura").click()
        comprobar("Factura registrada" in b.aviso(ad), f"la factura se registra: {b.aviso(ad)[:80]}")
        ad.screenshot(path=str(b.SALIDA / "10-facturas.png"), full_page=True)

        print("\n== 6. Se anota el pago", flush=True)
        pestana(ad, "Pagar")
        pago = ad.locator("section", has=ad.get_by_role("heading", name="Anotar un pago hecho"))
        pago.get_by_label("Proveedor").select_option(index=1)
        pago.get_by_label("N° de comprobante").fill(comprobante)
        ad.get_by_label(f"Monto para la factura {folio}").locator("xpath=following-sibling::button").click()
        comprobar(pago.get_by_role("button", name="Anotar pago").is_enabled(), "con la factura elegida («Todo») el pago queda listo")
        pago.get_by_role("button", name="Anotar pago").click()
        comprobar("anotado" in b.aviso(ad), f"el pago se anota: {b.aviso(ad)[:80]}")

        print("\n== 7. Conteo con diferencia y ajuste", flush=True)
        pestana(bo, "Contar stock")
        bo.get_by_label("2. ¿Qué insumo?").select_option(label=f"{leche} (ml)")
        bo.get_by_label("3. ¿Cuánto hay?").fill("2500")
        bo.get_by_role("button", name="Guardar conteo").click()
        expect(bo.locator(".aviso").first).to_contain_text("diferencia")
        comprobar(True, "contar 2.500 de 3.000 deja una diferencia")
        pestana(ad, "Por aprobar")
        fila = ad.locator("li", has_text=leche).first
        fila.get_by_label("Motivo").fill("derrame en la cámara")
        fila.get_by_role("button", name="Ajustar", exact=True).click()
        expect(ad.locator(".aviso").first).to_contain_text("Ajuste aprobado")
        comprobar(True, "administración ajusta con su motivo")
        pestana(bo, "Qué tengo")
        bo.get_by_test_id("buscar-insumo").fill(leche)
        fila = bo.locator("section", has=bo.get_by_role("heading", name="Todo el inventario")).locator("tr", has_text=leche).first.inner_text()
        comprobar("2.500" in fila, "el stock quedó en 2.500 ml")

        print("\n== 8. Temperatura", flush=True)
        b.pestana(bo, "Temperaturas")   # hoja única del grupo «Control sanitario»: se entra por su grupo en el menú
        bo.get_by_label("Equipo (ej. refrigerador 1)").fill(f"Refrigerador {marca}")
        bo.get_by_label("Temperatura °C").fill("3")
        bo.get_by_role("button", name="Registrar", exact=True).click()
        expect(bo.locator(".aviso").first).to_contain_text("Temperatura registrada")
        comprobar(True, "la temperatura dentro de rango se registra")
        expect(bo.locator("tr", has_text=f"Refrigerador {marca}")).to_have_count(1)
        comprobar(True, "y queda en el registro del período")
        nav.close()
    print(f"\n{'FALLARON ' + str(len(b.fallos)) if b.fallos else 'TODO OK'} · capturas en {b.SALIDA}", flush=True)
    return 1 if b.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
