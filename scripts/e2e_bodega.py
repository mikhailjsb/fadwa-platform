"""Prueba funcional de /bodega con navegador real contra la demo local (datos sintéticos): recorre lo que hace cada persona.

Uso (con la demo en :8000 y el front en :3001):
    FADWA_FRONT=http://127.0.0.1:3001 DEMO_CLAVE=... DEMO_TOTP=... python -u scripts/e2e_bodega.py

Dos personas, como en el local: gerencia define (insumos, extras) y bodega opera (recibir, pasar a cocina, contar).
También comprueba que cada rol ve solo las pestañas que puede usar y que en celular no hay desborde horizontal.
Falla con código distinto de cero si algo no se comporta como se espera; deja capturas en evidence/e2e-bodega/<fecha>/."""
from __future__ import annotations

import datetime as dt
import re
import os
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from playwright.sync_api import expect, sync_playwright  # noqa: E402

from servicio import totp  # noqa: E402

FRONT = os.environ.get("FADWA_FRONT", "http://127.0.0.1:3001")
CLAVE = os.environ["DEMO_CLAVE"]
TOTP = os.environ["DEMO_TOTP"]
SALIDA = RAIZ / "evidence" / "e2e-bodega" / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
fallos: list[str] = []
ULTIMO_CODIGO = [""]


def comprobar(condicion: bool, texto: str) -> None:
    print(("OK    " if condicion else "FALLA ") + texto, flush=True)
    if not condicion:
        fallos.append(texto)


def entrar(page, usuario: str, con_totp: bool) -> None:
    page.goto(FRONT + "/")
    page.wait_for_selector("button:has-text('Ingresar'):enabled")
    page.get_by_label("Usuario").fill(usuario)
    page.get_by_label("Clave", exact=True).fill(CLAVE)
    page.get_by_role("button", name="Ingresar").click()
    if con_totp:
        page.wait_for_selector("input[pattern='[0-9]{6}']")
        # El servicio no acepta dos veces el mismo código: si se acaba de usar uno, se espera al siguiente (cada 30 s).
        recuerdo = Path(os.environ.get("TMPDIR", "/tmp")) / ".fadwa_e2e_ultimo_codigo"   # también entre corridas seguidas
        if not ULTIMO_CODIGO[0] and recuerdo.exists():
            ULTIMO_CODIGO[0] = recuerdo.read_text().strip()
        while totp.codigo(TOTP) == ULTIMO_CODIGO[0]:
            page.wait_for_timeout(1000)
        ULTIMO_CODIGO[0] = totp.codigo(TOTP)
        recuerdo.write_text(ULTIMO_CODIGO[0])
        page.locator("input[pattern='[0-9]{6}']").fill(ULTIMO_CODIGO[0])
        page.get_by_test_id("confirmar-totp").click()
    page.wait_for_url(lambda u: urlsplit(u).path != "/")
    page.goto(FRONT + "/bodega")
    page.wait_for_selector("h1:has-text('Bodega')")
    expect(page.locator(".lateral")).to_be_visible()   # ya llegaron los roles y se pintó el menú lateral (con el shell nuevo los grupos viven ahí)
    page.wait_for_load_state("networkidle")


# Hojas que, para algunos roles, son la única de su grupo: el grupo no muestra pestañas y basta con entrar a él.
GRUPO_UNICO = {"Pedir": "compras", "Temperaturas": "sanitario", "Descongelación": "laboratorio"}
GRUPOS = ("stock", "compras", "produccion", "sanitario", "alertas", "laboratorio")   # con el shell nuevo cada grupo es un acceso del menú lateral


def _buscar(page, nombre: str) -> bool:
    """Recorre los grupos (URL ?grupo=) hasta encontrar la hoja; deja la pantalla en el grupo donde está."""
    for grupo in GRUPOS:
        if page.get_by_role("tab", name=nombre, exact=True).count():
            return True
        page.goto(f"{FRONT}/bodega?grupo={grupo}")
        page.wait_for_selector(".lateral")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(400)
    return bool(page.get_by_role("tab", name=nombre, exact=True).count())


def hay_pestana(page, nombre: str) -> bool:
    """¿Existe la hoja en algún grupo para este rol?"""
    return _buscar(page, nombre)


def pestana(page, nombre: str) -> None:
    """Abre una hoja por su nombre, entrando antes a su grupo si hace falta."""
    if not _buscar(page, nombre):
        # Hoja única del grupo (p. ej. Temperaturas): el grupo no muestra pestañas; basta con entrar a su grupo.
        grupo = GRUPO_UNICO.get(nombre)
        if grupo:
            page.goto(f"{FRONT}/bodega?grupo={grupo}")
            page.wait_for_selector(".lateral")
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(400)
        return
    page.get_by_role("tab", name=nombre, exact=True).first.click()


