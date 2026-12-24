#!/usr/bin/env python3
"""Genera PDFs/XLSX de muestra y PNG de páginas en /opt/cursor/artifacts/documentos-fadwa/.

Usa las columnas REALES de Inventario (15), Movimientos (16) y Kardex (9).
"""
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
from servicio.cafeteria.vouchers import (
    pdf_credito_factura,
    pdf_credito_guia,
    pdf_orden_compra,
    pdf_recepcion,
)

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

# Columnas reales (con costos) — Inventario 15 cols, Movimientos 16, Kardex 9/10
ENC_INV = [
    "Código", "Producto", "Unidad", "Bodega", "Cocina", "Total",
    "No apto (vencido o bloqueado)", "Mínimo", "Contenido del envase",
    "Última recepción", "Próximo vencimiento",
    "Último precio", "Valor Bodega", "Valor Cocina", "Valor total",
]
ENC_MOV = [
    "N°", "Fecha", "Hora", "Producto", "Ubicación", "Movimiento", "Cantidad", "Unidad",
    "Saldo en la ubicación", "Origen", "Destino", "Motivo o documento", "Usuario",
    "Traslado", "Lote", "Costo unitario",
]
ENC_KARDEX = ["Fecha", "Hora", "Tipo", "Cantidad", "Saldo", "Ubicación", "Referencia", "Motivo", "Usuario"]


def pdf_a_png(pdf_bytes: bytes, prefijo: str) -> list[Path]:
    doc = pdfium.PdfDocument(io.BytesIO(pdf_bytes))
    rutas = []
    for i in range(len(doc)):
        page = doc[i]
        pil = page.render(scale=2).to_pil()
        dest = OUT / f"{prefijo}_p{i + 1}.png"
        pil.save(dest, "PNG")
        rutas.append(dest)
    doc.close()
    return rutas


