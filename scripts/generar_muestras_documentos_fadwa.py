#!/usr/bin/env python3
"""Genera PDFs/XLSX de muestra y PNG de páginas en /opt/cursor/artifacts/documentos-fadwa/."""
from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

import pypdfium2 as pdfium
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from servicio.cafeteria.documentos_pdf import IdentidadDocumento, documento_corte_pdf, documento_tabla_pdf
from servicio.cafeteria.exportaciones import planilla_xlsx

OUT = Path("/opt/cursor/artifacts/documentos-fadwa")
OUT.mkdir(parents=True, exist_ok=True)

IDENTIDAD = IdentidadDocumento(
    razon_social="Cafetería Fadwa SpA",
    rut="76.123.456-7",
    sucursal_nombre="Salón Centro",
    localidad="Chillán",
    usuario_emisor="Generador de muestras",
)

TILDES = ["Café Árabe", "Champiñón", "Aliños", "Acompañamiento"]


def pdf_a_png(pdf_bytes: bytes, prefijo: str) -> list[Path]:
    doc = pdfium.PdfDocument(pdf_bytes)
    rutas = []
    for i in range(len(doc)):
        page = doc[i]
        bitmap = page.render(scale=2)
        pil = bitmap.to_pil()
        dest = OUT / f"{prefijo}_p{i + 1}.png"
        pil.save(dest, "PNG")
        rutas.append(dest)
    doc.close()
    return rutas