def aviso(page) -> str:
    return page.locator(".aviso").first.inner_text(timeout=8000)


def gerencia(nav, marca: str, cafe: str, vaso: str) -> None:
    page = nav.new_context(viewport={"width": 1440, "height": 900}).new_page()
    page.set_default_timeout(15000)
    entrar(page, "gerente", True)
    print("\n== Gerencia define", flush=True)
    comprobar(hay_pestana(page, "Insumos") and hay_pestana(page, "Recetas y extras"), "gerencia ve «Insumos» y «Recetas y extras»")
    comprobar(not hay_pestana(page, "Recibir compra"), "gerencia no ve «Recibir compra» (no es quien recibe: así no llena todo para recibir un rechazo)")
    pestana(page, "Insumos")
    page.get_by_label("Nombre").fill(cafe)
    page.get_by_label("¿En qué se cuenta?").select_option("g")
    page.get_by_role("button", name="Guardar insumo").click()
    comprobar("1 creado" in aviso(page), "crear un insumo lo guarda y lo informa")
    expect(page.get_by_role("cell", name=cafe)).to_have_count(1)
    comprobar(True, "el insumo aparece en la lista de existentes")
    page.get_by_label("Nombre").fill("")
    page.get_by_role("button", name="Guardar insumo").click()
    comprobar("nombre" in page.get_by_role("alert").first.inner_text().lower(), "sin nombre explica qué falta")
    page.locator("summary", has_text="pegar varios").click()
    page.get_by_label("Lista de insumos").fill(f"{vaso}; u; 50\nHarina UX {marca}; kg")
    page.get_by_role("button", name="Guardar la lista").click()
    expect(page.get_by_role("cell", name=vaso)).to_have_count(1)
    comprobar(True, "lo válido de la lista sí se guarda")
    comprobar("no kilos" in page.get_by_role("alert").first.inner_text(), "los kilos se rechazan con una explicación")
    page.screenshot(path=str(SALIDA / "02-insumos.png"), full_page=True)
    pestana(page, "Recetas y extras")
    comprobar(page.get_by_role("heading", name="Extras (leche de avena, shot extra…)").is_visible(), "la pantalla de recetas y extras abre")
    page.get_by_role("button", name="Nuevo extra").click()
    page.get_by_label("Nombre del extra").fill(f"Leche de avena {marca}")
    page.get_by_label("Precio extra").fill("500")
    page.get_by_role("button", name="Guardar extra").click()
    comprobar("guardado" in aviso(page), "un extra se crea desde la pantalla")
    expect(page.locator("li", has_text=f"Leche de avena {marca}")).to_have_count(1)
    comprobar(True, "y aparece en la lista de extras")
    page.screenshot(path=str(SALIDA / "02b-extras.png"), full_page=True)


