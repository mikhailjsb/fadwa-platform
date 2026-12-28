"""API de carga masiva CSV en Bodega: plantillas e importación (stock, proveedores, recetas)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..rutas import comun
from .importador_bodega import (
    TIPOS, ImportacionInvalida, importar, plantilla_csv,
)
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


@router.post("/importar-csv/{tipo}")
async def importar_csv(
    tipo: str,
    request: Request,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """JSON `{csv_texto, dry_run, sucursal_id}` o multipart (`archivo` + `sucursal_id` + `dry_run`)."""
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
            raise HTTPException(status_code=400, detail="envía el archivo CSV en el campo archivo")
        bruto = await archivo.read()
        if len(bruto) > 1_048_576:
            raise HTTPException(status_code=400, detail="el archivo supera 1 MB")
        try:
            texto = bruto.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise HTTPException(status_code=400, detail="el archivo no es UTF-8") from error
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
        raise HTTPException(status_code=400, detail="el CSV está vacío")

    with _nucleo(sesion, conexion) as (n, actor, empresa):
        try:
            return importar(
                n, actor, conexion, empresa, suc, tipo, texto, dry_run=aplicar_dry,
            )
        except ImportacionInvalida as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
