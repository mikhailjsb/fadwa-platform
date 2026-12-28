"""Precios, cotizaciones, correcciones y descongelación de /bodega con navegador real contra la demo local (datos sintéticos).

    FADWA_FRONT=http://127.0.0.1:3001 DEMO_CLAVE=... DEMO_TOTP=... python -u scripts/e2e_bodega_complementos.py

Gerencia crea un insumo y bodega lo recibe (queda un lote y un precio pagado); administración anota un precio de comercio y una
cotización de proveedor y mira el historial y el reporte de correcciones; bodega marca el lote como congelado y lo descongela
en modo simulado. Falla con código distinto de cero si algo no se comporta como se espera."""
from __future__ import annotations

import sys
import uuid

from playwright.sync_api import expect, sync_playwright

import e2e_bodega as b
from e2e_bodega import comprobar, entrar, pestana
from e2e_bodega_ciclo import sesion


def main() -> int:
    b.SALIDA.mkdir(parents=True, exist_ok=True)
    marca = uuid.uuid4().hex[:5]
    azucar = f"Azúcar UX {marca}"
    with sync_playwright() as pw:
        nav = pw.chromium.launch(headless=True)

        print("\n== 1. Gerencia crea el insumo y bodega lo recibe", flush=True)
        g = sesion(nav, "gerente", True)
        pestana(g, "Insumos")
        g.get_by_label("Nombre").fill(azucar)
        g.get_by_label("¿En qué se cuenta?").select_option("g")
        g.get_by_role("button", name="Guardar insumo").click()
        expect(g.get_by_role("cell", name=azucar)).to_have_count(1)
        bo = sesion(nav, "bodega", False)
        pestana(bo, "Recibir compra")
        bo.get_by_label("1. ¿Quién lo entregó?").select_option(index=1)
        bo.get_by_label("Producto").select_option(label=azucar)
        bo.get_by_label("Cuántos llegaron").fill("5")
        bo.get_by_label("Cuántos g trae cada uno").fill("1000")
        bo.get_by_label("Precio de cada uno").fill("1000")
        bo.get_by_role("button", name="Guardar recepción").click()
        comprobar("Recepción registrada" in b.aviso(bo), "se recibieron 5 kg de azúcar a $1.000 el kilo")

        print("\n== 2. Administración anota precios", flush=True)
        ad = sesion(nav, "administra", True)
        pestana(ad, "Precios")
        fila = ad.locator("tr", has_text=azucar)
        expect(fila).to_have_count(1)
        comprobar("$1.000 / kg" in fila.inner_text(), f"«Lo que pagamos» muestra el último precio: {fila.inner_text().splitlines()[1] if len(fila.inner_text().splitlines()) > 1 else ''}")
        comprobar("sin referencia" in fila.inner_text(), "y dice «sin referencia» mientras no hay precio de mercado")
        ref = ad.locator("form", has=ad.get_by_role("heading", name="Anotar un precio de comercio"))
        comprobar(ref.get_by_role("button", name="Anotar precio").is_disabled(), "sin datos no deja anotar el precio de comercio")
        ref.get_by_label("Insumo").select_option(label=azucar)
        ref.get_by_label("Comercio").fill("Unimarc")
        ref.get_by_label("Producto").fill("Azúcar Iansa 1 kg")
        ref.get_by_label("Precio", exact=True).fill("1190")
        comprobar(ref.get_by_role("button", name="Anotar precio").is_enabled(), "con insumo, comercio, producto y precio queda listo")
        ref.get_by_role("button", name="Anotar precio").click()
        comprobar("Precio de mercado anotado" in b.aviso(ad), "el precio de comercio se anota")
        fila = ad.locator("tr", has_text=azucar)
        expect(fila).not_to_contain_text("sin referencia")
        comprobar("1.000" in fila.inner_text() and "Unimarc" in fila.inner_text(), f"queda como referencia sin IVA ($1.190 con IVA = $1.000): {' | '.join(fila.inner_text().split())[:100]}")

        cot = ad.locator("form", has=ad.get_by_role("heading", name="Anotar una cotización de proveedor"))
        comprobar(cot.get_by_role("button", name="Guardar cotización").is_disabled(), "sin datos no deja guardar la cotización")
        cot.get_by_label("Proveedor").select_option(index=1)
        cot.get_by_label("Insumo").select_option(label=azucar)
        cot.get_by_label("Precio", exact=True).fill("900")
        cot.get_by_role("button", name="Guardar cotización").click()
        expect(ad.locator(".aviso").first).to_contain_text("Cotización guardada")
        comprobar(True, "la cotización de proveedor se guarda")
        ad.locator("tr", has_text=azucar).get_by_role("button", name="Historial").click()
        hist = ad.locator("section", has=ad.get_by_role("heading", name=f"Historial de {azucar}"))
        expect(hist).to_be_visible()
        comprobar("$900" in hist.inner_text(), "el historial muestra la cotización de $900")
        ad.screenshot(path=str(b.SALIDA / "20-precios.png"), full_page=True)

        print("\n== 3. Correcciones", flush=True)
        pestana(ad, "Correcciones")
        comprobar(ad.get_by_role("heading", name="Reporte de correcciones").is_visible(), "el reporte de correcciones abre")
        ad.get_by_label("Reporte").select_option(index=1)
        ad.wait_for_timeout(800)
        comprobar(ad.get_by_role("link", name="Descargar para Excel").is_visible(), "y se puede descargar para Excel")

        print("\n== 4. Descongelación (simulada)", flush=True)
        pestana(bo, "Descongelación")
        bo.get_by_label("Insumo").select_option(label=f"{azucar} (g)")
        bo.wait_for_load_state("networkidle")
        lote = bo.locator("tbody tr").first
        expect(lote).to_contain_text("Marca como «congelado»")
        comprobar("Marca como «congelado»" in lote.inner_text(), "un lote ambiente avisa que hay que marcarlo congelado para descongelar")
        lote.get_by_role("combobox").select_option("congelado")
        expect(bo.locator(".aviso").first).to_contain_text("Condición actualizada")
        comprobar(True, "marcar el lote como congelado se guarda")
        bo.screenshot(path=str(b.SALIDA / "21-descongelacion-condicion.png"), full_page=True)
        lote = bo.locator("tbody tr").first
        comprobar(lote.get_by_placeholder("Porc.").input_value() == "2", "la pantalla propone 2 porciones")
        # No se toca el campo: tiene que enviar lo que muestra (antes mostraba 2 pero enviaba 1).
        lote.get_by_role("button", name="Descongelar").click()
        expect(bo.locator(".aviso").first).to_contain_text("Descongelación registrada")
        comprobar(True, "descongelar 2 porciones queda registrado (modo simulado)")
        lote = bo.locator("tbody tr", has_text="vigente").first   # no «la primera fila»: el orden de los lotes del día no está garantizado
        expect(lote).to_contain_text("2 porc.")   # la lista de porciones llega después de «descongelado vigente»: se espera a que aparezca
        comprobar("2 porc." in lote.inner_text() and "vigente" in lote.inner_text(), f"y el lote muestra la porción vigente con su vencimiento: {chr(32).join(lote.inner_text().split())[:140]}")
        lote.get_by_role("button", name="Usada").click()
        expect(bo.locator(".aviso").first).to_contain_text("Porción marcada como usada")
        comprobar(True, "la porción se marca como usada")
        bo.get_by_label("Demanda estimada").fill("4")
        bo.get_by_role("button", name="Sugerir por FEFO").click()
        expect(bo.get_by_text("Propuesta FEFO")).to_be_visible()
        comprobar(True, "«Sugerir por FEFO» entrega una propuesta")
        bo.screenshot(path=str(b.SALIDA / "21-descongelacion.png"), full_page=True)
        nav.close()
    print(f"\n{'FALLARON ' + str(len(b.fallos)) if b.fallos else 'TODO OK'} · capturas en {b.SALIDA}", flush=True)
    return 1 if b.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
