"""#384 (primer corte) con navegador real contra la demo local (datos sintéticos): el cierre de turno y el del día no proceden con cuentas abiertas.

    FADWA_FRONT=http://127.0.0.1:3001 DEMO_CLAVE=... DEMO_TOTP=... python -u scripts/e2e_cierre_cuentas.py
    (o:  E2E_ACCIONES=e2e_cierre_cuentas scripts/e2e_local.sh --acciones)

Recorrido: la cajera abre turno y deja dos cuentas abiertas (una con un café, una vacía). El cierre del turno las lista y bloquea «Cerrar turno»;
«Anular» lleva a la cuenta vacía y la anula con motivo; «Cobrar» lleva a la cuenta con saldo y la cobra; recién entonces el turno cierra.
Con el turno cerrado queda una cuenta olvidada: el resumen del día la lista y bloquea «Cerrar el día» (Administración), «Anular» la anula y el
botón se habilita. El día NO se cierra aquí (cerrarlo impediría abrir turnos a los otros recorridos); eso lo cubre la prueba de API.
Falla con código distinto de cero si algo no se comporta."""
from __future__ import annotations

import re
import sys
import uuid

from playwright.sync_api import expect, sync_playwright

import e2e_bodega as b
from e2e_bodega import FRONT, comprobar

API = FRONT + "/api"
SUC = "CENTRO"


def h():
    return {"Idempotency-Key": uuid.uuid4().hex}


def estado(ctx):
    return ctx.request.get(f"{API}/cafeteria/caja/{SUC}/estado").json()


def limpiar(ctx):
    """Corridas repetidas y otros recorridos: cobra (transferencia, no mueve el efectivo) o anula lo que haya quedado abierto, y cierra el turno."""
    e = estado(ctx)
    for x in e.get("cuentas_por_cerrar", []):
        if x["vacia"]:
            assert ctx.request.post(f"{API}/cafeteria/cuentas/{x['cuenta_id']}/anular", data={"motivo": "Limpieza previa del recorrido"}, headers=h()).status == 200
        else:
            r = ctx.request.post(f"{API}/cafeteria/cuentas/{x['cuenta_id']}/pagos",
                                 data={"medio": "transferencia", "monto_clp": x["saldo_clp"], "referencia_externa": uuid.uuid4().hex[:8]}, headers=h())
            assert r.status == 200, r.text()
    turno = estado(ctx).get("turno")
    if turno:
        resto, arqueo = int(turno["totales"]["efectivo_esperado_clp"]), {}
        for d in (20000, 10000, 5000, 2000, 1000, 500, 100, 50, 10):
            arqueo[str(d)], resto = divmod(resto, d)
        r = ctx.request.post(f"{API}/cafeteria/caja/turnos/{turno['turno_id']}/cierre", data={"arqueo": arqueo}, headers=h())
        assert r.status == 200, r.text()


def cuenta(ctx, mesa: str, con_cafe: bool) -> str:
    r = ctx.request.post(f"{API}/cafeteria/cuentas", data={"sucursal_id": SUC, "modalidad": "ordinaria", "mesa_id": mesa}, headers=h())
    assert r.status == 200, r.text()
    cid = r.json()["cuenta_id"]
    if con_cafe:
        r = ctx.request.post(f"{API}/cafeteria/cuentas/{cid}/lineas", data={"items": [{"producto_id": "capuccino", "cantidad": 1}]}, headers=h())
        assert r.status == 200, r.text()
    return cid


def pestana_turno(page):
    page.goto(FRONT + "/caja")
    page.get_by_role("tab", name="Turno", exact=True).click()


