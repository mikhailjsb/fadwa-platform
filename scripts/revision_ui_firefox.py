"""Revisión completa de la interfaz en Firefox visible contra staging: ingresa con usuario y clave y ESPERA a que la persona escriba el código
del autenticador en la ventana (este script no genera ni conoce códigos). Luego recorre cada pantalla del rol: captura, inventario de
botones/enlaces/campos, clic en lo que no modifica datos, y registra errores de consola, respuestas >= 400, desborde horizontal y
controles sin nombre. Nunca captura una pantalla que muestre un QR de 2FA.
Uso: FADWA_REV_USUARIO=.. FADWA_REV_CLAVE=.. python scripts/revision_ui_firefox.py [--salida DIR] [--espera 600]"""
import argparse, json, os, re, time
from pathlib import Path
from playwright.sync_api import sync_playwright

FRONT = os.environ.get("FADWA_FRONT", "https://front-staging-28cd086c.up.railway.app")
RUTAS = ["/caja", "/cocina", "/bodega", "/efectivo", "/carta", "/gestion", "/accesos", "/cuenta"]
# Botones que no modifican datos: pestañas, filtros, plegables, navegación interna.
SEGUROS = re.compile(r"^(venta|turno|pedidos|cuentas?|mesas|ver\b|mostrar|ocultar|actualizar|refrescar|filtrar|cerrar aviso|avisos|todas?|hoy|semana|mes|detalle|resumen|ayuda)", re.I)
INVENTARIO_JS = """() => {
  const vis = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' }
  const nombre = (e) => (e.getAttribute('aria-label') || e.innerText || e.value || e.title || e.placeholder || '').trim().replace(/\\s+/g, ' ').slice(0, 60)
  const b = [...document.querySelectorAll('button, [role=tab], input[type=submit]')].filter(vis).map(e => ({tipo: e.getAttribute('role') === 'tab' ? 'pestaña' : 'botón', texto: nombre(e), desactivado: e.disabled, alto: Math.round(e.getBoundingClientRect().height)}))
  const a = [...document.querySelectorAll('a[href]')].filter(vis).map(e => ({tipo: 'enlace', texto: nombre(e), href: e.getAttribute('href')}))
  const i = [...document.querySelectorAll('input, select, textarea')].filter(vis).map(e => ({tipo: 'campo', texto: nombre(e) || (e.labels && e.labels[0] ? e.labels[0].innerText.trim().slice(0, 40) : ''), tipo_input: e.type || e.tagName.toLowerCase(), etiqueta: !!(e.labels && e.labels.length) || !!e.getAttribute('aria-label')}))
  const sinNombre = [...b, ...a].filter(x => !x.texto).length
  const ancho = document.documentElement.scrollWidth - document.documentElement.clientWidth
  const peq = [...document.querySelectorAll('button, a[href], input, select')].filter(vis).filter(e => { const r = e.getBoundingClientRect(); return r.height < 32 && !e.closest('.etiqueta') }).length
  return { titulo: (document.querySelector('h1,h2') || {}).innerText || '', h1: document.querySelectorAll('h1').length, elementos: [...b, ...a, ...i], sinNombre, desborde_px: ancho, objetivos_pequenos: peq, texto: document.body.innerText.slice(0, 400) }
}"""

ap = argparse.ArgumentParser(); ap.add_argument("--salida", default="datos/revision-ui"); ap.add_argument("--espera", type=int, default=600); a = ap.parse_args()
salida = Path(a.salida) / time.strftime("%Y-%m-%d_%H%M"); salida.mkdir(parents=True, exist_ok=True)
informe = {"front": FRONT, "pantallas": {}}; problemas = []

