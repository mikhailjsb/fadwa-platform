"""Rutas de lista de compra consolidada y «dónde comprar» (radar de abastecimiento).

Prefijo `/cafeteria/mercado`. Complementa `rutas_inteligencia_mercado` sin tocar
el matching de Matriz. Textos visibles sin códigos internos.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from ..rutas import comun
from .donde_comprar import DondeComprar
from .inteligencia_abastecimiento import InteligenciaAbastecimiento
from .rutas import _nucleo

router = APIRouter(prefix="/cafeteria/mercado")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LineaOrdenPrep(_Estricto):
    insumo_id: str = Field(min_length=1, max_length=80)
    cantidad: float = Field(gt=0, le=1_000_000)
    precio_unitario_clp: float | None = Field(default=None, ge=0, le=100_000_000)


class PrepararOrdenCompra(_Estricto):
    proveedor_id: str = Field(min_length=1, max_length=80)
    lineas: list[LineaOrdenPrep] = Field(min_length=1, max_length=200)


class PrepararOrdenesLote(_Estricto):
    dias_cobertura: StrictInt = Field(default=7, ge=1, le=30)


class ConteoRapidoBody(_Estricto):
    insumo_id: str = Field(min_length=1, max_length=80)
    cantidad: float = Field(ge=0, le=1_000_000)


class LineaComprada(_Estricto):
    insumo_id: str = Field(min_length=1, max_length=80)
    cantidad: float = Field(gt=0, le=1_000_000)
    precio_unitario_clp: float | None = Field(default=None, ge=0, le=100_000_000)


class IngresarCompradosBody(_Estricto):
    proveedor_id: str | None = Field(default=None, max_length=80)
    lineas: list[LineaComprada] = Field(min_length=1, max_length=200)


@router.get("/radar/abastecimiento/lista-compra")
def radar_lista_compra(
    sucursal_id: str = Query(min_length=1, max_length=80),
    dias_cobertura: StrictInt = Query(default=7, ge=1, le=30),
    incluir_osm: StrictBool = Query(default=False),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Lista de compra consolidada con paradas, checklist y ruta Google Maps."""
    with _nucleo(sesion, conexion, InteligenciaAbastecimiento) as (ia, actor, empresa):
        return ia.lista_compra_consolidada(
            actor, empresa, sucursal_id,
            dias_cobertura=dias_cobertura,
            incluir_osm=bool(incluir_osm),
        )


@router.post("/radar/abastecimiento/conteo-rapido")
def radar_conteo_rapido(
    sucursal_id: str = Query(min_length=1, max_length=80),
    datos: ConteoRapidoBody = ...,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
    idempotency_key: str | None = Header(default=None),
) -> dict:
    """Ingreso rápido de stock desde el panel (resuelve «Sin conteo»)."""
    with _nucleo(sesion, conexion, InteligenciaAbastecimiento) as (ia, actor, empresa):
        return ia.conteo_rapido(
            actor, empresa, sucursal_id,
            insumo_id=datos.insumo_id, cantidad=datos.cantidad, clave=idempotency_key,
        )


@router.post("/radar/abastecimiento/ingresar-comprados")
def radar_ingresar_comprados(
    sucursal_id: str = Query(min_length=1, max_length=80),
    datos: IngresarCompradosBody = ...,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
    idempotency_key: str | None = Header(default=None),
) -> dict:
    """Marca ítems del checklist como comprados e ingresa a bodega."""
    with _nucleo(sesion, conexion, InteligenciaAbastecimiento) as (ia, actor, empresa):
        return ia.ingresar_comprados(
            actor, empresa, sucursal_id,
            proveedor_id=datos.proveedor_id,
            lineas=[ln.model_dump() for ln in datos.lineas],
            clave=idempotency_key,
        )


@router.get("/radar/abastecimiento/donde-comprar")
def radar_donde_comprar(
    sucursal_id: str = Query(min_length=1, max_length=80),
    q: str = Query(min_length=1, max_length=200),
    incluir_osm: StrictBool = Query(default=True),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Dónde comprar / encontrar un insumo (3 niveles). OSM bajo demanda con caché."""
    with _nucleo(sesion, conexion, DondeComprar) as (dc, actor, empresa):
        return dc.buscar(
            actor, empresa, sucursal_id,
            q=q, incluir_osm=bool(incluir_osm),
        )


@router.post("/radar/abastecimiento/preparar-ordenes-lote")
def radar_preparar_ordenes_lote(
    sucursal_id: str = Query(min_length=1, max_length=80),
    datos: PrepararOrdenesLote = PrepararOrdenesLote(),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
    idempotency_key: str | None = Header(default=None),
) -> dict:
    """Borradores de OC agrupados por proveedor. Tope diario seguro; no envía sola."""
    with _nucleo(sesion, conexion, InteligenciaAbastecimiento) as (ia, actor, empresa):
        return ia.preparar_ordenes_lote(
            actor, empresa, sucursal_id,
            clave=idempotency_key,
            dias_cobertura=datos.dias_cobertura,
        )
