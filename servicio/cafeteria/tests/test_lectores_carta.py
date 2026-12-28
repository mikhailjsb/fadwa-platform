"""Navegador sin cabeza y OCR para cartas que el HTML no entrega (#265, #266)."""
from __future__ import annotations

import http.server
import threading

import pytest

from servicio.cafeteria import lectores_carta as lc

pytestmark_ocr = pytest.mark.skipif(not lc.ocr_disponible(), reason="sin tesseract")


def test_urls_de_imagenes_solo_del_mismo_sitio_y_sin_logos():
    html = ('<img src="/uploads/carta-1.jpg"><img src="/logo.png"><img src="https://otro.example/c.jpg">'
            '<img data-src="/uploads/carta-2.webp"><img src="/uploads/icon-wsp.png">')
    assert lc.urls_de_imagenes(html, "https://soho.example/nuestra-carta/") == [
        "https://soho.example/uploads/carta-1.jpg", "https://soho.example/uploads/carta-2.webp"]


def test_ocr_nunca_da_confianza_de_lectura_limpia():
    items = lc.items_de_ocr([("Latte grande $3.500", 96.0), ("texto sin precio", 90.0), ("Capuccino $2.900", 40.0)], "https://x.example/c.jpg")
    assert [i["precio_clp"] for i in items] == [3500, 2900]
    assert all(i["confianza"] <= 0.6 and i["fuente"] == "ocr" for i in items)       # siempre a revisión (umbral 0,75)
    assert items[1]["confianza"] < items[0]["confianza"]


@pytest.mark.skipif(not lc.ocr_disponible(), reason="sin tesseract")
def test_ocr_lee_una_carta_en_imagen_real():
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (900, 420), "white")
    d = ImageDraw.Draw(img)
    try:
        fuente = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 44)
    except OSError:
        pytest.skip("sin fuente de prueba")
    for i, linea in enumerate(["Latte grande $3.500", "Capuccino chico $2.900", "Kuchen de nuez $3.200"]):
        d.text((40, 40 + i * 110), linea, fill="black", font=fuente)
    buf = BytesIO()
    img.save(buf, "PNG")
    items = lc.items_de_ocr(lc.ocr_lineas(buf.getvalue()), "https://x.example/carta.png")
    assert sorted(i["precio_clp"] for i in items) == [2900, 3200, 3500]
    assert all(i["confianza"] <= 0.6 for i in items)


@pytest.mark.skipif(not lc.navegador_disponible(), reason="sin navegador")
def test_navegador_renderiza_carta_hecha_con_javascript():
    pagina = (b"<html><body><div id=m></div><script>"
              b"document.getElementById('m').innerHTML='<ul><li>Latte grande $3.500</li><li>Kuchen $3.200</li></ul>';"
              b"</script></body></html>")

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(pagina)
        def log_message(self, *a): pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        dom = lc.renderizar_html(f"http://127.0.0.1:{srv.server_port}/", permitir_local=True)
    finally:
        srv.shutdown()
    assert dom and "Latte grande $3.500" in dom and "<script>" not in dom.split("<body>")[1][:20]