def main() -> None:
    # 1) Inventario 15 columnas reales, >100 filas, tildes
    filas_inv = []
    for i in range(110):
        filas_inv.append([
            f"I-{i + 1:03d}", TILDES[i % 4] + f" {i + 1}", "kg",
            10 + i, 5, 15 + i, 0, 8, 1,
            "20-12-2026", "20-06-2027",
            4200, (10 + i) * 100, 500, (15 + i) * 100 + 500,
        ])
    pdf_inv = documento_tabla_pdf(
        "inventario", "Inventario", ENC_INV, filas_inv, identidad=IDENTIDAD,
        glosa=[("Insumos", "110"), ("Bajo mínimo", "3"), ("No aptos", "1"), ("Valorización", "$1.265.500")],
        orientacion=None,
    )
    (OUT / "inventario.pdf").write_bytes(pdf_inv.body)
    pdf_a_png(pdf_inv.body, "inventario")
    xlsx_inv = planilla_xlsx(
        "inventario", ENC_INV, filas_inv, hoja="Inventario", titulo="Inventario",
        identidad=IDENTIDAD, glosa=[("Insumos", "110")],
    )
    (OUT / "inventario.xlsx").write_bytes(xlsx_inv.body)

    # 2) Movimientos 16 columnas
    filas_mov = [
        [1, "24-12-2026", "09:15", "Café Árabe", "Bodega", "Compra recibida", 25, "kg", 25, "", "", "Guía 12", "Ana", "", "L1", 4200],
        [2, "24-12-2026", "10:00", "Champiñón", "Cocina", "Traslado", 2, "kg", 8, "Bodega", "Cocina", "Nota cocina", "Luis", "T1", "L2", 1800],
        [3, "24-12-2026", "11:30", "Aliños", "Cocina", "Venta", -0.2, "kg", 1.5, "", "", "Receta Acompañamiento", "POS", "", "L3", 900],
    ]
    pdf_mov = documento_tabla_pdf(
        "movimientos", "Movimientos", ENC_MOV, filas_mov, identidad=IDENTIDAD,
        periodo="2026-12-01 a 2026-12-24", glosa=[("Movimientos", "3")], orientacion=None,
    )
    (OUT / "movimientos.pdf").write_bytes(pdf_mov.body)
    pdf_a_png(pdf_mov.body, "movimientos")

    # 3) Kardex vacío + lleno (9 cols → landscape automático)
    pdf_k = documento_tabla_pdf(
        "kardex_vacio", "Kardex · Champiñón", ENC_KARDEX, [],
        identidad=IDENTIDAD, periodo="2026-11-24 a 2026-12-24",
        glosa=[("Insumo", "Champiñón"), ("Unidad", "kg"), ("Saldo inicial", "0"), ("Saldo final", "0")],
        mensaje_vacio="Sin movimientos registrados en el período consultado",
    )
    (OUT / "kardex_vacio.pdf").write_bytes(pdf_k.body)
    pngs = pdf_a_png(pdf_k.body, "kardex_vacio")
    if pngs:
        (OUT / "kardex_vacio.png").write_bytes(pngs[0].read_bytes())

    xlsx_k = planilla_xlsx(
        "kardex", ENC_KARDEX, [], hoja="Kardex", titulo="Kardex · Champiñón",
        identidad=IDENTIDAD, periodo="2026-11-24 a 2026-12-24",
        glosa=[("Insumo", "Champiñón"), ("Saldo inicial", "0")],
        mensaje_vacio="Sin movimientos registrados en el período consultado",
        totales=False,
    )
    (OUT / "kardex.xlsx").write_bytes(xlsx_k.body)

    filas_k = [
        ["24-12-2026", "09:00", "Compra / entrada", 5, 5, "Bodega", "R1", "Guía", "Ana"],
        ["24-12-2026", "12:00", "Venta / receta", -1, 4, "Cocina", "S1", "Café Árabe", "POS"],
    ]
    pdf_k2 = documento_tabla_pdf(
        "kardex", "Kardex · Café Árabe", ENC_KARDEX, filas_k, identidad=IDENTIDAD,
        periodo="2026-12-01 a 2026-12-24",
        glosa=[("Insumo", "Café Árabe"), ("Saldo inicial", "0"), ("Saldo final", "4")],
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

    # Corte X Excel: Cantidad de ventas NO debe ser moneda
    from servicio.cafeteria.exportaciones import exportar_corte
    xlsx_corte = exportar_corte(datos_corte, "xlsx", identidad=IDENTIDAD)
    (OUT / "corte_x.xlsx").write_bytes(xlsx_corte.body)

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

    # LibreOffice si está disponible
    soffice = None
    for cand in ("soffice", "libreoffice"):
        if subprocess.run(["which", cand], capture_output=True).returncode == 0:
            soffice = cand
            break
    if soffice:
        tmp = OUT / "_xlsx_pdf"
        tmp.mkdir(exist_ok=True)
        for nombre in ("inventario", "kardex", "corte_x"):
            xlsx = OUT / f"{nombre}.xlsx"
            if not xlsx.exists():
                continue
            subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(tmp), str(xlsx)],
                check=False, capture_output=True,
            )
            src = tmp / f"{nombre}.pdf"
            if src.exists():
                dest = OUT / f"{nombre}_xlsx.pdf"
                dest.write_bytes(src.read_bytes())
                pdf_a_png(dest.read_bytes(), f"{nombre}_xlsx")
        print("LibreOffice: conversiones xlsx→pdf/png OK")
    else:
        for nombre in ("inventario", "kardex", "corte_x"):
            path = OUT / f"{nombre}.xlsx"
            if not path.exists():
                continue
            wb = load_workbook(io.BytesIO(path.read_bytes()))
            ws = wb.active
            meta = OUT / f"{nombre}_xlsx_meta.txt"
            meta.write_text(
                f"hoja={ws.title}\nimages={len(ws._images)}\nfreeze={ws.freeze_panes}\n"
                f"filter={ws.auto_filter.ref}\nfitToWidth={ws.page_setup.fitToWidth}\n",
                encoding="utf-8",
            )
        print("LibreOffice no disponible: metadatos openpyxl escritos")

    # 7) Vouchers nuevos: recepción, OC, guía/factura crédito
    recepcion = {
        "recepcion_id": "REC-DEMO",
        "creado_en": "2026-12-24T10:15:00-03:00",
        "proveedor": "Distribuidora Norte SpA",
        "proveedor_rut": "76.000.009-7",
        "guia_o_documento": "G-4521",
        "orden_id": "OC-DEMO",
        "responsable": "Ana Bodega",
        "lineas": [
            {
                "insumo": "Café Árabe", "pedido": 10, "recibido": 10, "rechazado": 0,
                "lote": "L-24", "vencimiento": "2027-06-01", "destino": "Bodega",
                "costo_unitario_clp": 4200, "subtotal_clp": 42000,
            },
            {
                "insumo": "Champiñón", "pedido": 5, "recibido": 4, "rechazado": 1,
                "motivo": "golpeado", "lote": "L-25", "vencimiento": "2027-01-15",
                "destino": "Cocina", "costo_unitario_clp": 1800, "subtotal_clp": 7200,
            },
        ],
        "total_clp": 49200,
    }
    pdf_rec = pdf_recepcion(recepcion, identidad=IDENTIDAD, con_costos=True)
    (OUT / "recepcion.pdf").write_bytes(pdf_rec.body)
    pdf_a_png(pdf_rec.body, "recepcion")

    orden = {
        "orden_id": "OC-DEMO", "estado": "aprobada",
        "creada_en": "2026-12-20T09:00:00-03:00",
        "proveedor": "Distribuidora Norte SpA", "proveedor_rut": "76.000.009-7",
        "contacto": "+56 9 1111 2222", "sucursal_nombre": "Salón Centro",
        "localidad": "Chillán", "creado_por": "Luis", "aprobado_por": "Gerencia",
        "lineas": [
            {"insumo": "Café Árabe", "cantidad": 10, "unidad": "kg",
             "precio_estimado_clp": 4200, "subtotal_clp": 42000},
            {"insumo": "Aliños", "cantidad": 5, "unidad": "kg",
             "precio_estimado_clp": 900, "subtotal_clp": 4500},
        ],
        "total_estimado_clp": 46500,
    }
    pdf_oc = pdf_orden_compra(orden, identidad=IDENTIDAD)
    (OUT / "orden_compra.pdf").write_bytes(pdf_oc.body)
    pdf_a_png(pdf_oc.body, "orden_compra")

    guia = {
        "folio": "SIM-G-1", "emitida_en": "24/12/2026 12:00 CLT",
        "emisor": {"razon_social": "Cafetería Fadwa SpA", "rut": "76.123.456-7"},
        "receptor": {"razon_social": "Empresa Cliente SpA", "rut": "76.111.111-1"},
        "sucursal_nombre": "Salón Centro", "localidad": "Chillán",
        "lineas": [
            {"producto": "Espresso", "cantidad": 10, "precio_unitario_clp": 2200, "subtotal_clp": 22000},
            {"producto": "Pie de limón", "cantidad": 4, "precio_unitario_clp": 3300, "subtotal_clp": 13200},
        ],
        "total_clp": 35200,
        "leyenda": "DOCUMENTO SIMULADO: sin validez tributaria (emisión real pendiente). No es un documento del SII.",
    }
    pdf_g = pdf_credito_guia(guia, identidad=IDENTIDAD)
    (OUT / "guia_credito.pdf").write_bytes(pdf_g.body)
    pdf_a_png(pdf_g.body, "guia_credito")

    fac = {
        "folio": "SIM-FM-202612", "periodo": "2026-12", "estado": "emitida",
        "emisor": guia["emisor"], "receptor": guia["receptor"],
        "sucursal_nombre": "Salón Centro", "localidad": "Chillán",
        "guias": [{"guia_id": "G1", "folio": "SIM-G-1", "monto_clp": 35200}],
        "total_clp": 35200, "abonado_clp": 0, "saldo_clp": 35200,
        "vence_en": "2027-01-23", "cobranza": "pendiente",
        "leyenda": guia["leyenda"],
    }
    pdf_f = pdf_credito_factura(fac, identidad=IDENTIDAD)
    (OUT / "factura_credito.pdf").write_bytes(pdf_f.body)
    pdf_a_png(pdf_f.body, "factura_credito")

    print("Artefactos en", OUT)
    for p in sorted(OUT.iterdir()):
        if p.is_file():
            print(f"  {p.name:40s} {p.stat().st_size:8d} B")


if __name__ == "__main__":
    main()
