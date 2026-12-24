"""E2E visual en Firefox contra staging: recorre landing, carta, ingreso (usuario/clave y Google), cuenta, accesos y pantallas de cafetería.

Abre una ventana VISIBLE (WSLg o escritorio) y registra cada request/respuesta (método, URL sin tokens, estado, tipo, cabeceras de seguridad,
cuerpo JSON truncado y con secretos enmascarados), violaciones de CSP, errores de consola y capturas por paso. Cada comprobación se declara
PASS/FAIL con su evidencia; no se da nada por bueno. Escribe evidence/runs/e2e_firefox_<fecha>.json y capturas en evidence/capturas-firefox/.

Uso (las credenciales NO se imprimen ni se guardan; viven solo en variables de entorno del proceso):
  FADWA_E2E_USUARIO=... FADWA_E2E_CLAVE=... python scripts/e2e_firefox_staging.py [--rapido] [--sin-totp]
  Variables opcionales: FADWA_WEB, FADWA_FRONT, FADWA_API (URLs de staging).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Error as PwError
from playwright.sync_api import TimeoutError as PwTimeout
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
WEB = os.environ.get("FADWA_WEB", "https://web-staging-91bf4c90.up.railway.app")
FRONT = os.environ.get("FADWA_FRONT", "https://front-staging-28cd086c.up.railway.app")
API = os.environ.get("FADWA_API", "https://platform-staging-921a6837.up.railway.app")
CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "7863257912-gb0uanc6oq108aq2fdou1utc7acj19nd.apps.googleusercontent.com")
SEC = ["content-security-policy", "x-content-type-options", "x-frame-options", "referrer-policy", "permissions-policy", "cross-origin-opener-policy"]
SECRETOS = re.compile(r'("(?:secreto|clave|password|token|codigo|uri|totp)"\s*:\s*)"[^"]*"', re.I)
FECHA = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
CAPTURAS = RAIZ / "evidence" / "capturas-firefox" / FECHA

trafico: list[dict] = []
consola: list[dict] = []
resultados: list[dict] = []
paso_actual = {"id": ""}


def limpiar_url(u: str) -> str:
    p = urlsplit(u)
    q = parse_qs(p.query)
    ocultar = {"state", "code", "nonce", "part", "continue", "rart", "dsh", "as"}
    resto = "&".join(f"{k}=<{len(v[0])}c>" if k in ocultar else f"{k}={v[0][:40]}" for k, v in q.items())
    return f"{p.scheme}://{p.netloc}{p.path}" + (f"?{resto}" if resto else "")


def comprobar(id_: str, descripcion: str, ok: bool, detalle: str = "") -> bool:
    resultados.append({"id": id_, "descripcion": descripcion, "resultado": "PASS" if ok else "FAIL", "detalle": detalle[:400]})
    print(f"  [{'PASS' if ok else 'FAIL'}] {id_} {descripcion}" + (f"  ← {detalle[:200]}" if detalle and not ok else ""), flush=True)
    return ok


def capturar(page, nombre: str) -> None:
    CAPTURAS.mkdir(parents=True, exist_ok=True)
    try:
        page.screenshot(path=str(CAPTURAS / f"{nombre}.png"), full_page=False)
    except PwError:
        pass


def instrumentar(page) -> None:
    page.add_init_script("""window.__csp = []; document.addEventListener('securitypolicyviolation', e =>
        window.__csp.push({directiva: e.violatedDirective, bloqueado: String(e.blockedURI).slice(0, 80)}));""")

    def en_respuesta(r):
        try:
            h = {k.lower(): v for k, v in r.headers.items()}
            req = r.request
            reg = {"paso": paso_actual["id"], "metodo": req.method, "url": limpiar_url(r.url), "estado": r.status,
                   "tipo": h.get("content-type", "")[:50], "recurso": req.resource_type,
                   "seguridad": {k: (k in h) for k in SEC}}
            if "location" in h:
                reg["location"] = limpiar_url(h["location"])
            if "set-cookie" in h:
                reg["cookies"] = sorted({c.split("=")[0] for c in h["set-cookie"].split("\n")})
            if req.resource_type in ("fetch", "xhr") and "json" in h.get("content-type", ""):
                try:
                    cuerpo = r.text()[:600]
                    reg["cuerpo"] = SECRETOS.sub(r'\1"<oculto>"', cuerpo)
                except PwError:
                    pass
            if req.method in ("POST", "PUT", "DELETE") and req.post_data:
                reg["peticion"] = SECRETOS.sub(r'\1"<oculto>"', req.post_data[:200])
            trafico.append(reg)
        except PwError:
            pass

    page.on("response", en_respuesta)
    page.on("requestfailed", lambda r: trafico.append({"paso": paso_actual["id"], "metodo": r.method, "url": limpiar_url(r.url), "estado": "FALLO", "error": str(r.failure)[:120]}))
    page.on("console", lambda m: consola.append({"paso": paso_actual["id"], "tipo": m.type, "texto": m.text[:200]}) if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: consola.append({"paso": paso_actual["id"], "tipo": "pageerror", "texto": str(e)[:200]}))


def violaciones_csp(page) -> list:
    try:
        return page.evaluate("window.__csp || []")
    except PwError:
        return []


def ir(page, url: str, paso: str, esperar: str = "load"):
    paso_actual["id"] = paso
    r = page.goto(url, wait_until=esperar, timeout=30000)
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true", help="sin pausas lentas")
    ap.add_argument("--sin-totp", action="store_true", help="no inicia el alta de verificación en dos pasos")
    ap.add_argument("--espera-totp", type=int, default=240, help="segundos para que la persona escanee el QR y escriba el código")
    a = ap.parse_args()
    usuario, clave = os.environ.get("FADWA_E2E_USUARIO"), os.environ.get("FADWA_E2E_CLAVE")
    with sync_playwright() as pw:
        navegador = pw.firefox.launch(headless=False, slow_mo=0 if a.rapido else 450)
        ctx = navegador.new_context(viewport={"width": 1280, "height": 820}, locale="es-CL")
        ctx.set_default_timeout(20000)
        page = ctx.new_page()
        instrumentar(page)

        print("\n== A. Landing pública (web)")
        r = ir(page, WEB + "/", "A1-landing")
        h = {k.lower(): v for k, v in r.headers.items()}
        faltan = [k for k in SEC if k not in h]
        comprobar("A1", "Landing: responde 200 con las 6 cabeceras de seguridad", r.status == 200 and not faltan, f"estado={r.status} faltan={faltan}")
        comprobar("A1b", "Landing: CSP estricta (sin unsafe-inline/eval)", "unsafe" not in h.get("content-security-policy", "x unsafe"))
        capturar(page, "A1-landing")
        ir(page, WEB + "/carta.html", "A2-carta")
        page.wait_for_selector(".menu-item", timeout=20000)
        time.sleep(4)  # deja pasar el primer refresco de /api/menu: aquí desaparecían los productos
        n = page.locator(".menu-item").count()
        texto = page.inner_text("body")
        comprobar("A2", "Carta: los productos siguen en pantalla tras cargar /api/menu", n >= 100, f"productos={n}")
        comprobar("A2b", "Carta: no aparece «Pronto tendremos nuevos sabores» ni «0 sabores»", "Pronto tendremos" not in texto and "0 sabores" not in texto)
        comprobar("A2c", "Carta: sin violaciones de CSP", not violaciones_csp(page), str(violaciones_csp(page)))
        capturar(page, "A2-carta")
        fav = page.evaluate("fetch('/favicon.ico').then(r => [r.status, r.headers.get('content-type')])")
        comprobar("A3", "Favicon: /favicon.ico responde 200 como imagen", fav[0] == 200 and "icon" in (fav[1] or ""), str(fav))
        iconos = page.evaluate("[...document.querySelectorAll('link[rel~=icon]')].map(l => l.getAttribute('href'))")
        comprobar("A3b", "Favicon: la página declara el icono con ruta absoluta", "/favicon.ico" in iconos, str(iconos))
        adm = page.request.get(WEB + "/admin.html")
        comprobar("A4", "Administración no se publica (/admin.html = 404)", adm.status == 404, f"estado={adm.status}")
        mal = page.request.get(WEB + "/%2e%2e/backend/server.py")
        comprobar("A5", "No se sirve código fuente por traversal", mal.status == 404, f"estado={mal.status}")

        print("\n== B. Ingreso en el front")
        r = ir(page, FRONT + "/", "B1-login")
        h = {k.lower(): v for k, v in r.headers.items()}
        comprobar("B1", "Front: cabeceras de seguridad y HSTS", all(k in h for k in SEC) and "strict-transport-security" in h, f"faltan={[k for k in SEC + ['strict-transport-security'] if k not in h]}")
        page.wait_for_selector("text=Usuario", timeout=15000)
        time.sleep(2)
        boton = page.locator("[data-testid=entrar-con-google]")
        comprobar("B2", "Front: aparece el botón «Entrar con Google»", boton.count() == 1 and boton.is_visible())
        capturar(page, "B2-login-con-boton-google")
        href = boton.get_attribute("href") if boton.count() else ""
        comprobar("B2b", "Botón apunta al inicio del flujo de la API", href == "/api/auth/google", str(href))

        print("\n== C. Ruta a Google (se detiene en la pantalla de Google)")
        paso_actual["id"] = "C1-google"
        boton.click()
        try:
            page.wait_for_url(re.compile(r"accounts\.google\.com"), timeout=25000)
            u = urlsplit(page.url)
            q = parse_qs(u.query)
            comprobar("C1", "Google: el clic lleva a accounts.google.com", u.netloc == "accounts.google.com", limpiar_url(page.url))
            comprobar("C1b", "Google: client_id correcto", q.get("client_id", [""])[0] == CLIENT_ID)
            comprobar("C1c", "Google: redirect_uri exacto del front", q.get("redirect_uri", [""])[0] == FRONT + "/api/auth/google/callback", q.get("redirect_uri", [""])[0])
            time.sleep(3)
            cuerpo = page.inner_text("body")[:600].lower()
            comprobar("C1d", "Google: no muestra error de cliente ni de redirect", not any(x in cuerpo for x in ("redirect_uri_mismatch", "invalid_client", "error 400", "access blocked", "acceso bloqueado")), cuerpo[:160])
            capturar(page, "C1-pantalla-google")
        except PwTimeout:
            comprobar("C1", "Google: el clic lleva a accounts.google.com", False, f"quedó en {limpiar_url(page.url)}")
        cadena = [t for t in trafico if t.get("paso") == "C1-google" and t.get("estado") in (301, 302, 303, 307, 308)]
        comprobar("C2", "Cadena de redirecciones registrada (302 hacia Google)", any("accounts.google.com" in t.get("location", "") for t in cadena), f"{len(cadena)} redirecciones")

        print("\n== D. Pantallas de retorno de Google (lo que ve la persona tras el 302)")
        for codigo, frase in (("google_vencido", "venció"), ("acceso_denegado", "no autorizó"), ("cuenta_sin_vinculo", "no está vinculada"),
                              ("mfa_requerido", "dos pasos"), ("google_fallo", "No se pudo completar")):
            ir(page, f"{FRONT}/login?error={codigo}", f"D-{codigo}")
            page.wait_for_selector("[role=alert]", timeout=10000)
            msg = page.inner_text("[role=alert]")
            comprobar(f"D-{codigo}", f"/login?error={codigo} muestra su aviso (no 404)", frase.lower() in msg.lower(), msg[:120])
        capturar(page, "D-mfa_requerido")
        ir(page, FRONT + "/login?paso=totp_google", "D-totp")
        page.wait_for_selector("text=Código de verificación", timeout=10000)
        comprobar("D-totp", "/login?paso=totp_google pide el código de 6 dígitos", page.locator("input[pattern='[0-9]{6}']").count() == 1)
        xss = ir(page, FRONT + "/login?error=%3Cscript%3Ealert(1)%3C/script%3E", "D-xss")
        page.wait_for_selector("[role=alert]", timeout=10000)
        comprobar("D-xss", "Un código de error desconocido no se refleja en la página", "<script" not in page.inner_text("[role=alert]").lower() and not violaciones_csp(page))

        print("\n== E. Ingreso con usuario y clave")
        if not (usuario and clave):
            comprobar("E1", "Credenciales de prueba disponibles", False, "defina FADWA_E2E_USUARIO y FADWA_E2E_CLAVE")
        else:
            ir(page, FRONT + "/", "E1-ingreso")
            page.get_by_label("Usuario").fill(usuario)
            page.get_by_label("Clave", exact=True).fill(clave)
            paso_actual["id"] = "E1-envio"
            page.get_by_role("button", name="Ingresar").click()
            try:  # si la cuenta ya tiene 2FA, el formulario pide el código: lo escribe la persona en la ventana
                page.wait_for_selector("input[pattern='[0-9]{6}']", timeout=7000)
                capturar(page, "E1-pide-codigo")
                archivo = os.environ.get("FADWA_E2E_TOTP_ARCHIVO")
                if archivo and Path(archivo).exists():  # cuenta de prueba de staging: el secreto vive en un archivo local, nunca en el repo
                    sys.path.insert(0, str(RAIZ))
                    from servicio import totp as _totp
                    page.locator("input[pattern='[0-9]{6}']").fill(_totp.codigo(Path(archivo).read_text().strip()))
                    page.get_by_role("button", name="Ingresar").click()
                else:
                    print(f"  ↳ ESCRIBE el código de tu app de autenticación en la ventana de Firefox ({a.espera_totp}s)…", flush=True)
                page.wait_for_url(lambda u: urlsplit(u).path != "/", timeout=a.espera_totp * 1000)
            except PwTimeout:
                pass
            page.wait_for_load_state("networkidle", timeout=30000)
            time.sleep(2)
            ses = [t for t in trafico if t["paso"] == "E1-envio" and t["url"].endswith("/api/sesion") and t["metodo"] == "POST"]
            comprobar("E1", "Ingreso con usuario y clave: la API responde 200", bool(ses) and ses[-1]["estado"] == 200, f"respuestas={[t['estado'] for t in ses]}")
            cookies = {c["name"] for c in ctx.cookies()}
            comprobar("E1b", "Se crea la cookie de sesión", any(x in c.lower() for c in cookies for x in ("sesion", "session", "sid")), str(sorted(cookies)))
            capturar(page, "E1-despues-del-ingreso")
            cuerpo_ses = (ses[-1].get("cuerpo", "") if ses else "").replace(" ", "")
            exige = '"segundo_factor_requerido":true' in cuerpo_ses
            print("  ↳ rol:", re.search(r'"rol":"([^"]+)"', cuerpo_ses).group(1) if re.search(r'"rol":"([^"]+)"', cuerpo_ses) else "?", "| exige 2FA sin activar:", exige, "| destino:", limpiar_url(page.url))
            if exige:
                comprobar("E2", "Con 2FA pendiente, el ingreso lleva directo a /cuenta (no a una pantalla «no permitido»)", "/cuenta" in page.url, limpiar_url(page.url))
                comprobar("E2b", "/cuenta explica por qué hay que activarlo", page.locator("[data-testid=aviso-2fa-requerido]").count() == 1)
                capturar(page, "E2-cuenta-requerida")
            else:
                yo = [t for t in trafico if t["url"].endswith("/api/cafeteria/yo") and t["paso"] == "E1-envio"]
                comprobar("E2", "Cafetería reconoce al usuario (/api/cafeteria/yo = 200)", bool(yo) and yo[-1]["estado"] == 200, f"estado={yo[-1]['estado'] if yo else 'sin llamada'} {yo[-1].get('cuerpo', '')[:100] if yo else ''}")

            print("\n== F. Verificación en dos pasos (/cuenta)")
            ir(page, FRONT + "/cuenta", "F1-cuenta")
            page.wait_for_selector("text=Mi cuenta", timeout=15000)
            comprobar("F1", "Existe la pantalla /cuenta (antes 404)", page.locator("button:has-text('Activar verificación')").count() == 1)
            if not a.sin_totp:
                paso_actual["id"] = "F2-alta"
                with page.expect_response(lambda r: r.url.endswith("/api/cuenta/2fa") and r.request.method == "POST") as alta:
                    page.get_by_role("button", name="Activar verificación en dos pasos").click()
                comprobar("F2", "Alta de 2FA: la API entrega el secreto (200)", alta.value.status == 200, f"estado={alta.value.status}")
                if alta.value.status == 200:
                    page.wait_for_selector("img[alt*='QR']", timeout=15000)
                    time.sleep(2)
                    ok_qr = page.evaluate("(() => { const i = document.querySelector('img[alt*=QR]'); return i.complete && i.naturalWidth > 0 })()")
                    comprobar("F3", "El código QR se dibuja en pantalla", bool(ok_qr))
                    capturar(page, "F3-qr-2fa")
                    print(f"  ↳ ESCANEA el QR en la ventana de Firefox y escribe el código ({a.espera_totp}s)…", flush=True)
                    try:
                        page.wait_for_selector("text=Listo: la verificación", timeout=a.espera_totp * 1000)
                        comprobar("F4", "Verificación en dos pasos activada por la persona", True)
                        capturar(page, "F4-2fa-activa")
                    except PwTimeout:
                        comprobar("F4", "Verificación en dos pasos activada por la persona", False, "no se completó en el tiempo dado (acción manual)")

            print("\n== G. Accesos (administración)")
            ir(page, FRONT + "/accesos", "G1-accesos")
            page.wait_for_load_state("networkidle", timeout=20000)
            time.sleep(1.5)
            acc = next((t for t in trafico if t["url"].endswith("/api/accesos") and t["metodo"] == "GET"), None)
            comprobar("G1", "Pantalla Accesos: la API responde 200", bool(acc) and acc["estado"] == 200, f"estado={acc and acc['estado']}")
            if acc and acc["estado"] == 200:
                cuerpo = page.inner_text("body")
                comprobar("G2", "Accesos muestra la cuenta con Google vinculado", "Vinculado" in cuerpo, cuerpo[:200].replace("\n", " "))
            capturar(page, "G1-accesos")

            print("\n== H. Pantallas de la cafetería")
            for ruta in ("/caja", "/cocina", "/bodega", "/efectivo", "/carta", "/gestion"):
                ir(page, FRONT + ruta, f"H-{ruta}")
                page.wait_for_load_state("networkidle", timeout=20000)
                time.sleep(1.2)
                yo = [t for t in trafico if t.get("paso") == f"H-{ruta}" and t["url"].endswith("/api/cafeteria/yo")]
                cuerpo = page.inner_text("body").replace("\n", " ")[:140]
                ok = bool(yo) and yo[-1]["estado"] == 200 and "no permite" not in cuerpo.lower() and "no existe" not in cuerpo.lower()
                comprobar(f"H{ruta}", f"{ruta} carga con datos de la cafetería", ok, f"/yo={yo[-1]['estado'] if yo else 'sin llamada'} | {cuerpo}")
                capturar(page, f"H-{ruta.strip('/')}")

        if usuario and clave:
            print("\n== J. Mantenedor: mesas, carta importada y publicada, caja con datos")
            ir(page, FRONT + "/carta", "J1-carta")
            page.wait_for_selector("[data-testid=crear-mesas]", timeout=20000)
            time.sleep(1.5)
            capturar(page, "J1-carta-antes")
            paso_actual["id"] = "J2-mesas"
            page.locator("[data-testid=crear-mesas]").click()
            page.wait_for_selector("text=/Mesas creadas|ya tenía/", timeout=20000)
            msg = page.locator(".aviso").first.inner_text()
            comprobar("J1", "Crear mesas desde el panel: la API responde y la pantalla confirma", "Mesas creadas" in msg or "ya tenía" in msg, msg)
            paso_actual["id"] = "J3-carta"
            page.locator("[data-testid=importar-carta]").click()
            page.wait_for_selector("text=/Carta importada|ya estaba al día/", timeout=40000)
            msg = page.locator(".aviso").first.inner_text()
            comprobar("J2", "Importar carta publicada desde el panel", "Carta importada" in msg or "ya estaba al día" in msg, msg)
            page.wait_for_load_state("networkidle", timeout=20000)
            time.sleep(1.5)
            filas = page.locator("table tbody tr").count()
            comprobar("J3", "La tabla de la carta lista los productos importados", filas >= 90, f"filas={filas}")
            capturar(page, "J3-carta-importada")
            paso_actual["id"] = "J4-publicar"
            page.get_by_placeholder("alza del café").fill("Primera publicación de la carta en staging")
            page.get_by_role("button", name="Publicar carta").click()
            page.wait_for_selector("text=/Última publicación/", timeout=30000)
            comprobar("J4", "Publicar la carta: queda la revisión publicada", True, page.locator("text=/Última publicación/").first.inner_text()[:100])
            ir(page, FRONT + "/caja", "J5-caja")
            page.wait_for_load_state("networkidle", timeout=20000)
            time.sleep(2)
            # POS: las mesas viven en la pestaña «Mesas» (Mostrador es el default).
            page.get_by_role("tab", name=re.compile(r"^Mesas$", re.I)).click()
            time.sleep(0.5)
            cuerpo = page.inner_text("body")
            comprobar("J5", "La caja muestra las mesas del local", "Mesa 1" in cuerpo or page.locator("button:has-text('Mesa 1')").count() > 0 or page.locator("option:has-text('Mesa 1')").count() > 0, cuerpo[:140].replace("\n", " "))
            capturar(page, "J5-caja-con-mesas")
            yo = page.request.get(FRONT + "/api/cafeteria/yo").json()
            suc = yo["sucursales"][0]["sucursal_id"] if yo.get("sucursales") else ""
            carta = page.request.get(f"{FRONT}/api/cafeteria/sucursales/{suc}/carta").json() if suc else []
            comprobar("J6", "La carta operativa del local tiene los productos con precio", len(carta) >= 90 and all(x.get("precio_clp", 0) > 0 for x in carta), f"local={suc} productos={len(carta)}")
            pub = page.request.get(f"{API}/api/v1/public/catalog")
            comprobar("J7", "El catálogo público de la API exige credencial (401 sin Bearer)", pub.status == 401, f"estado={pub.status}")

        print("\n== K. Pedido por internet: código de retiro, QR y búsqueda en caja")
        cliente = ctx.new_page()                 # la persona que pide por internet: página aparte, sin sesión del equipo
        instrumentar(cliente)
        paso_actual["id"] = "K1-pedido"
        cliente.goto(WEB + "/carta.html", wait_until="load")
        cliente.wait_for_selector(".add-item:not([disabled])", timeout=25000)
        cliente.locator(".add-item:not([disabled])").first.click()
        cliente.wait_for_selector("#pedido-panel:not([hidden])", timeout=10000)
        cliente.fill("#pedido-nombre", "Prueba E2E")
        cliente.click("#pedido-enviar")
        cliente.wait_for_selector("#pedido-retiro:not([hidden])", timeout=30000)
        codigo = cliente.locator("#pedido-codigo").inner_text().replace(" ", "").strip()
        comprobar("K1", "La confirmación muestra un código de retiro corto (5 caracteres)", bool(re.fullmatch(r"[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{5}", codigo)), codigo)
        time.sleep(2)                                                              # deja cargar la imagen del QR
        qr_ok = cliente.evaluate("(() => { const i = document.querySelector('#pedido-qr'); return i.complete && i.naturalWidth > 0 })()")
        comprobar("K2", "El QR del pedido se dibuja en pantalla", bool(qr_ok))
        texto = cliente.inner_text("#pedido-confirmacion")
        token = re.search(r"#pedido=([\w-]{20,})", cliente.url)
        comprobar("K3", "La pantalla ya no muestra el token largo como «código» (solo está en la dirección)", bool(token) and token.group(1) not in texto)
        comprobar("K3b", "El QR se pide a la landing (mismo origen) con el token del pedido", any("/qr" in t["url"] and t["estado"] == 200 for t in trafico if t.get("paso") == "K1-pedido"))
        capturar(cliente, "K1-pedido-con-codigo-y-qr")
        cliente.reload(wait_until="load")                                          # recargar con el enlace: el código vuelve solo
        cliente.wait_for_selector("#pedido-retiro:not([hidden])", timeout=25000)
        comprobar("K4", "Al recargar con el enlace del pedido, el código y el QR reaparecen", cliente.locator("#pedido-codigo").inner_text().replace(" ", "").strip() == codigo)
        cliente.close()
        ir(page, FRONT + "/caja", "K5-caja")
        try:
            # POS: el retiro vive en la pestaña «Pedidos web» (también /caja#pedidos-web).
            page.get_by_role("tab", name=re.compile(r"Pedidos web", re.I)).click()
            page.wait_for_selector("[data-testid=codigo-retiro]:enabled", timeout=20000)   # se activa cuando la caja ya conoce su local
            page.fill("[data-testid=codigo-retiro]", codigo.lower())               # el personal puede escribirlo en minúsculas
            page.click("[data-testid=buscar-retiro]")
            page.wait_for_selector("[data-testid=pedido-web]", timeout=20000)
        except PwTimeout:
            capturar(page, "K5-fallo")
            comprobar("K5", "La caja encuentra el pedido por su código", False, f"url={limpiar_url(page.url)} | " + page.inner_text("body").replace("\n", " ")[:300])
            raise SystemExit(1)
        resumen = page.locator(".aviso").first.inner_text()
        comprobar("K5", "La caja encuentra el pedido por su código y muestra el resumen", codigo in resumen and "Prueba E2E" in resumen, resumen)
        comprobar("K6", "La cuenta del pedido queda abierta para entregar y cobrar", page.locator("[data-testid=pedido-web] li").count() >= 1)
        capturar(page, "K5-caja-retiro-por-codigo")
        page.fill("[data-testid=codigo-retiro]", "ZZZZ9"); page.click("[data-testid=buscar-retiro]")
        page.wait_for_selector("text=No hay un pedido con ese código", timeout=15000)
        comprobar("K7", "Un código inexistente da un mensaje claro", True)

        print("\n== I. API: pantalla estática con su propia CSP")
        r = ir(page, API + "/admin/fidelizacion/", "I1-fidelizacion")
        csp = r.headers.get("content-security-policy", "")
        comprobar("I1", "Pantalla de fidelización conserva su CSP (default-src 'self')", r.status == 200 and "default-src 'self'" in csp, f"estado={r.status} csp={csp[:60]}")
        time.sleep(1.5)
        comprobar("I1b", "Sin violaciones de CSP en esa pantalla", not violaciones_csp(page), str(violaciones_csp(page)))
        capturar(page, "I1-fidelizacion")
        j = page.request.get(API + "/salud")
        comprobar("I2", "API JSON con CSP restrictiva y HSTS", "default-src 'none'" in j.headers.get("content-security-policy", "") and "strict-transport-security" in j.headers)

        time.sleep(1 if a.rapido else 3)
        navegador.close()

    errores_consola = [c for c in consola if c["tipo"] in ("error", "pageerror")]
    informe = {"fecha_utc": FECHA, "navegador": "Firefox (Playwright)", "web": WEB, "front": FRONT, "api": API,
               "resumen": {"PASS": sum(1 for x in resultados if x["resultado"] == "PASS"), "FAIL": sum(1 for x in resultados if x["resultado"] == "FAIL")},
               "resultados": resultados, "errores_de_consola": errores_consola, "trafico": trafico}
    salida = RAIZ / "evidence" / "runs" / f"e2e_firefox_{FECHA}.json"
    salida.write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nRESUMEN: {informe['resumen']} | requests registrados: {len(trafico)} | errores de consola: {len(errores_consola)}")
    print("evidencia:", salida.relative_to(RAIZ), "| capturas:", CAPTURAS.relative_to(RAIZ))
    return 0 if informe["resumen"]["FAIL"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