with sync_playwright() as pw:
    nav = pw.firefox.launch(headless=bool(os.environ.get("FADWA_REV_OCULTO")), slow_mo=120)
    ctx = nav.new_context(viewport={"width": 1440, "height": 900}); p = ctx.new_page(); p.set_default_timeout(20000)
    fallos, consola = [], []
    p.on("response", lambda r: fallos.append(f"{r.status} {r.request.method} {r.url.replace(FRONT, '')}") if r.status >= 400 and "/_next/static" not in r.url else None)
    p.on("console", lambda m: consola.append(m.text[:160]) if m.type == "error" else None)
    p.on("pageerror", lambda e: consola.append("pageerror: " + str(e)[:160]))

    def hay_qr(): return p.locator("img[alt*='QR']").count() > 0
    def foto(nombre):
        if hay_qr(): return None
        ruta = salida / f"{nombre}.png"; p.screenshot(path=str(ruta), full_page=True); return str(ruta)

    p.goto(FRONT + "/login"); p.wait_for_selector("button:has-text('Ingresar'):enabled")
    foto("00-ingreso")
    p.get_by_label("Usuario").fill(os.environ["FADWA_REV_USUARIO"]); p.get_by_label("Clave", exact=True).fill(os.environ["FADWA_REV_CLAVE"])
    p.get_by_role("button", name="Ingresar").click()
    time.sleep(3)
    if p.locator("input[pattern='[0-9]{6}']").count() and os.environ.get("FADWA_REV_TOTP_SECRETO"):
        # Solo para la cuenta de QA, cuyo secreto es de automatización. Con cuentas reales la persona escribe el código.
        import sys; sys.path.insert(0, str(Path(__file__).resolve().parents[1])); from servicio import totp
        p.locator("input[pattern='[0-9]{6}']").fill(totp.codigo(os.environ["FADWA_REV_TOTP_SECRETO"])); p.get_by_role("button", name="Ingresar").click(); time.sleep(3)
    elif p.locator("input[pattern='[0-9]{6}']").count():
        print(">>> ESCRIBE EL CÓDIGO DEL AUTENTICADOR EN LA VENTANA DE FIREFOX Y PRESIONA «Ingresar» <<<", flush=True)
        Path(salida / "ESPERANDO_CODIGO").write_text("esperando")
    print("URL tras ingreso:", p.url, "|", p.inner_text("body")[:200].replace("\n"," "), flush=True)
    t0 = time.time()
    while time.time() - t0 < a.espera:
        if re.search(r"/(caja|cocina|bodega|efectivo|carta|gestion|accesos)$", p.url) or "/cuenta" in p.url: break
        time.sleep(1)
    (salida / "ESPERANDO_CODIGO").unlink(missing_ok=True)
    if "/cuenta" in p.url and hay_qr():
        print("La cuenta aún debe activar el 2FA: termina el alta y vuelve a ejecutar.", flush=True); nav.close(); raise SystemExit(2)
    print("Sesión abierta en", p.url, flush=True); time.sleep(2)

    p.goto(FRONT + "/"); time.sleep(2); print("Menú del rol:", [x.inner_text() for x in p.locator("header nav a").all()], flush=True)
    for ruta in RUTAS:
        fallos.clear(); consola.clear()
        p.goto(FRONT + ruta); p.wait_for_load_state("networkidle"); time.sleep(2)
        inv = p.evaluate(INVENTARIO_JS); inv["foto"] = foto(ruta.strip("/")); inv["url_final"] = p.url
        inv["clics"] = []
        # Pestañas y botones que no modifican datos
        for loc in p.locator("[role=tab], button").all():
            try:
                txt = (loc.inner_text() or "").strip()
                if not txt or not loc.is_visible() or not loc.is_enabled() or not (loc.get_attribute("role") == "tab" or SEGUROS.search(txt)): continue
                antes = len(fallos); loc.click(timeout=4000); time.sleep(1.2)
                inv["clics"].append({"texto": txt, "fallos": fallos[antes:], "foto": foto(f"{ruta.strip('/')}-{re.sub(r'[^a-z0-9]+', '-', txt.lower())[:24]}")})
            except Exception as e:
                inv["clics"].append({"texto": txt if 'txt' in dir() else '?', "error": str(e)[:100]})
        inv["respuestas_con_error"] = sorted(set(fallos)); inv["errores_consola"] = sorted(set(consola))
        informe["pantallas"][ruta] = inv
        marcas = []
        if inv["sinNombre"]: marcas.append(f"{inv['sinNombre']} controles sin nombre")
        if inv["desborde_px"] > 0: marcas.append(f"desborde horizontal {inv['desborde_px']}px")
        if inv["h1"] != 1: marcas.append(f"{inv['h1']} títulos h1")
        if inv["respuestas_con_error"]: marcas.append("respuestas con error: " + ", ".join(inv["respuestas_con_error"]))
        if inv["errores_consola"]: marcas.append("errores de consola: " + "; ".join(inv["errores_consola"]))
        if inv["objetivos_pequenos"]: marcas.append(f"{inv['objetivos_pequenos']} objetivos táctiles < 32px")
        for m in marcas: problemas.append(f"{ruta}: {m}")
        print(f"[{ruta}] «{inv['titulo']}» · {len([e for e in inv['elementos'] if e['tipo'] in ('botón','pestaña')])} botones · {len([e for e in inv['elementos'] if e['tipo']=='enlace'])} enlaces · {len([e for e in inv['elementos'] if e['tipo']=='campo'])} campos · {len(inv['clics'])} clics · " + (" | ".join(marcas) or "sin hallazgos"), flush=True)
    informe["problemas"] = problemas
    (salida / "informe.json").write_text(json.dumps(informe, ensure_ascii=False, indent=1)); print("Informe:", salida / "informe.json", flush=True)
    nav.close()
