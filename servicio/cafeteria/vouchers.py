"""Construcción de PDFs corporativos a partir de detalles de dominio."""
from __future__ import annotations

from .documentos_pdf import (
    IdentidadDocumento,
    documento_voucher_pdf,
    formato_pesos,
    formatear_fecha_hora_clt,
    normalizar_rut,
)


def _meta_proveedor(detalle: dict) -> list[tuple[str, str]]:
    rut = normalizar_rut(detalle.get("proveedor_rut"))
    proveedor = detalle.get("proveedor") or "—"
    if rut:
        proveedor = f"{proveedor} · RUT {rut}"
    return [("Proveedor", proveedor)]


def pdf_recepcion(detalle: dict, *, identidad: IdentidadDocumento | None, con_costos: bool = True):
    meta = [
        ("N.º recepción", detalle.get("recepcion_id") or "—"),
        ("Fecha / hora", formatear_fecha_hora_clt(detalle.get("creado_en") or detalle.get("fecha_recepcion"))),
        *_meta_proveedor(detalle),
        ("Guía / factura", detalle.get("guia_o_documento") or "—"),
        ("Orden de compra", detalle.get("orden_id") or "—"),
        ("Recibido por", detalle.get("responsable") or "—"),
    ]
    encabezado = ["Insumo", "Pedido", "Recibido", "Rechazado", "Lote", "Vence", "Destino"]
    if con_costos:
        encabezado += ["Costo unit.", "Subtotal"]
    filas = []
    for l in detalle.get("lineas") or []:
        motivo = l.get("motivo") or ""
        rech = l.get("rechazado")
        rech_txt = f"{rech}" + (f" ({motivo})" if motivo and rech else "")
        fila = [
            l.get("insumo") or l.get("insumo_id"),
            l.get("pedido"), l.get("recibido"), rech_txt or "—",
            l.get("lote") or "—", l.get("vencimiento") or "—", l.get("destino") or "—",
        ]
        if con_costos:
            # Enteros crudos: el motor PDF formatea con $ vía encabezados de moneda.
            fila += [l.get("costo_unitario_clp"), l.get("subtotal_clp")]
        filas.append(fila)
    totales = []
    if con_costos and detalle.get("total_clp") is not None:
        totales.append(("Total", formato_pesos(detalle["total_clp"])))
    return documento_voucher_pdf(
        f"recepcion_{detalle.get('recepcion_id') or 'doc'}",
        "Comprobante de recepción de compra",
        identidad=identidad, meta=meta, encabezado=encabezado, filas=filas,
        totales=totales or None,
        firmas=("Quien recibe", "Quien entrega"),
        leyenda="Documento interno de recepción. La factura del proveedor no acredita por sí sola la recepción.",
        orientacion="landscape" if con_costos else None,
    )


def pdf_orden_compra(detalle: dict, *, identidad: IdentidadDocumento | None):
    rut = normalizar_rut(detalle.get("proveedor_rut"))
    proveedor = detalle.get("proveedor") or "—"
    if rut:
        proveedor = f"{proveedor} · RUT {rut}"
    meta = [
        ("N.º orden", detalle.get("orden_id") or "—"),
        ("Fecha emisión", formatear_fecha_hora_clt(detalle.get("creada_en"))),
        ("Estado", detalle.get("estado") or "—"),
        ("Proveedor", proveedor),
        ("Contacto", detalle.get("contacto") or "—"),
        ("Entrega en", " · ".join(filter(None, [detalle.get("sucursal_nombre"), detalle.get("localidad")])) or "—"),
        ("Creada por", detalle.get("creado_por") or "—"),
        ("Aprobada por", detalle.get("aprobado_por") or "—"),
    ]
    encabezado = ["Insumo", "Cantidad", "Unidad", "Precio estimado", "Subtotal"]
    filas = [[
        l.get("insumo"), l.get("cantidad"), l.get("unidad"),
        l.get("precio_estimado_clp"), l.get("subtotal_clp"),
    ] for l in detalle.get("lineas") or []]
    totales = []
    if detalle.get("total_estimado_clp") is not None:
        totales.append(("Total estimado", formato_pesos(detalle["total_estimado_clp"])))
    notas = []
    if detalle.get("motivo_cancelacion"):
        notas.append(f"Cancelación: {detalle['motivo_cancelacion']}")
    return documento_voucher_pdf(
        f"orden_{detalle.get('orden_id') or 'doc'}",
        "Orden de compra a proveedor",
        identidad=identidad, meta=meta, encabezado=encabezado, filas=filas,
        totales=totales or None, notas=notas or None,
        firmas=("Solicita", "Aprueba"),
    )


def pdf_baja(detalle: dict, *, identidad: IdentidadDocumento | None):
    tipo = {"vencido": "Vencido / bloqueado", "danado": "Dañado / merma"}.get(
        detalle.get("tipo"), detalle.get("tipo") or "Merma"
    )
    meta = [
        ("N.º vale", detalle.get("baja_id") or "—"),
        ("Tipo", tipo),
        ("Fecha / hora", formatear_fecha_hora_clt(detalle.get("creado_en"))),
        ("Insumo", detalle.get("insumo") or "—"),
        ("Cantidad", f"{detalle.get('cantidad')} {detalle.get('unidad') or ''}".strip()),
        ("Ubicación", detalle.get("ubicacion") or "—"),
        ("Motivo", detalle.get("motivo") or "—"),
        ("Responsable", detalle.get("responsable") or "—"),
    ]
    return documento_voucher_pdf(
        f"vale_baja_{detalle.get('baja_id') or 'doc'}",
        "Vale de merma / baja de inventario",
        identidad=identidad, meta=meta,
        firmas=("Responsable",),
    )