def bodega(nav, cafe: str) -> None:
    page = nav.new_context(viewport={"width": 1440, "height": 900}).new_page()
    page.set_default_timeout(15000)
    entrar(page, "bodega", False)
    print("\n== Bodega opera", flush=True)
    comprobar(not hay_pestana(page, "Insumos") and not hay_pestana(page, "Recetas y extras"), "bodega no ve las pestañas de gerencia")
    for nombre in ("Qué tengo", "Pasar a cocina", "Recibir compra", "Contar stock", "Historial y mermas"):
        pestana(page, nombre)
        ayuda = page.get_by_test_id("ayuda-pestana").inner_text()
        comprobar(len(ayuda) > 20, f"«{nombre}» explica para qué sirve: {ayuda[:60]}…")
    page.screenshot(path=str(SALIDA / "01-nav.png"), full_page=True)

    # --- recibir: vista previa en vivo, validación y registro
    pestana(page, "Recibir compra")
    page.get_by_label("1. ¿Quién lo entregó?").select_option(index=1)
    page.get_by_label("Producto").select_option(label=cafe)
    page.get_by_label("Cuántos llegaron").fill("2")
    page.get_by_label("Cuántos g trae cada uno").fill("1000")
    page.get_by_label("Precio de cada uno").fill("24000")
    previa = page.get_by_test_id("entrada-0").inner_text()
    comprobar("2.000 g" in previa and "$24 por g" in previa, f"vista previa: {previa}")
    comprobar(page.locator("details[open]").count() == 0, "los detalles de rechazo siguen plegados si no hay nada")
    page.locator("summary", has_text="Si algo llegó mal").click()
    page.get_by_label("De lo que llegó, cuántos se rechazan").fill("1")
    comprobar(page.get_by_role("button", name="Guardar recepción").is_disabled(), "rechazar sin motivo no deja guardar")
    comprobar("motivo" in page.get_by_text("Para guardar falta").locator("xpath=..").inner_text().lower(), "y dice que falta el motivo")
    page.get_by_label("Por qué (obligatorio").fill("bolsa rota")
    previa = page.get_by_test_id("entrada-0").inner_text()
    comprobar("1.000 g" in previa and "sin lo rechazado" in previa, f"lo rechazado no entra: {previa}")
    page.screenshot(path=str(SALIDA / "03-recibir.png"), full_page=True)
    page.get_by_role("button", name="Guardar recepción").click()
    comprobar("Recepción registrada" in aviso(page), "la recepción se registra")

    # --- qué tengo: el stock refleja lo recibido
    pestana(page, "Qué tengo")
    page.get_by_test_id("buscar-insumo").fill(cafe)
    inventario = page.locator("section", has=page.get_by_role("heading", name="Todo el inventario"))
    comprobar(inventario.first.is_visible() and inventario.first.bounding_box()["y"] < 450, "el inventario va primero en «Qué tengo», sin bajar por la pantalla")
    fila = inventario.locator("tr", has_text=cafe).first.inner_text()
    comprobar("1.000" in fila, f"el inventario muestra lo que entró: {fila.replace(chr(9), ' | ')}")

    # --- pasar a cocina
    pestana(page, "Pasar a cocina")
    page.get_by_label("1. ¿Qué sacas?").select_option(label=cafe)
    page.get_by_label("2. ¿Cuánto?").fill("400")
    resumen = page.get_by_test_id("resumen-traslado").inner_text()
    comprobar("400.000 g" in resumen, f"con «envases completos» el resumen avisa que son 400.000 g (no 400 g): {resumen}")
    comprobar(page.get_by_role("button", name="Pasar a cocina", exact=True).is_disabled(), "y como no hay tanto, no deja pasarlo")
    page.get_by_label("En qué medida").select_option(label="g (cantidad exacta)")
    resumen = page.get_by_test_id("resumen-traslado").inner_text()
    comprobar("400 g" in resumen, f"con la cantidad exacta el resumen dice: {resumen}")
    page.get_by_role("button", name="Pasar a cocina", exact=True).click()
    comprobar("pasaron" in aviso(page), f"pasar a la cocina se anota: {aviso(page)[:90]}")
    page.screenshot(path=str(SALIDA / "04-cocina.png"), full_page=True)
    pestana(page, "Qué tengo")
    page.get_by_test_id("buscar-insumo").fill(cafe)
    fila = inventario.locator("tr", has_text=cafe).first.inner_text()
    comprobar("600" in fila and "400" in fila, f"la bodega queda con 600 g y la cocina con 400 g: {fila.replace(chr(9), ' | ')}")

    # --- contar
    pestana(page, "Contar stock")
    comprobar(page.get_by_label("1. ¿Dónde estás contando?").input_value() != "", "contar parte con la bodega elegida")
    page.get_by_label("2. ¿Qué insumo?").select_option(label=f"{cafe} (g)")
    page.get_by_label("3. ¿Cuánto hay?").fill("600")
    page.get_by_role("button", name="Guardar conteo").click()
    comprobar("coincide" in aviso(page), f"contar lo que hay coincide con el sistema: {aviso(page)[:70]}")
    page.get_by_label("3. ¿Cuánto hay?").fill("550")
    page.get_by_role("button", name="Guardar conteo").click()
    page.wait_for_timeout(1500)
    comprobar("diferencia" in aviso(page), f"contar de menos deja una diferencia para revisar: {aviso(page)[:90]}")

    # --- celular: sin desborde horizontal
    movil = nav.new_context(viewport={"width": 390, "height": 844}).new_page()
    movil.set_default_timeout(15000)
    entrar(movil, "bodega", False)
    for vista in ("Recibir compra", "Pasar a cocina", "Contar stock", "Qué tengo"):
        pestana(movil, vista)
        dif = movil.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        comprobar(dif <= 0, f"en celular no hay desborde horizontal en «{vista}» ({dif}px)")
    pestana(movil, "Recibir compra")
    movil.screenshot(path=str(SALIDA / "05-celular.png"), full_page=True)


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    marca = uuid.uuid4().hex[:5]
    cafe, vaso = f"Café UX {marca}", f"Vaso UX {marca}"
    with sync_playwright() as pw:
        nav = pw.chromium.launch(headless=True)
        gerencia(nav, marca, cafe, vaso)
        bodega(nav, cafe)
        nav.close()
    print(f"\n{'FALLARON ' + str(len(fallos)) if fallos else 'TODO OK'} · capturas en {SALIDA}", flush=True)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
