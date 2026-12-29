"""Pantalla /efectivo con navegador real: cortes X/Z por día y turno, y el estado vacío de un día sin turnos.

    FADWA_FRONT=http://127.0.0.1:3001 DEMO_CLAVE=... DEMO_TOTP=... python -u scripts/e2e_efectivo.py

Corre después de e2e_cierre (que deja un turno del día). Falla con código distinto de cero si algo no se comporta."""
from __future__ import annotations

import datetime as dt
import sys

from playwright.sync_api import expect, sync_playwright

import e2e_bodega as b
from e2e_bodega import FRONT, comprobar


def main() -> int:
    with sync_playwright() as pw:
        nav = pw.chromium.launch(headless=True)
        page = nav.new_context(viewport={"width": 1440, "height": 900}).new_page()
        page.set_default_timeout(15000)
        b.entrar(page, "gerente", True)
        page.goto(FRONT + "/efectivo")
        expect(page.get_by_role("heading", name="Cortes X y Z")).to_be_visible()
        fecha = page.get_by_test_id("fecha-corte-finanzas")
        turno = page.get_by_test_id("turno-corte-finanzas")
        comprobar(len(fecha.input_value()) == 10, "el selector de día existe y trae una fecha")

        print("\n== 1. Un día sin turnos lo dice, no queda mudo", flush=True)
        fecha.fill("2020-01-02")
        expect(page.get_by_text("No hubo turnos de caja ese día.")).to_be_visible()
        expect(turno).to_be_disabled()
        comprobar(True, "un día sin turnos muestra el aviso y deshabilita el selector")

        print("\n== 2. Un día con turnos permite generar el corte", flush=True)
        # La demo puede tener turnos de hoy o de ayer según la hora de la corrida: se busca el último día con turnos.
        hallado = False
        for atras in range(0, 4):
            dia = (dt.date.today() - dt.timedelta(days=atras)).isoformat()
            fecha.fill(dia)
            page.wait_for_timeout(600)
            if turno.is_enabled():
                hallado = True
                break
        comprobar(hallado, "hay un turno reciente para cortar")
        opciones = turno.locator("option")
        comprobar(opciones.count() >= 2, "el selector lista el turno con caja, quién y hora")
        turno.select_option(index=1)
        page.get_by_test_id("btn-corte-x").click()
        expect(page.get_by_test_id("vista-corte")).to_be_visible()
        expect(page.get_by_text("Corte X (parcial)").first).to_be_visible()
        comprobar(True, "el Corte X se genera y se ve")
        comprobar(page.get_by_role("link", name="Excel").count() == 1 and page.get_by_role("link", name="PDF").count() == 1, "ofrece Excel y PDF")
        print("\nTODO OK", flush=True)
        nav.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
