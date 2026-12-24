"""API del inventario por ubicación (INV, ADR-0015), prefijo `/cafeteria/inventario`.

Los costos y valores solo se entregan a administración, finanzas y gerencia.
"""
from __future__ import annotations

import csv
import io
from datetime import timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr

from ..rutas import comun
from . import lectura_documentos as lectura
from . import lotes
from .documentos_pdf import cargar_identidad, formato_pesos
from .exportaciones import respuesta_tabla
from .rutas import _nucleo
from .rutas_abastecimiento import BOM, FIN_LINEA, _celda, _dia, _ve_costos
from .ubicaciones import MOTIVOS_MERMA, Inventario

router = APIRouter(prefix="/cafeteria/inventario")
TOPE = Decimal(100_000_000)


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Traslado(_Estricto):
    insumo_id: str = Field(min_length=1, max_length=80)
    cantidad: Decimal = Field(gt=0, le=TOPE)
    origen_id: str | None = Field(default=None, max_length=80)
    destino_id: str | None = Field(default=None, max_length=80)
    en_envases: StrictBool = False
    nota: str | None = Field(default=None, max_length=300)
    excepcional: StrictBool = False


class Motivo(_Estricto):
    motivo: str = Field(min_length=1, max_length=300)


class BajaInsumo(_Estricto):
    ubicacion_id: str = Field(min_length=1, max_length=80)
    insumo_id: str = Field(min_length=1, max_length=80)
    cantidad: Decimal = Field(gt=0, le=TOPE)
    # vencido|danado (persistidos) o motivo rápido de UI: vencimiento|rotura|preparacion|cortesia
    tipo: str = Field(pattern="^(vencido|danado|vencimiento|rotura|preparacion|cortesia)$")
    motivo: str = Field(min_length=1, max_length=300)


class Produccion(_Estricto):
    producto_id: StrictStr = Field(min_length=1, max_length=80)
    cantidad: Decimal = Field(gt=0, le=TOPE)
    ubicacion_id: str | None = Field(default=None, max_length=80)


class Guardado(_Estricto):
    guardado: StrictBool


def _sin_costos(filas: list[dict], *campos: str) -> None:
    for f in filas:
        for campo in campos:
            f.pop(campo, None)


def _inventario(a: Inventario, actor, empresa, sucursal_id) -> dict:
    r = a.inventario(actor, empresa, sucursal_id)
    if not _ve_costos(actor, empresa):
        r.pop("valor")
        for p in r["productos"]:
            _sin_costos([p, *p["ubicaciones"]], "precio_clp", "valor_clp")
    return r


def _movimientos(a: Inventario, actor, empresa, sucursal_id, desde, hasta, **filtros) -> list[dict]:
    fin = _dia(hasta) if hasta else lotes.hoy()
    filas = a.movimientos(actor, empresa, sucursal_id, _dia(desde) if desde else fin - timedelta(days=30), fin, **filtros)
    if not _ve_costos(actor, empresa):
        _sin_costos(filas, "costo_unitario_clp")
    return filas


def _diferencias(a: Inventario, actor, empresa, sucursal_id, anio, mes) -> dict:
    r = a.diferencias(actor, empresa, sucursal_id, anio, mes)
    if not _ve_costos(actor, empresa):
        _sin_costos([r, *r["filas"]], "total_clp", "sin_precio", "valor_clp", "costo_gerencial_clp")
    return r


