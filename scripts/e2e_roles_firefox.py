"""E2E en Firefox: ingreso simple (usuario y clave) por rol y primer ingreso de un administrador (alta del 2FA). Credenciales por variables de entorno."""
import os, re, sys, time
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from servicio import totp

FRONT = os.environ.get("FADWA_FRONT", "https://front-staging-28cd086c.up.railway.app")
res = []
def ok(id_, desc, cond, det=""):
    res.append(bool(cond)); print(f"  [{'PASS' if cond else 'FAIL'}] {id_} {desc}" + (f"  ← {det[:180]}" if det and not cond else ""), flush=True)

with sync_playwright() as pw:
    nav = pw.firefox.launch(headless=False, slow_mo=250)
    for rol, var, destino, texto in (("caja", "E2E_USR_CAJA", "/caja", "Mesas"), ("cocina", "E2E_USR_COCINA", "/cocina", "Cocina"), ("bodega", "E2E_USR_BODEGA", "/bodega", "Inventario")):
        usuario, clave = os.environ[var].split(":", 1)
        print(f"\n== Ingreso simple como {rol}")
        ctx = nav.new_context(viewport={"width": 1440, "height": 900}); page = ctx.new_page(); page.set_default_timeout(25000)
        page.goto(FRONT + "/"); page.wait_for_selector("button:has-text('Ingresar'):enabled"); page.get_by_label("Usuario").fill(usuario); page.get_by_label("Clave", exact=True).fill(clave)
        page.get_by_role("button", name="Ingresar").click(); page.wait_for_url(lambda u: urlsplit(u).path != "/"); page.wait_for_load_state("networkidle"); time.sleep(1.5)
        cuerpo = page.inner_text("body")
        ok(f"R-{rol}-1", f"entra a {destino}", destino in page.url, page.url)
        ok(f"R-{rol}-2", "la pantalla carga sin «no permite» ni errores", "no permite" not in cuerpo.lower() and texto in cuerpo, cuerpo[:140].replace("\n", " "))
        menu = [a.inner_text() for a in page.locator("header nav a").all()]
        print("     menú del rol:", menu)
        ctx.close()
    print("\n== Primer ingreso de un administrador (lo que harás tú)")
    ctx = nav.new_context(viewport={"width": 1440, "height": 900}); page = ctx.new_page(); page.set_default_timeout(25000)
    page.goto(FRONT + "/"); page.wait_for_selector("button:has-text('Ingresar'):enabled"); page.get_by_label("Usuario").fill(os.environ["E2E_ALTA_USUARIO"]); page.get_by_label("Clave", exact=True).fill(os.environ["E2E_ALTA_CLAVE"])
    page.get_by_role("button", name="Ingresar").click(); page.wait_for_url(re.compile(r"/cuenta")); page.wait_for_load_state("networkidle")
    ok("A1", "tras el ingreso va directo a «Mi cuenta» con el aviso", page.locator("[data-testid=aviso-2fa-requerido]").count() == 1, page.url)
    page.get_by_role("button", name="Activar verificación en dos pasos").click(); page.wait_for_selector("img[alt*='QR']"); time.sleep(2)
    ok("A2", "se muestra el QR de la app", page.evaluate("(() => { const i = document.querySelector('img[alt*=QR]'); return i.complete && i.naturalWidth > 0 })()"))
    secreto = page.locator("[data-testid=secreto-2fa]").inner_text().strip()
    page.locator("input[pattern='[0-9]{6}']").fill(totp.codigo(secreto)); page.get_by_role("button", name="Confirmar y activar").click()
    page.wait_for_selector("text=Listo: la verificación", timeout=20000)
    ok("A3", "con el código de la app queda activada", True)
    page.goto(FRONT + "/accesos"); page.wait_for_load_state("networkidle"); time.sleep(1.5)
    ok("A4", "tras activarlo, Accesos funciona para ese administrador", "Sin accesos" in page.inner_text("body") or "Cuenta" in page.inner_text("body"), page.inner_text("body")[:120])
    ctx.close(); nav.close()
print("\nRESUMEN:", f"{sum(res)} PASS, {len(res)-sum(res)} FAIL"); sys.exit(0 if all(res) else 1)