def main() -> int:
    b.SALIDA.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        nav = pw.chromium.launch(headless=True)
        ctx = nav.new_context(viewport={"width": 1440, "height": 1000})
        caja = ctx.new_page()
        caja.set_default_timeout(15000)
        print("\n== 1. La cajera abre turno y deja dos cuentas abiertas", flush=True)
        b.entrar(caja, "cajera", False)
        limpiar(ctx)
        fondo = int((estado(ctx).get("entrega_pendiente") or {}).get("monto_clp", 0))   # lo que entregó el turno anterior
        r = ctx.request.post(f"{API}/cafeteria/caja/{SUC}/turnos", data={"fondo_inicial_clp": fondo}, headers=h())
        assert r.status == 200, r.text()
        con_saldo, vacia = cuenta(ctx, "M5", True), cuenta(ctx, "M6", False)

        print("\n== 2. El cierre del turno las lista y no deja cerrar", flush=True)
        pestana_turno(caja)
        lista = caja.get_by_test_id("cuentas-por-cerrar")
        expect(lista).to_be_visible()
        comprobar("2 cuenta(s) abierta(s)" in lista.inner_text() and "vacía" in lista.inner_text(), "la lista dice que hay 2 cuentas abiertas y cuál está vacía")
        expect(caja.get_by_role("button", name="Cerrar turno")).to_be_disabled()
        comprobar(True, "«Cerrar turno» queda bloqueado")

        print("\n== 3. «Anular» lleva a la cuenta vacía y la anula", flush=True)
        lista.get_by_test_id("ir-anular").click()
        expect(caja.get_by_test_id("anular-cuenta")).to_be_visible()
        comprobar(True, "«Anular» abre la cuenta vacía en Mesas y muestra «Anular cuenta»")
        caja.get_by_test_id("anular-cuenta").click()
        caja.get_by_test_id("motivo-texto").fill("Cliente se fue sin pedir")
        caja.get_by_test_id("motivo-confirmar").click()
        caja.wait_for_timeout(1500)
        comprobar(vacia not in [x["cuenta_id"] for x in estado(ctx)["cuentas_por_cerrar"]], "la cuenta vacía quedó anulada y ya no figura en la lista")

        print("\n== 4. «Cobrar» lleva a la cuenta con saldo y la cobra", flush=True)
        pestana_turno(caja)
        lista = caja.get_by_test_id("cuentas-por-cerrar")
        expect(lista).to_contain_text("1 cuenta(s) abierta(s)")
        expect(caja.get_by_role("button", name="Cerrar turno")).to_be_disabled()
        lista.get_by_test_id("ir-cobrar").click()
        expect(caja.get_by_test_id("cobrar-transferencia")).to_be_visible()
        comprobar(True, "«Cobrar» abre la cuenta con saldo en Mesas, lista para cobrar")
        caja.get_by_test_id("cobrar-transferencia").click()
        caja.wait_for_timeout(1500)
        comprobar(estado(ctx)["cuentas_por_cerrar"] == [] and con_saldo, "la cuenta con saldo quedó cobrada y no queda ninguna abierta")

        print("\n== 5. Sin cuentas abiertas, el turno cierra", flush=True)
        pestana_turno(caja)
        expect(caja.get_by_test_id("cuentas-por-cerrar")).to_have_count(0)
        resto = fondo   # el efectivo esperado es solo el fondo: todo se cobró por transferencia
        for d in (20000, 10000, 5000, 2000, 1000, 500, 100, 50, 10):
            cantidad, resto = divmod(resto, d)
            caja.get_by_label(re.compile(rf"^\$\s?{d:,}$".replace(",", r"\."))).fill(str(cantidad))
        expect(caja.get_by_role("button", name="Cerrar turno")).to_be_enabled()
        caja.get_by_role("button", name="Cerrar turno").click()
        caja.wait_for_timeout(2000)
        comprobar(estado(ctx)["turno"] is None, "el turno cerró")

        print("\n== 6. Día: una cuenta olvidada bloquea «Cerrar el día» hasta anularla", flush=True)
        olvidada = cuenta(ctx, "M7", False)
        adm = nav.new_context(viewport={"width": 1440, "height": 1000}).new_page()
        adm.set_default_timeout(15000)
        b.entrar(adm, "administra", True)
        pestana_turno(adm)
        lista = adm.get_by_test_id("cuentas-por-cerrar")
        expect(lista).to_be_visible()
        expect(adm.get_by_role("button", name="Cerrar el día")).to_be_disabled()
        comprobar(True, "el resumen del día lista la cuenta olvidada y bloquea «Cerrar el día»")
        lista.get_by_test_id("ir-anular").first.click()
        adm.get_by_test_id("anular-cuenta").click()
        adm.get_by_test_id("motivo-texto").fill("Cuenta abierta por error")
        adm.get_by_test_id("motivo-confirmar").click()
        adm.wait_for_timeout(1500)
        pestana_turno(adm)
        expect(adm.get_by_test_id("cuentas-por-cerrar")).to_have_count(0)
        expect(adm.get_by_role("button", name="Cerrar el día")).to_be_enabled()
        comprobar(olvidada not in [x["cuenta_id"] for x in estado(ctx)["cuentas_por_cerrar"]], "al anularla, «Cerrar el día» se habilita (no se cierra aquí)")
        nav.close()
    print("\nTODO OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