@router.get("/{sucursal_id}")
def inventario(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        return _inventario(a, actor, empresa, sucursal_id)


@router.get("/{sucursal_id}/movimientos")
def movimientos(sucursal_id: str, desde: str | None = Query(default=None), hasta: str | None = Query(default=None),
                ubicacion: str | None = Query(default=None), insumo: str | None = Query(default=None),
                tipo: str | None = Query(default=None), sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        return _movimientos(a, actor, empresa, sucursal_id, desde, hasta, ubicacion_id=ubicacion, insumo_id=insumo, tipo=tipo, limite=500)


@router.get("/{sucursal_id}/diferencias/{anio}/{mes}")
def diferencias(sucursal_id: str, anio: int, mes: int, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        return _diferencias(a, actor, empresa, sucursal_id, anio, mes)


@router.post("/{sucursal_id}/leer-conteo")
async def leer_conteo_foto(
    sucursal_id: str,
    archivo: UploadFile = File(...),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
):
    """Lee una foto/PDF de hoja de conteo y sugiere cantidades por insumo.

    No registra el conteo: solo prellena la pantalla para validar y guardar.
    """
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        actor.exigir("registrar_conteo", empresa, sucursal_id)
        a.inventario(actor, empresa, sucursal_id)  # valida sucursal en el ámbito
        insumos = lectura.catalogo_insumos(a.c, empresa)
        # Permisos y sucursal antes de cargar el archivo en memoria.
        tope = lectura.MAX_ARCHIVO
        contenido = await archivo.read(tope + 1)
        if len(contenido) > tope:
            raise HTTPException(status_code=413, detail="El archivo es demasiado grande (máximo 15 MB).")
        try:
            return lectura.leer_conteo(contenido, archivo.content_type, archivo.filename, insumos)
        except lectura.DocumentoIlegible as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        except lectura.LecturaVisionFallida as error:
            return JSONResponse(
                status_code=502,
                content={
                    "vision_disponible": True,
                    "aviso": str(error),
                    "error": str(error),
                    "filas": [],
                    "sin_coincidencia": [],
                    "alertas": [str(error)],
                },
            )


@router.post("/{sucursal_id}/traslados")
def trasladar(sucursal_id: str, datos: Traslado, idempotency_key: str | None = Header(default=None),
              sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        return a.trasladar(actor, empresa, sucursal_id, datos.insumo_id, datos.cantidad, origen_id=datos.origen_id,
                           destino_id=datos.destino_id, en_envases=datos.en_envases, nota=datos.nota,
                           excepcional=datos.excepcional, clave=clave)


@router.post("/traslados/{traslado_id}/anulacion")
def anular_traslado(traslado_id: str, datos: Motivo, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        return a.anular_traslado(actor, empresa, traslado_id, datos.motivo)


@router.post("/{sucursal_id}/bajas")
def dar_de_baja(sucursal_id: str, datos: BajaInsumo, idempotency_key: str | None = Header(default=None),
                sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    tipo = datos.tipo
    motivo = datos.motivo.strip()
    if tipo in MOTIVOS_MERMA:
        tipo_db, etiqueta = MOTIVOS_MERMA[tipo]
        if not motivo.lower().startswith(etiqueta.lower()):
            motivo = f"{etiqueta}: {motivo}"
        tipo = tipo_db
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        return a.dar_de_baja(actor, empresa, sucursal_id, datos.ubicacion_id, datos.insumo_id, datos.cantidad, tipo,
                             motivo, clave=clave)


@router.post("/{sucursal_id}/produccion")
def producir(sucursal_id: str, datos: Produccion, idempotency_key: str | None = Header(default=None),
             sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        return a.producir(actor, empresa, sucursal_id, datos.producto_id, datos.cantidad,
                          ubicacion_id=datos.ubicacion_id, clave=clave)


@router.get("/{sucursal_id}/kardex/{insumo_id}")
def kardex(sucursal_id: str, insumo_id: str, desde: str | None = Query(default=None),
           hasta: str | None = Query(default=None),
           formato: str = Query(default="json", pattern="^(json|csv|xlsx|pdf)$"),
           sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)):
    fin = _dia(hasta) if hasta else lotes.hoy()
    inicio = _dia(desde) if desde else fin - timedelta(days=30)
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        datos = a.kardex(actor, empresa, sucursal_id, insumo_id, inicio, fin)
        if not _ve_costos(actor, empresa):
            for m in datos["movimientos"]:
                m.pop("costo_unitario_clp", None)
        identidad = _identidad(conexion, empresa, sucursal_id, sesion, actor)
    if formato == "json":
        return datos
    costos = bool(datos["movimientos"]) and "costo_unitario_clp" in datos["movimientos"][0]
    encabezado = ["Fecha", "Hora", "Tipo", "Cantidad", "Saldo", "Ubicación", "Referencia", "Motivo", "Usuario"]
    if costos:
        encabezado.append("Costo unitario")
    usar_num = formato in ("xlsx", "pdf", "excel")
    filas = []
    for m in datos["movimientos"]:
        hora = m["creado_en"].astimezone(lotes.ZONA)
        cant = m["cantidad"] if usar_num else _num(m["cantidad"])
        saldo = m["saldo"] if usar_num else _num(m["saldo"])
        fila = [hora.strftime("%d-%m-%Y"), hora.strftime("%H:%M"), m["tipo"], cant, saldo,
                m["ubicacion"], m["referencia"], m["motivo"], m["usuario"]]
        if costos:
            costo = m.get("costo_unitario_clp")
            fila.append(costo if usar_num else _num(costo))
        filas.append(fila)
    periodo = f"{inicio.isoformat()} a {fin.isoformat()}"
    glosa = [
        ("Insumo", datos["nombre"]),
        ("Unidad", datos.get("unidad") or "—"),
        ("Saldo inicial", str(datos.get("saldo_inicial"))),
        ("Saldo final", str(datos.get("saldo_final_periodo"))),
    ]
    return respuesta_tabla(
        f"kardex_{insumo_id}_{inicio}_{fin}", encabezado, filas, formato,
        titulo=f"Kardex · {datos['nombre']}", hoja="Kardex",
        identidad=identidad, periodo=periodo, glosa=glosa, orientacion=None,
        mensaje_vacio="Sin movimientos registrados en el período consultado",
        totales=False,
    )


@router.post("/insumos/{insumo_id}/guardado")
def configurar_guardado(insumo_id: str, datos: Guardado, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        return a.configurar_guardado(actor, empresa, insumo_id, datos.guardado)


@router.get("/bajas/{baja_id}/pdf")
def baja_pdf(baja_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> Response:
    from .vouchers import pdf_baja
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        detalle = a.detalle_baja(actor, empresa, baja_id)
        identidad = _identidad(conexion, empresa, detalle.get("sucursal_id"), sesion, actor)
    return pdf_baja(detalle, identidad=identidad)


@router.get("/traslados/{traslado_id}/pdf")
def traslado_pdf(traslado_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> Response:
    from .vouchers import pdf_traslado
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        detalle = a.detalle_traslado(actor, empresa, traslado_id)
        identidad = _identidad(conexion, empresa, detalle.get("sucursal_id"), sesion, actor)
    return pdf_traslado(detalle, identidad=identidad)


def _identidad(conexion, empresa, sucursal_id, sesion, actor):
    try:
        return cargar_identidad(
            conexion, empresa, sucursal_id,
            usuario=getattr(sesion, "nombre", None) or actor.usuario_id,
        )
    except LookupError:
        return None


def _glosa_inventario(r: dict) -> list[tuple[str, str]]:
    productos = r.get("productos") or []
    bajo = 0
    no_aptos = 0
    for p in productos:
        na = Decimal(p.get("no_apto") or 0)
        if na > 0:
            no_aptos += 1
        minimo = p.get("minimo")
        if minimo is not None:
            disp = Decimal(p.get("saldo") or 0) - na
            if disp <= Decimal(minimo):
                bajo += 1
    valor = (r.get("valor") or {}).get("total_clp")
    return [
        ("Insumos", str(len(productos))),
        ("Bajo mínimo", str(bajo)),
        ("No aptos", str(no_aptos)),
        ("Valorización", formato_pesos(valor) if valor is not None else "—"),
    ]


# ---------------------------------------------------------------- planillas para Excel (INV §9)
NOMBRE_CAUSA = {"inventario_inicial": "Inventario inicial", "recepcion": "Compra recibida", "liberacion_cuarentena": "Cuarentena liberada",
                "traslado": "Traslado", "venta": "Venta", "entrega_virtual": "Entrega a cuenta virtual",
                "guia_emitida": "Guía de crédito", "merma": "Merma o baja", "ajuste": "Ajuste por conteo", "reclamo": "Reclamo",
                "correccion": "Corrección de lo recibido"}


def _num(v) -> str | None:
    return None if v is None else format(Decimal(v).normalize(), "f").replace(".", ",")


def _planilla(nombre: str, encabezado: list[str], filas: list[list]) -> Response:
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";", lineterminator=FIN_LINEA)
    w.writerow(encabezado)
    for f in filas:
        w.writerow([_celda(x) if isinstance(x, str) and not x.lstrip("-").replace(",", "").isdigit() else x for x in f])
    return Response(content=BOM + salida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}.csv"'})


def _filas_inventario(r: dict, *, nativo: bool = False) -> tuple[list[str], list[list]]:
    costos = "valor" in r
    nombres = [u["nombre"] for u in r["ubicaciones"]]
    encabezado = ["Código", "Producto", "Unidad", *nombres, "Total", "No apto (vencido o bloqueado)", "Mínimo", "Contenido del envase",
                  "Última recepción", "Próximo vencimiento"]
    if costos:
        encabezado += ["Último precio", *(f"Valor {n}" for n in nombres), "Valor total"]
    cast = (lambda v: v) if nativo else _num
    filas = []
    for p in r["productos"]:
        fila = [p["insumo_id"], p["nombre"], p["unidad"], *(cast(u["saldo"]) for u in p["ubicaciones"]), cast(p["saldo"]), cast(p["no_apto"]),
                cast(p["minimo"]), cast(p["contenido_envase"]), p["ultima_recepcion"], p["proximo_vencimiento"]]
        if costos:
            fila += [cast(p["precio_clp"]), *(cast(u["valor_clp"]) for u in p["ubicaciones"]), cast(p["valor_clp"])]
        filas.append(fila)
    return encabezado, filas


@router.get("/{sucursal_id}/reportes/inventario.csv")
def planilla_inventario(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> Response:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        r = _inventario(a, actor, empresa, sucursal_id)
    encabezado, filas = _filas_inventario(r)
    return _planilla(f"inventario_{lotes.hoy()}", encabezado, filas)


@router.get("/{sucursal_id}/reportes/inventario.xlsx")
def planilla_inventario_xlsx(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> Response:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        r = _inventario(a, actor, empresa, sucursal_id)
        identidad = _identidad(conexion, empresa, sucursal_id, sesion, actor)
    encabezado, filas = _filas_inventario(r, nativo=True)
    return respuesta_tabla(
        f"inventario_{lotes.hoy()}", encabezado, filas, "xlsx",
        titulo="Inventario", hoja="Inventario", identidad=identidad,
        glosa=_glosa_inventario(r), orientacion="landscape",
        mensaje_vacio="Sin insumos en el inventario de este local",
    )


@router.get("/{sucursal_id}/reportes/inventario.pdf")
def planilla_inventario_pdf(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> Response:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        r = _inventario(a, actor, empresa, sucursal_id)
        identidad = _identidad(conexion, empresa, sucursal_id, sesion, actor)
    encabezado, filas = _filas_inventario(r, nativo=True)
    return respuesta_tabla(
        f"inventario_{lotes.hoy()}", encabezado, filas, "pdf",
        titulo="Inventario", hoja="Inventario", identidad=identidad,
        glosa=_glosa_inventario(r), orientacion="landscape",
        mensaje_vacio="Sin insumos en el inventario de este local",
    )


def _filas_movimientos(filas: list[dict], *, nativo: bool = False) -> tuple[list[str], list[list]]:
    costos = bool(filas) and "costo_unitario_clp" in filas[0]
    cast = (lambda v: v) if nativo else _num
    cuerpo = []
    for m in reversed(filas):  # en orden de ocurrencia
        hora = m["creado_en"].astimezone(lotes.ZONA)
        cuerpo.append([m["id"], hora.strftime("%d-%m-%Y"), hora.strftime("%H:%M"), m["nombre"], m["ubicacion"],
                       NOMBRE_CAUSA.get(m["causa"], m["causa"]), cast(m["cantidad"]), m["unidad"], cast(m["saldo"]), m["origen"], m["destino"],
                       m["motivo"], m["usuario"], m["traslado_id"], m["lote_id"], *([cast(m["costo_unitario_clp"])] if costos else [])])
    encabezado = ["N°", "Fecha", "Hora", "Producto", "Ubicación", "Movimiento", "Cantidad", "Unidad",
                  "Saldo en la ubicación", "Origen", "Destino", "Motivo o documento", "Usuario", "Traslado", "Lote",
                  *(["Costo unitario"] if costos else [])]
    return encabezado, cuerpo


@router.get("/{sucursal_id}/reportes/movimientos.csv")
def planilla_movimientos(sucursal_id: str, desde: str | None = Query(default=None), hasta: str | None = Query(default=None),
                         ubicacion: str | None = Query(default=None), insumo: str | None = Query(default=None),
                         tipo: str | None = Query(default=None), sesion=Depends(comun.requerir_sesion),
                         conexion=Depends(comun.conexion)) -> Response:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        filas = _movimientos(a, actor, empresa, sucursal_id, desde, hasta, ubicacion_id=ubicacion, insumo_id=insumo, tipo=tipo, limite=50001)
    if len(filas) > 50000:
        raise HTTPException(status_code=422, detail="son demasiados movimientos: elige un período más corto")
    encabezado, cuerpo = _filas_movimientos(filas)
    return _planilla(f"movimientos_{tipo or 'todos'}", encabezado, cuerpo)


@router.get("/{sucursal_id}/reportes/movimientos.xlsx")
def planilla_movimientos_xlsx(sucursal_id: str, desde: str | None = Query(default=None), hasta: str | None = Query(default=None),
                              ubicacion: str | None = Query(default=None), insumo: str | None = Query(default=None),
                              tipo: str | None = Query(default=None), sesion=Depends(comun.requerir_sesion),
                              conexion=Depends(comun.conexion)) -> Response:
    fin = _dia(hasta) if hasta else lotes.hoy()
    inicio = _dia(desde) if desde else fin - timedelta(days=30)
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        filas = _movimientos(a, actor, empresa, sucursal_id, desde, hasta, ubicacion_id=ubicacion, insumo_id=insumo, tipo=tipo, limite=50001)
        identidad = _identidad(conexion, empresa, sucursal_id, sesion, actor)
    if len(filas) > 50000:
        raise HTTPException(status_code=422, detail="son demasiados movimientos: elige un período más corto")
    encabezado, cuerpo = _filas_movimientos(filas, nativo=True)
    return respuesta_tabla(
        f"movimientos_{tipo or 'todos'}", encabezado, cuerpo, "xlsx",
        titulo="Movimientos", hoja="Movimientos", identidad=identidad,
        periodo=f"{inicio.isoformat()} a {fin.isoformat()}",
        glosa=[("Movimientos", str(len(cuerpo))), ("Tipo", tipo or "todos")],
        orientacion="landscape",
        mensaje_vacio="Sin movimientos registrados en el período consultado",
    )


@router.get("/{sucursal_id}/reportes/movimientos.pdf")
def planilla_movimientos_pdf(sucursal_id: str, desde: str | None = Query(default=None), hasta: str | None = Query(default=None),
                             ubicacion: str | None = Query(default=None), insumo: str | None = Query(default=None),
                             tipo: str | None = Query(default=None), sesion=Depends(comun.requerir_sesion),
                             conexion=Depends(comun.conexion)) -> Response:
    fin = _dia(hasta) if hasta else lotes.hoy()
    inicio = _dia(desde) if desde else fin - timedelta(days=30)
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        filas = _movimientos(a, actor, empresa, sucursal_id, desde, hasta, ubicacion_id=ubicacion, insumo_id=insumo, tipo=tipo, limite=5001)
        identidad = _identidad(conexion, empresa, sucursal_id, sesion, actor)
    encabezado, cuerpo = _filas_movimientos(filas, nativo=True)
    return respuesta_tabla(
        f"movimientos_{tipo or 'todos'}", encabezado, cuerpo, "pdf",
        titulo="Movimientos", hoja="Movimientos", identidad=identidad,
        periodo=f"{inicio.isoformat()} a {fin.isoformat()}",
        glosa=[("Movimientos", str(len(cuerpo))), ("Tipo", tipo or "todos")],
        orientacion="landscape",
        mensaje_vacio="Sin movimientos registrados en el período consultado",
    )


@router.get("/{sucursal_id}/reportes/diferencias/{anio}/{mes}.csv")
def planilla_diferencias(sucursal_id: str, anio: int, mes: int, sesion=Depends(comun.requerir_sesion),
                         conexion=Depends(comun.conexion)) -> Response:
    with _nucleo(sesion, conexion, Inventario) as (a, actor, empresa):
        r = _diferencias(a, actor, empresa, sucursal_id, anio, mes)
    costos = "total_clp" in r
    estado = {"aprobado": "Ajuste autorizado", "rechazado": "No se ajustó", None: "Pendiente"}
    return _planilla(f"diferencias_{anio}_{mes:02d}", ["Fecha", "Producto", "Ubicación", "Sistema", "Contado", "Diferencia", "Unidad",
                     "Motivo del conteo", "Contó", "Estado", "Autorizó", "Motivo de la decisión", *(["Valor"] if costos else [])],
                     [[f["creado_en"].astimezone(lotes.ZONA).strftime("%d-%m-%Y"), f["nombre"], f["ubicacion"], _num(f["sistema"]),
                       _num(f["contado"]), _num(f["diferencia"]), f["unidad"], f["causa"], f["contado_por"], estado[f["decision"]],
                       f["autorizado_por"], f["motivo_autorizacion"], *([_num(f["valor_clp"])] if costos else [])] for f in r["filas"]])
