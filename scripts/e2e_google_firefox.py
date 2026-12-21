"""E2E real del ingreso con Google en Firefox (ventana visible): botón → Google (correo y clave de la cuenta de prueba) → consentimiento →
retorno al front → código de dos pasos de la plataforma → pantallas. Registra cada request/respuesta como `e2e_firefox_staging.py`.

La cuenta de Google se pasa por variables de entorno del proceso (FADWA_E2E_GOOGLE_EMAIL / FADWA_E2E_GOOGLE_CLAVE): nunca se imprimen, se registran ni
se guardan; las capturas se toman ANTES de escribir la clave y la evidencia enmascara los cuerpos con secretos. Si Google pide verificación adicional
(teléfono, código, CAPTCHA, «navegador no seguro») el script espera a que la persona la complete en la ventana; no intenta evadirla.
El código de dos pasos de la plataforma lo escribe la persona: este script no genera ni conoce códigos TOTP.

Uso: FADWA_E2E_GOOGLE_EMAIL=... FADWA_E2E_GOOGLE_CLAVE=... python scripts/e2e_google_firefox.py [--espera 300]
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_firefox_staging as base  # noqa: E402
from playwright.sync_api import TimeoutError as PwTimeout  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

RAIZ = base.RAIZ


def host(page) -> str:
    return urlsplit(page.url).netloc


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--espera", type=int, default=300, help="segundos para pasos humanos (verificación de Google, código de la plataforma)")
    a = ap.parse_args()
    correo, clave = os.environ.get("FADWA_E2E_GOOGLE_EMAIL"), os.environ.get("FADWA_E2E_GOOGLE_CLAVE")
    if not (correo and clave):
        print("Faltan FADWA_E2E_GOOGLE_EMAIL y FADWA_E2E_GOOGLE_CLAVE")
        return 2
    with sync_playwright() as pw:
        navegador = pw.firefox.launch(headless=False, slow_mo=400)
        ctx = navegador.new_context(viewport={"width": 1280, "height": 860}, locale="es-CL")
        ctx.set_default_timeout(30000)
        page = ctx.new_page()
        base.instrumentar(page)

        print("\n== 1. Front → botón «Entrar con Google»")
        base.ir(page, base.FRONT + "/", "G1-front")
        page.wait_for_selector("[data-testid=entrar-con-google]", timeout=20000)
        base.capturar(page, "G1-front-con-boton")
        base.comprobar("G1", "El botón «Entrar con Google» está visible", page.locator("[data-testid=entrar-con-google]").is_visible())
        base.paso_actual["id"] = "G2-clic"
        page.locator("[data-testid=entrar-con-google]").click()
        page.wait_for_url(re.compile(r"accounts\.google\.com"), timeout=30000)
        base.comprobar("G2", "El clic lleva a Google (302 desde /api/auth/google)", host(page) == "accounts.google.com", base.limpiar_url(page.url))
        time.sleep(2)
        base.capturar(page, "G2-google-inicio")

        print("\n== 2. Google: cuenta y clave (tecleadas en la ventana)")
        base.paso_actual["id"] = "G3-google-cuenta"
        try:
            ident = page.locator("input[type=email], input[name=identifier]").first
            ident.wait_for(state="visible", timeout=15000)
            ident.fill(correo)
            base.capturar(page, "G3-correo-escrito")
            page.locator("#identifierNext, button:has-text('Siguiente'), button:has-text('Next')").first.click()
            base.paso_actual["id"] = "G4-google-clave"
            pw_in = page.locator("input[type=password], input[name=Passwd]").first
            pw_in.wait_for(state="visible", timeout=25000)
            base.capturar(page, "G4-pide-clave")  # antes de escribirla
            pw_in.fill(clave)
            page.locator("#passwordNext, button:has-text('Siguiente'), button:has-text('Next')").first.click()
            time.sleep(4)
        except PwTimeout:
            base.comprobar("G3", "Google acepta el correo y pide la clave", False, f"quedó en {base.limpiar_url(page.url)} | {page.inner_text('body')[:140]!r}")
            base.capturar(page, "G3-bloqueo")

        print(f"\n== 3. Verificaciones de Google, consentimiento y retorno (hasta {a.espera}s; si aparece algo, complétalo tú en la ventana)")
        base.paso_actual["id"] = "G5-consentimiento"
        limite = time.time() + a.espera
        avisado = False
        while time.time() < limite and host(page) != urlsplit(base.FRONT).netloc:
            cuerpo = page.inner_text("body").lower() if host(page).endswith("google.com") else ""
            if any(x in cuerpo for x in ("not secure", "no es seguro", "may not be secure", "puede que este navegador")):
                base.comprobar("G5", "Google no bloquea el navegador automatizado", False, "Google rechazó el navegador de automatización («no seguro»)")
                base.capturar(page, "G5-google-bloquea-navegador")
                break
            boton = page.locator("#submit_approve_access, button:has-text('Continuar'), button:has-text('Continue'), button:has-text('Permitir'), button:has-text('Allow')")
            if boton.count() and "consent" in page.url:
                base.capturar(page, "G5-consentimiento")
                boton.first.click()
                time.sleep(3)
                continue
            if not avisado and any(x in page.url for x in ("challenge", "signin/v2", "speedbump")):
                print("  ↳ Google pide una verificación adicional: complétala en la ventana de Firefox…", flush=True)
                base.capturar(page, "G5-verificacion-google")
                avisado = True
            time.sleep(1.5)
        if host(page) != urlsplit(base.FRONT).netloc:
            base.comprobar("G6", "Se vuelve al front tras autenticar en Google", False, f"sigue en {base.limpiar_url(page.url)}")
        else:
            page.wait_for_load_state("networkidle", timeout=30000)
            time.sleep(2)
            destino = base.limpiar_url(page.url)
            retorno = [t for t in base.trafico if "/api/auth/google/callback" in t["url"]]
            base.comprobar("G6", "Retorno de Google a /api/auth/google/callback con 302", any(t["estado"] == 302 for t in retorno), f"{[(t['estado'], t.get('location', '')[-60:]) for t in retorno]}")
            print("  ↳ destino tras Google:", destino)
            base.capturar(page, "G6-retorno")
            q = parse_qs(urlsplit(page.url).query)
            if q.get("error"):
                base.comprobar("G7", "Ingreso con Google completado", False, f"la plataforma devolvió error={q['error'][0]} | {page.inner_text('[role=alert]')[:140] if page.locator('[role=alert]').count() else ''}")
            elif q.get("paso") == ["totp_google"]:
                base.comprobar("G7", "Google aceptado; la plataforma pide el código de dos pasos", True, "paso=totp_google")
                print(f"  ↳ ESCRIBE el código de tu app de autenticación en la ventana ({a.espera}s)…", flush=True)
                try:
                    page.wait_for_url(lambda u: urlsplit(u).path not in ("/", "/login"), timeout=a.espera * 1000)
                except PwTimeout:
                    base.comprobar("G8", "Código de dos pasos aceptado y entrada al sistema", False, "no se completó en el tiempo dado")
            else:
                base.comprobar("G7", "Ingreso con Google completado sin pasos extra", "/login" not in page.url, destino)

            if "/login" not in page.url and host(page) == urlsplit(base.FRONT).netloc:
                page.wait_for_load_state("networkidle", timeout=30000)
                time.sleep(2)
                base.comprobar("G8", "Sesión abierta por Google: el front sale del login", True, base.limpiar_url(page.url))
                base.capturar(page, "G8-dentro")
                print("\n== 4. Pantallas con la sesión de Google")
                for ruta in ("/accesos", "/cuenta", "/caja", "/bodega", "/carta", "/gestion"):
                    base.ir(page, base.FRONT + ruta, f"H-{ruta}")
                    page.wait_for_load_state("networkidle", timeout=25000)
                    time.sleep(1.2)
                    llamadas = [t for t in base.trafico if t.get("paso") == f"H-{ruta}" and t["url"].endswith(("/api/cafeteria/yo", "/api/accesos"))]
                    cuerpo = page.inner_text("body").replace("\n", " ")[:130]
                    ok = ruta == "/cuenta" or (bool(llamadas) and all(t["estado"] == 200 for t in llamadas) and "no permite" not in cuerpo.lower())
                    base.comprobar(f"H{ruta}", f"{ruta} carga con la sesión de Google", ok, f"{[t['estado'] for t in llamadas]} | {cuerpo}")
                    base.capturar(page, f"H-{ruta.strip('/')}")
        time.sleep(3)
        navegador.close()

    informe = {"fecha_utc": base.FECHA, "navegador": "Firefox (Playwright)", "flujo": "Google real", "resumen": {"PASS": sum(1 for x in base.resultados if x["resultado"] == "PASS"),
               "FAIL": sum(1 for x in base.resultados if x["resultado"] == "FAIL")}, "resultados": base.resultados,
               "errores_de_consola": [c for c in base.consola if c["tipo"] in ("error", "pageerror")], "trafico": [t for t in base.trafico if "google.com" not in t["url"] or t["metodo"] == "GET" and t["recurso"] == "document"]}
    salida = RAIZ / "evidence" / "runs" / f"e2e_google_firefox_{base.FECHA}.json"
    salida.write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nRESUMEN: {informe['resumen']} | evidencia: {salida.relative_to(RAIZ)} | capturas: {base.CAPTURAS.relative_to(RAIZ)}")
    return 0 if informe["resumen"]["FAIL"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
