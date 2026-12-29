"""API de carga de datos en Bodega: plantillas CSV/XLSX, importación, OCR de documentos."""
from __future__ import annotations

from starlette.concurrency import run_in_threadpool
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..core.permisos import Denegado
from ..rutas import comun
from .importador_bodega import (
    TIPOS, ImportacionInvalida, catalogo_carga, contenido_a_csv_texto,
    importar, plantilla_csv, plantilla_xlsx,
)
from .ocr_documentos_bodega import OcrBodegaError, confirmar_documento, reconocer_documento
from .rutas import _nucleo

router = APIRouter(prefix="/bodega")


class ImportarCsvIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csv_texto: str = Field(min_length=1, max_length=1_048_576)
    dry_run: bool = True
    sucursal_id: str = Field(min_length=1, max_length=64)


def _tipo_o_404(tipo: str) -> str:
    if tipo not in TIPOS:
        raise HTTPException(status_code=404, detail="tipo no válido")
    return tipo


def _http_ocr(error: OcrBodegaError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=str(error))


@router.get("/plantilla-csv/{tipo}")
def descargar_plantilla(
    tipo: str,
    sucursal_id: str = Query(..., min_length=1, max_length=64),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> Response:
    tipo = _tipo_o_404(tipo)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        try:
            contenido = plantilla_csv(conexion, actor, empresa, sucursal_id, tipo)
        except ImportacionInvalida as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
    nombre = f"fadwa-plantilla-{tipo}.csv"
    return Response(
        content=contenido,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get("/plantilla-xlsx/{tipo}")
def descargar_plantilla_xlsx(
    tipo: str,
    sucursal_id: str = Query(..., min_length=1, max_length=64),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> Response:
    tipo = _tipo_o_404(tipo)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        try:
            contenido = plantilla_xlsx(conexion, actor, empresa, sucursal_id, tipo)
        except ImportacionInvalida as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
    nombre = f"fadwa-plantilla-{tipo}.xlsx"
    return Response(
        content=contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.get("/catalogo-carga")
def catalogo_para_carga(
    sucursal_id: str = Query(..., min_length=1, max_length=64),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return catalogo_carga(conexion, actor, empresa, sucursal_id)


@router.post("/importar-csv/{tipo}")
async def importar_csv(
    tipo: str,
    request: Request,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """JSON `{csv_texto, dry_run, sucursal_id}` o multipart (`.csv` / `.xlsx` + `sucursal_id` + `dry_run`)."""
    tipo = _tipo_o_404(tipo)
    ctype = (request.headers.get("content-type") or "").lower()
    texto: str | None = None
    aplicar_dry = True
    suc: str | None = None

    if "multipart/form-data" in ctype:
        form = await request.form()
        suc = (form.get("sucursal_id") or "").strip() or None
        dry_raw = form.get("dry_run")
        if dry_raw is not None:
            aplicar_dry = str(dry_raw).strip().lower() in ("1", "true", "si", "sí", "yes")
        archivo = form.get("archivo")
        if archivo is None or not hasattr(archivo, "read"):
            raise HTTPException(status_code=400, detail="envía el archivo CSV o Excel en el campo archivo")
        bruto = await archivo.read(1_048_577)   # nunca más de 1 MB + 1 en memoria
        if len(bruto) > 1_048_576:
            raise HTTPException(status_code=400, detail="el archivo supera 1 MB")
        nombre = getattr(archivo, "filename", None)
        try:
            texto = await run_in_threadpool(contenido_a_csv_texto, bruto, nombre)   # no bloquea el servidor mientras se lee el archivo
        except ImportacionInvalida as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
    else:
        try:
            payload = await request.json()
        except Exception as error:
            raise HTTPException(status_code=400, detail="envía csv_texto o un archivo") from error
        try:
            cuerpo = ImportarCsvIn.model_validate(payload)
        except ValidationError as error:
            raise HTTPException(status_code=422, detail=error.errors()) from error
        texto = cuerpo.csv_texto
        aplicar_dry = cuerpo.dry_run
        suc = cuerpo.sucursal_id

    if not suc:
        raise HTTPException(status_code=400, detail="falta sucursal_id")
    if not texto or not str(texto).strip():
        raise HTTPException(status_code=400, detail="el archivo está vacío")

    with _nucleo(sesion, conexion) as (n, actor, empresa):
        try:
            return importar(
                n, actor, conexion, empresa, suc, tipo, texto, dry_run=aplicar_dry,
            )
        except ImportacionInvalida as error:
            raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/reconocer-documento")
async def reconocer_doc(
    archivo: UploadFile = File(...),
    sucursal_id: str = Form(...),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    suc = (sucursal_id or "").strip()
    if not suc:
        raise HTTPException(status_code=400, detail="falta sucursal_id")
    bruto = await archivo.read(8 * 1024 * 1024 + 1)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        try:
            return reconocer_documento(
                n, actor, conexion, empresa, suc, bruto,
                archivo.content_type, archivo.filename,
            )
        except OcrBodegaError as error:
            raise _http_ocr(error) from error
        except Denegado as error:
            raise HTTPException(status_code=403, detail=str(error)) from error


@router.post("/confirmar-documento")
async def confirmar_doc(
    request: Request,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    try:
        cuerpo = await request.json()
    except Exception as error:
        raise HTTPException(status_code=400, detail="envía el JSON revisado del documento") from error
    if not isinstance(cuerpo, dict):
        raise HTTPException(status_code=400, detail="cuerpo inválido")
    suc = str(cuerpo.get("sucursal_id") or "").strip()
    if not suc:
        raise HTTPException(status_code=400, detail="falta sucursal_id")
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        try:
            return confirmar_documento(n, actor, conexion, empresa, suc, cuerpo)
        except OcrBodegaError as error:
            raise _http_ocr(error) from error
        except Denegado as error:
            raise HTTPException(status_code=403, detail=str(error)) from error