def pdf_traslado(detalle: dict, *, identidad: IdentidadDocumento | None):
    meta = [
        ("N.º vale", detalle.get("traslado_id") or "—"),
        ("Tipo", "Traslado bodega → cocina" + (" (corrección)" if detalle.get("excepcional") else "")),
        ("Fecha / hora", formatear_fecha_hora_clt(detalle.get("creado_en"))),
        ("Insumo", detalle.get("insumo") or "—"),
        ("Cantidad", f"{detalle.get('cantidad')} {detalle.get('unidad') or ''}".strip()),
        ("Origen", detalle.get("origen") or "—"),
        ("Destino", detalle.get("destino") or "—"),
        ("Nota", detalle.get("nota") or "—"),
        ("Responsable", detalle.get("responsable") or "—"),
    ]
    return documento_voucher_pdf(
        f"vale_traslado_{detalle.get('traslado_id') or 'doc'}",
        "Vale de traslado de inventario",
        identidad=identidad, meta=meta,
        firmas=("Responsable",),
    )


def pdf_credito_guia(doc: dict, *, identidad: IdentidadDocumento | None):
    emisor = doc.get("emisor") or {}
    receptor = doc.get("receptor") or {}
    emisor_txt = emisor.get("razon_social") or "—"
    if emisor.get("rut"):
        emisor_txt = f"{emisor_txt} · RUT {emisor['rut']}"
    receptor_txt = receptor.get("razon_social") or "—"
    if receptor.get("rut"):
        receptor_txt = f"{receptor_txt} · RUT {receptor['rut']}"
    local = " · ".join(filter(None, [doc.get("sucursal_nombre"), doc.get("localidad")])) or "—"
    meta = [
        ("Folio", str(doc.get("folio") or "—")),
        ("Emitida", doc.get("emitida_en") or "—"),
        ("Emisor", emisor_txt),
        ("Receptor", receptor_txt),
        ("Sucursal / Local", local),
    ]
    encabezado = ["Producto", "Cantidad", "Precio unitario", "Subtotal"]
    filas = [[
        l.get("producto") or l.get("nombre") or l.get("producto_id") or "—",
        l.get("cantidad"),
        l.get("precio_unitario_clp"),
        l.get("subtotal_clp"),
    ] for l in doc.get("lineas") or []]
    return documento_voucher_pdf(
        f"guia_credito_{doc.get('folio') or 'doc'}",
        "Guía de despacho (simulada)",
        identidad=identidad, meta=meta, encabezado=encabezado, filas=filas,
        totales=[("Total", formato_pesos(doc.get("total_clp")))],
        leyenda=doc.get("leyenda") or "Documento simulado — sin validez tributaria SII",
    )


def pdf_credito_factura(doc: dict, *, identidad: IdentidadDocumento | None):
    emisor = doc.get("emisor") or {}
    receptor = doc.get("receptor") or {}
    emisor_txt = emisor.get("razon_social") or "—"
    if emisor.get("rut"):
        emisor_txt = f"{emisor_txt} · RUT {emisor['rut']}"
    receptor_txt = receptor.get("razon_social") or "—"
    if receptor.get("rut"):
        receptor_txt = f"{receptor_txt} · RUT {receptor['rut']}"
    local = " · ".join(filter(None, [doc.get("sucursal_nombre"), doc.get("localidad")])) or "—"
    meta = [
        ("Folio", str(doc.get("folio") or "—")),
        ("Período", str(doc.get("periodo") or "—")),
        ("Estado", str(doc.get("estado") or "—")),
        ("Emisor", emisor_txt),
        ("Receptor", receptor_txt),
        ("Sucursal / Local", local),
        ("Vence", str(doc.get("vence_en") or "—")),
        ("Cobranza", str(doc.get("cobranza") or "—")),
    ]
    encabezado = ["Folio guía", "Monto"]
    filas = []
    for g in doc.get("guias") or []:
        folio_guia = (g.get("folio") or "").strip()
        # Con folio visible no se expone el id interno (p. ej. GUI-…).
        etiqueta = folio_guia or "—"
        filas.append([etiqueta, g.get("monto_clp")])
    totales = [
        ("Total", formato_pesos(doc.get("total_clp") or doc.get("monto_clp"))),
        ("Abonado", formato_pesos(doc.get("abonado_clp"))),
        ("Saldo", formato_pesos(doc.get("saldo_clp"))),
    ]
    return documento_voucher_pdf(
        f"factura_credito_{doc.get('folio') or 'doc'}",
        "Factura mensual de crédito empresarial (simulada)",
        identidad=identidad, meta=meta, encabezado=encabezado, filas=filas,
        totales=totales,
        leyenda=doc.get("leyenda") or "Documento simulado — sin validez tributaria SII",
    )
