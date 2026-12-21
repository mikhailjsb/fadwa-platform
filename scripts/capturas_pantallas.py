"""Captura cada pantalla de staging a 1920 px y a 390 px (celular) y comprueba el diseño de forma objetiva:
sin desborde horizontal, márgenes laterales del contenido, contenido centrado con ancho máximo y botones alineados con los campos de su fila.
Usa la cuenta de QA (STAGING_QA_*) y el secreto TOTP en FADWA_E2E_TOTP_ARCHIVO. Escribe en evidence/capturas-pantallas/<fecha>/."""
import datetime as dt, os, sys, time
from pathlib import Path
from urllib.parse import urlsplit
RAIZ = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(RAIZ))
from playwright.sync_api import sync_playwright
from servicio import totp

FRONT = os.environ.get("FADWA_FRONT", "https://front-staging-28cd086c.up.railway.app")
SALIDA = RAIZ / "evidence" / "capturas-pantallas" / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
PANTALLAS = ["/caja", "/cocina", "/bodega", "/efectivo", "/carta", "/gestion", "/accesos", "/cuenta"]
JS = """() => {
  const w = document.documentElement.clientWidth, sw = document.documentElement.scrollWidth;
  const raiz = document.querySelector('main, .pagina') || document.body;
  // Margen del CONTENIDO: el hijo visible más cercano a cada borde (la caja externa ocupa todo el ancho por diseño).
  const hijos = [...raiz.children].filter(e => e.offsetParent !== null && e.getBoundingClientRect().width > 0);
  const caja = hijos.length && !raiz.classList.contains('panel') ? hijos : [raiz];
  const r = { left: Math.min(...caja.map(e => e.getBoundingClientRect().left)), right: Math.max(...caja.map(e => e.getBoundingClientRect().right)) };
  const filas = [...document.querySelectorAll('.fila')].filter(f => f.querySelector('label') && f.querySelector('input,select') && f.querySelector('button')).map(f => {
    const h = [...f.querySelectorAll('input,select,button')].filter(e => e.offsetParent);
    const t = h.map(e => Math.round(e.getBoundingClientRect().top)), b = h.map(e => Math.round(e.getBoundingClientRect().bottom));
    if (Math.max(...t) - Math.min(...t) > 60) return 0;   // la fila se partió en varias líneas (celular): no aplica comparar
    return Math.max(...b) - Math.min(...b);
  });
  return { ancho: w, desborde: sw - w, izq: Math.round(r.left), der: Math.round(w - r.right), filasDesalineadas: filas.filter(d => d > 3).length, filasConCampos: filas.length };
}"""
def main():
    usuario, clave = os.environ["STAGING_QA_USUARIO"], os.environ["STAGING_QA_CLAVE"]
    sec = Path(os.environ["FADWA_E2E_TOTP_ARCHIVO"]).read_text().strip()
    SALIDA.mkdir(parents=True, exist_ok=True); fallos = 0
    with sync_playwright() as pw:
        nav = pw.firefox.launch(headless=True)
        for ancho, alto, nombre in ((1920, 1080, "1920"), (390, 844, "390")):
            ctx = nav.new_context(viewport={"width": ancho, "height": alto}); page = ctx.new_page(); page.set_default_timeout(25000)
            page.goto(FRONT + "/"); page.wait_for_selector("button:has-text('Ingresar'):enabled")
            page.get_by_label("Usuario").fill(usuario); page.get_by_label("Clave", exact=True).fill(clave); page.get_by_role("button", name="Ingresar").click()
            page.wait_for_selector("input[pattern='[0-9]{6}']"); page.locator("input[pattern='[0-9]{6}']").fill(totp.codigo(sec)); page.get_by_role("button", name="Ingresar").click()
            page.wait_for_url(lambda u: urlsplit(u).path != "/"); 
            (SALIDA / nombre).mkdir(exist_ok=True)
            print(f"\n== {nombre}px")
            for ruta in PANTALLAS:
                page.goto(FRONT + ruta); page.wait_for_load_state("networkidle"); time.sleep(1.2)
                m = page.evaluate(JS); page.screenshot(path=str(SALIDA / nombre / f"{ruta.strip('/')}.png"), full_page=True)
                problemas = []
                if m["desborde"] > 2: problemas.append(f"desborde horizontal {m['desborde']}px")
                if min(m["izq"], m["der"]) < 12: problemas.append(f"sin margen lateral ({m['izq']}/{m['der']}px)")
                if ancho >= 1600 and (m["izq"] < 100 or abs(m["izq"] - m["der"]) > 24): problemas.append(f"no centrado ni acotado ({m['izq']}/{m['der']}px)")
                if m["filasDesalineadas"]: problemas.append(f"{m['filasDesalineadas']} fila(s) con botón desalineado de sus campos")
                fallos += bool(problemas)
                print(f"  [{'FAIL' if problemas else 'PASS'}] {ruta:<10} margen {m['izq']}/{m['der']}px, filas con campos {m['filasConCampos']}" + (f"  ← {'; '.join(problemas)}" if problemas else ""))
            ctx.close()
        nav.close()
    print(f"\nRESUMEN: {fallos} pantalla(s) con problemas | capturas: {SALIDA.relative_to(RAIZ)}"); return 1 if fallos else 0
if __name__ == "__main__": sys.exit(main())