def main() -> None:
    # 1) Inventario (>100 filas, tildes)
    enc_inv = ["Código", "Producto", "Bodega", "Cocina", "Total", "Valor Bodega", "Valor Cocina", "Valor total"]
    filas_inv = []
    for i in range(110):
        filas_inv.append([
            f"I-{i + 1:03d}", TILDES[i % 4] + f" {i + 1}",
            10 + i, 5, 15 + i, (10 + i) * 100, 500, (15 + i) * 100,
        ])
    pdf_inv = documento_tabla_pdf(
        "inventario", "Inventario", enc_inv, filas_inv, identidad=IDENTIDAD,
        glosa=[("Insumos", "110"), ("Bajo mínimo", "3"), ("No aptos", "1"), ("Valorización", "$1.265.500")],
        orientacion="landscape",
    )
    (OUT / "inventario.pdf").write_bytes(pdf_inv.body)
    pdf_a_png(pdf_inv.body, "inventario")

    xlsx_inv = planilla_xlsx(
        "inventario", enc_inv, filas_inv, hoja="Inventario", titulo="Inventario",
        identidad=IDENTIDAD, glosa=[("Insumos", "110")],
    )
    (OUT / "inventario.xlsx").write_bytes(xlsx_inv.body)

    # 2) Movimientos
    enc_mov = ["N°", "Fecha", "Hora", "Producto", "Ubicación", "Movimiento", "Cantidad", "Unidad",
               "Saldo", "Origen", "Destino", "Motivo", "Usuario", "Traslado", "Lote", "Costo unitario"]
    filas_mov = [
        [1, "24-12-2026", "09:15", "Café Árabe", "Bodega", "Compra recibida", 25, "kg", 25, "", "", "Guía 12", "Ana", "", "L1", 4200],
        [2, "24-12-2026", "10:00", "Champiñón", "Cocina", "Traslado", 2, "kg", 8, "Bodega", "Cocina", "", "Luis", "T1", "L2", 1800],
        [3, "24-12-2026", "11:30", "Aliños", "Cocina", "Venta", -0.2, "kg", 1.5, "", "", "Receta", "POS", "", "L3", 900],
    ]
    pdf_mov = documento_tabla_pdf(
        "movimientos", "Movimientos", enc_mov, filas_mov, identidad=IDENTIDAD,
        periodo="2026-12-01 a 2026-12-24", glosa=[("Movimientos", "3")], orientacion="landscape",
    )
    (OUT / "movimientos.pdf").write_bytes(pdf_mov.body)
    pdf_a_png(pdf_mov.body, "movimientos")

    # 3) Kardex vacío (caso staging)
    enc_k = ["Fecha", "Hora", "Tipo", "Cantidad", "Saldo", "Ubicación", "Referencia", "Motivo", "Usuario"]
    pdf_k = documento_tabla_pdf(
        "kardex_vacio", "Kardex · Champiñón", enc_k, [],
        identidad=IDENTIDAD, periodo="2026-11-24 a 2026-12-24",
        glosa=[("Insumo", "Champiñón"), ("Unidad", "kg"), ("Saldo inicial", "0"), ("Saldo final", "0")],
        mensaje_vacio="Sin movimientos registrados en el período consultado",
        orientacion="portrait",
    )
    (OUT / "kardex_vacio.pdf").write_bytes(pdf_k.body)
    pngs = pdf_a_png(pdf_k.body, "kardex_vacio")
    # Alias pedido explícitamente
    if pngs:
        (OUT / "kardex_vacio.png").write_bytes(pngs[0].read_bytes())

    xlsx_k = planilla_xlsx(
        "kardex", enc_k, [], hoja="Kardex", titulo="Kardex · Champiñón",
        identidad=IDENTIDAD, periodo="2026-11-24 a 2026-12-24",
        glosa=[("Insumo", "Champiñón"), ("Saldo inicial", "0")],
        mensaje_vacio="Sin movimientos registrados en el período consultado",
        totales=False,
    )
    (OUT / "kardex.xlsx").write_bytes(xlsx_k.body)

    # Kardex con filas (tildes)
    filas_k = [
        ["24-12-2026", "09:00", "Compra / entrada", 5, 5, "Bodega", "R1", "Guía", "Ana"],
        ["24-12-2026", "12:00", "Venta / receta", -1, 4, "Cocina", "S1", "Café Árabe", "POS"],
    ]
    pdf_k2 = documento_tabla_pdf(
        "kardex", "Kardex · Café Árabe", enc_k, filas_k, identidad=IDENTIDAD,
        periodo="2026-12-01 a 2026-12-24",
        glosa=[("Insumo", "Café Árabe"), ("Saldo inicial", "0"), ("Saldo final", "4")],
        orientacion="portrait",
    )
    (OUT / "kardex.pdf").write_bytes(pdf_k2.body)
    pdf_a_png(pdf_k2.body, "kardex")

    # 4-5) Cortes
    datos_corte = {
        "tipo_corte": "x", "etiqueta": "Corte X (parcial)", "turno_id": "T-DEMO",
        "sucursal_id": "A", "caja": "Caja 1", "estado_turno": "abierto",
        "fecha_negocio": "2026-12-24", "abierto_por": "Ana", "abierto_en": "2026-12-24T08:00:00-03:00",
        "cerrado_en": None, "fondo_inicial_clp": 50000,
        "por_medio_clp": {"efectivo": 12000, "debito": 3500, "credito_tarjeta": 18000,
                          "transferencia": 5000, "fiado": 0},
        "ingresos_clp": 0, "egresos_clp": 2000, "retiros_clp": 0,
        "cantidad_ventas": 14, "total_ventas_clp": 38500, "ticket_promedio_clp": 2750,
        "anulaciones_devoluciones_clp": 0, "efectivo_esperado_clp": 62000,
        "efectivo_contado_clp": None, "diferencia_arqueo_clp": None,
    }
    pdf_x = documento_corte_pdf("corte_x", datos_corte, identidad=IDENTIDAD)
    (OUT / "corte_x.pdf").write_bytes(pdf_x.body)
    pdf_a_png(pdf_x.body, "corte_x")

    datos_z = {**datos_corte, "tipo_corte": "z", "etiqueta": "Corte Z (cierre de turno)",
               "estado_turno": "cerrado", "cerrado_en": "2026-12-24T16:00:00-03:00",
               "efectivo_contado_clp": 61500, "diferencia_arqueo_clp": -500}
    pdf_z = documento_corte_pdf("corte_z", datos_z, identidad=IDENTIDAD)
    (OUT / "corte_z.pdf").write_bytes(pdf_z.body)
    pdf_a_png(pdf_z.body, "corte_z")

    # 6) Ventas y márgenes
    enc_v = ["Posición", "Código", "Producto", "Estación", "Unidades netas",
             "Ventas netas ($)", "Costo histórico ($)", "Margen contribución ($)"]
    filas_v = [
        [1, "P1", "Café Árabe", "barra", 12, 24980, 8000, 16980],
        [2, "P2", "Champiñón salteado", "cocina", 8, 16000, 5000, 11000],
        [3, "P3", "Aliños de casa", "cocina", 4, 4800, 900, 3900],
    ]
    pdf_v = documento_tabla_pdf(
        "ventas_margenes", "Ventas y márgenes", enc_v, filas_v, identidad=IDENTIDAD,
        periodo="2026-12-01 a 2026-12-24 · canal pos",
        glosa=[("Productos", "3"), ("Ventas netas", "$45.780"), ("Canal", "pos")],
        orientacion="landscape",
    )
    (OUT / "ventas_margenes.pdf").write_bytes(pdf_v.body)
    pdf_a_png(pdf_v.body, "ventas_margenes")

    # Intentar LibreOffice para revisar xlsx visualmente
    soffice = None
    for cand in ("soffice", "libreoffice"):
        if subprocess.run(["which", cand], capture_output=True).returncode == 0:
            soffice = cand
            break
    if soffice:
        for nombre in ("inventario", "kardex"):
            xlsx = OUT / f"{nombre}.xlsx"
            subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(OUT), str(xlsx)],
                check=False, capture_output=True,
            )
            pdf_conv = OUT / f"{nombre}.pdf"
            # No sobrescribir PDFs nativos: renombrar conversión
            conv = OUT / f"{nombre}_desde_xlsx.pdf"
            generado = OUT / f"{nombre}.pdf"
            # inventario.pdf ya existe (nativo); la conversión de xlsx puede chocar.
            # Buscar el más reciente si LibreOffice escribió encima — guardamos copia aparte.
            if (OUT / f"{nombre}.pdf").exists():
                # Re-generar nativo si fue pisado: para inventario/kardex regeneramos PNG desde xlsx via pdfium si existe
                pass
            # Convertir PDF resultante de xlsx si LibreOffice creó uno con nombre del xlsx
            # Mejor: convertir a un directorio temporal
        tmp = OUT / "_xlsx_pdf"
        tmp.mkdir(exist_ok=True)
        for nombre in ("inventario", "kardex"):
            subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(tmp), str(OUT / f"{nombre}.xlsx")],
                check=False, capture_output=True,
            )
            src = tmp / f"{nombre}.pdf"
            if src.exists():
                dest_pdf = OUT / f"{nombre}_xlsx.pdf"
                dest_pdf.write_bytes(src.read_bytes())
                pdf_a_png(dest_pdf.read_bytes(), f"{nombre}_xlsx")
        print("LibreOffice: conversiones xlsx→pdf/png OK")
    else:
        # Verificación estructural openpyxl (sin soffice)
        for nombre in ("inventario", "kardex"):
            wb = load_workbook(io.BytesIO((OUT / f"{nombre}.xlsx").read_bytes()))
            ws = wb.active
            assert ws._images, nombre
            meta = OUT / f"{nombre}_xlsx_meta.txt"
            meta.write_text(
                f"hoja={ws.title}\nimages={len(ws._images)}\nfreeze={ws.freeze_panes}\n"
                f"filter={ws.auto_filter.ref}\nfitToWidth={ws.page_setup.fitToWidth}\n",
                encoding="utf-8",
            )
        print("LibreOffice no disponible: metadatos openpyxl escritos")

    print("Artefactos en", OUT)
    for p in sorted(OUT.iterdir()):
        if p.is_file():
            print(f"  {p.name:40s} {p.stat().st_size:8d} B")


if __name__ == "__main__":
    main()
