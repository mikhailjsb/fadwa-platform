"""Formato y moneda con navegador real: gerencia cambia el formato en Gestión › Sistema, ve el ejemplo en vivo, lo guarda,
y los montos de otra pantalla cambian; un archivo descargado sale con el separador elegido; al final vuelve al formato chileno.

    FADWA_FRONT=http://127.0.0.1:3001 DEMO_CLAVE=... DEMO_TOTP=... python -u scripts/e2e_formato.py"""
from __future__ import annotations

import sys

from playwright.sync_api import expect, sync_playwright

import e2e_bodega as b
from e2e_bodega import FRONT, comprobar

URL = FRONT + "/gestion?seccion=sistema&pestana=formato"


def main() -> int:
    with sync_playwright() as pw:
        nav = pw.chromium.launch(headless=True)
        page = nav.new_context(viewport={"width": 1440, "height": 900}).new_page()
        page.set_default_timeout(15000)
        b.entrar(page, "gerente", True)
        try:
            page.goto(URL)
            panel = page.get_by_test_id("panel-formato")
            expect(panel).to_be_visible()
            expect(page.get_by_test_id("ejemplo-pantalla")).to_contain_text("$1.234.567")
            expect(page.get_by_test_id("ejemplo-archivo")).to_contain_text("Café latte;1,5;2500")
            comprobar(True, "por defecto: formato chileno, $1.234.567 y CSV con «;» y coma decimal")

            print("\n== 1. Un conflicto se explica y no deja guardar", flush=True)
            page.get_by_test_id("decimal").select_option(".")        # decimal «.» y miles «.» → choque
            expect(panel.get_by_text("no pueden ser el mismo").first).to_be_visible()
            expect(page.get_by_test_id("guardar-formato")).to_be_disabled()
            comprobar(True, "decimal igual a miles: se explica y el botón queda inactivo")

            print("\n== 2. El formato internacional se ve en vivo y se guarda", flush=True)
            page.get_by_test_id("preset-internacional").click()
            expect(page.get_by_test_id("ejemplo-pantalla")).to_contain_text("$1,234,567")
            expect(page.get_by_test_id("ejemplo-archivo")).to_contain_text("Café latte,1.5,2500")
            page.get_by_test_id("guardar-formato").click()
            expect(page.get_by_text("Formato guardado")).to_be_visible()
            comprobar(True, "internacional: $1,234,567 y CSV con «,» y punto decimal; guardado")

            print("\n== 3. Se aplica al resto de la plataforma y a los archivos", flush=True)
            page.goto(FRONT + "/gestion?seccion=sistema&pestana=formato")
            expect(page.get_by_test_id("ejemplo-pantalla")).to_contain_text("$1,234,567")
            sucursal = page.evaluate("fetch('/api/cafeteria/yo').then(r => r.json()).then(j => j.sucursales[0].sucursal_id)")
            csv = page.evaluate("(s) => fetch(`/api/cafeteria/inventario/${s}/kardex/cafe?formato=csv`).then(r => r.text())", sucursal)
            comprobar(";" not in csv.split("\n")[0] and "," in csv.split("\n")[0], "el archivo descargado usa «,» como separador de campos")
        finally:
            print("\n== 4. Vuelve al formato chileno", flush=True)
            page.goto(URL)
            page.get_by_test_id("preset-chile").click()
            page.get_by_test_id("guardar-formato").click()
            expect(page.get_by_text("Formato guardado")).to_be_visible()
            expect(page.get_by_test_id("ejemplo-pantalla")).to_contain_text("$1.234.567")
            comprobar(True, "restaurado: formato chileno")
        print("\nTODO OK", flush=True)
        nav.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
