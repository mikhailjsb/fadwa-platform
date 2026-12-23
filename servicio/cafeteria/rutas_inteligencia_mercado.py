"""API de inteligencia de mercado y gobernanza (RF-076..080 y RF-085, SDD-14), prefijo `/cafeteria/mercado`."""
from __future__ import annotations

import base64
from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from .. import vision
from ..rutas import comun
from . import colector_mercado, descubrimiento_mercado, vigilancia_mercado
from .actividad_competencia import ActividadCompetencia
from .ciclo_comercial import CicloComercial
from .inteligencia_mercado import InteligenciaMercado
from .radar_comercial import RadarComercial
from .rutas import _nucleo
from .vistas_mercado import VistasMercado, informe_a_csv

router = APIRouter(prefix="/cafeteria/mercado")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DescubrimientoDatos(_Estricto):
    zona: str = Field(min_length=1, max_length=80)
    categoria: str = Field(min_length=1, max_length=80)
    limite: StrictInt = Field(default=50, ge=1, le=200)


class CompetidorNuevo(_Estricto):
    nombre: str = Field(min_length=1, max_length=120)
    categoria: str = Field(min_length=1, max_length=80)
    zona: str = Field(min_length=1, max_length=80)
    url_publica: str | None = Field(default=None, max_length=300)
    cuenta_profesional: str | None = Field(default=None, max_length=120)
    es_perfil_personal: StrictBool = False


class FuenteNueva(_Estricto):
    competidor_id: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=8, max_length=300)
    metodo: str = Field(pattern="^(api_oficial|manual|osintgram_experimental|web_publica)$")
    responsable: str = Field(min_length=1, max_length=120)
    licencia: str = Field(min_length=1, max_length=120)
    uso_comercial: StrictBool = True
    retencion_dias: StrictInt = Field(default=90, ge=1, le=3650)
    cuota_diaria_items: StrictInt = Field(default=100, ge=1, le=100_000)
    presupuesto_mensual_clp: StrictInt = Field(default=0, ge=0, le=100_000_000)
    campos_permitidos: list[str] = Field(default_factory=list, max_length=30)
    vigencia_hasta: date
    es_perfil_personal: StrictBool = False


class Motivo(_Estricto):
    motivo: str = Field(min_length=5, max_length=300)


class VigilanciaEjecutar(_Estricto):
    zona: str | None = Field(default=None, min_length=1, max_length=80)
    descubrir: StrictBool = True


class AprobacionEnBloque(_Estricto):
    motivo: str = Field(min_length=5, max_length=300)
    fuente_ids: list[str] | None = Field(default=None, max_length=200)


class CartaCsv(_Estricto):
    csv: str = Field(min_length=10, max_length=500_000)


class EmparejamientoDecision(_Estricto):
    aprobar: StrictBool = True
    motivo: str = Field(default="confirmación humana", min_length=3, max_length=300)


class RecoleccionEjecutar(_Estricto):
    items: list[dict[str, Any]] = Field(default_factory=list, max_length=200)
    http_status: StrictInt = Field(default=200, ge=100, le=599)
    cursor_entrada: str | None = Field(default=None, max_length=120)
    cursor_salida: str | None = Field(default=None, max_length=120)
    costo_clp: StrictInt = Field(default=0, ge=0, le=10_000_000)
    backoff_segundos: StrictInt = Field(default=900, ge=60, le=86400)


class SenalNueva(_Estricto):
    observacion_id: str = Field(min_length=1, max_length=80)
    salida_ia: dict[str, Any]


class DecisionBooleana(_Estricto):
    aprobar: StrictBool
    motivo: str = Field(default="revisión humana", min_length=5, max_length=300)


class EventoLocalNuevo(_Estricto):
    titulo: str = Field(min_length=1, max_length=150)
    organizador: str = Field(min_length=1, max_length=120)
    fecha_inicio: datetime
    fecha_fin: datetime | None = None
    url: str | None = Field(default=None, max_length=300)
    vigencia_hasta: date | None = None
    capacidad_publicada: StrictInt | None = Field(default=None, ge=1, le=1_000_000)


class PropuestaEventoNueva(_Estricto):
    titulo_actividad: str = Field(min_length=1, max_length=150)
    aforo: StrictInt = Field(ge=1, le=100_000)
    costo_fijo_clp: StrictInt = Field(ge=0, le=100_000_000)
    contribucion_unitaria_clp: StrictInt = Field(ge=1, le=10_000_000)
    turnos_requeridos: StrictInt = Field(default=1, ge=1, le=50)
    stock_apto_verificado: StrictBool = True


@router.get("/fuentes")
def listar_fuentes(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.listar_fuentes_y_competidores(actor, empresa)


@router.get("/observaciones")
def listar_observaciones(
    fuente_id: str | None = Query(default=None, max_length=80),
    limite: int = Query(default=50, ge=1, le=200),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return {"observaciones": mi.listar_observaciones(actor, empresa, fuente_id=fuente_id, limite=limite)}


@router.get("/senales")
def listar_senales(
    estado: str | None = Query(default=None, max_length=40),
    limite: int = Query(default=50, ge=1, le=200),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return {"senales": mi.listar_senales(actor, empresa, estado=estado, limite=limite)}


@router.get("/sucursales/{sucursal_id}/eventos")
def listar_eventos(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.listar_eventos_locales(actor, empresa, sucursal_id)


@router.post("/competidores")
def registrar_competidor(datos: CompetidorNuevo, idempotency_key: str | None = Header(default=None),
                         sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.registrar_competidor(
            actor, empresa, datos.nombre, datos.categoria, datos.zona,
            url_publica=datos.url_publica, cuenta_profesional=datos.cuenta_profesional,
            es_perfil_personal=datos.es_perfil_personal, clave=clave,
        )


@router.post("/fuentes")
def registrar_fuente(datos: FuenteNueva, idempotency_key: str | None = Header(default=None),
                     sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.registrar_fuente(
            actor, empresa, datos.competidor_id, datos.url, datos.metodo, datos.responsable, datos.licencia,
            uso_comercial=datos.uso_comercial, retencion_dias=datos.retencion_dias,
            cuota_diaria_items=datos.cuota_diaria_items, presupuesto_mensual_clp=datos.presupuesto_mensual_clp,
            campos_permitidos=datos.campos_permitidos, vigencia_hasta=datos.vigencia_hasta,
            es_perfil_personal=datos.es_perfil_personal, clave=clave,
        )


@router.get("/fuentes/{fuente_id}/vista-previa")
def vista_previa(fuente_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Qué leería el colector de esta fuente antes de aprobarla. No guarda nada; solo para quien puede aprobar fuentes."""
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return colector_mercado.vista_previa_fuente(mi, actor, empresa, fuente_id)


@router.post("/fuentes/{fuente_id}/aprobar")
def aprobar_fuente(fuente_id: str, datos: Motivo,
                   sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.aprobar_fuente(actor, empresa, fuente_id, datos.motivo)


@router.post("/fuentes/{fuente_id}/revocar")
def revocar_fuente(fuente_id: str, datos: Motivo,
                   sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.revocar_fuente(actor, empresa, fuente_id, datos.motivo)


@router.post("/fuentes/{fuente_id}/recolectar")
def recolectar(fuente_id: str, datos: RecoleccionEjecutar,
               sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.ejecutar_recoleccion(
            actor, empresa, fuente_id, items=datos.items, http_status=datos.http_status,
            cursor_entrada=datos.cursor_entrada, cursor_salida=datos.cursor_salida,
            costo_clp=datos.costo_clp, backoff_segundos=datos.backoff_segundos,
        )


@router.post("/fuentes/{fuente_id}/sincronizar")
def sincronizar_fuente(fuente_id: str,
                       sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Sincroniza una fuente `api_oficial` aprobada vía HTTPS público (bloquea OSINTgram por RF-085)."""
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return colector_mercado.sincronizar_fuente_oficial(mi, actor, empresa, fuente_id)


@router.post("/descubrir")
def descubrir(datos: DescubrimientoDatos,
              sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Descubre competidores y otras tiendas por categoría y zona (cualquier país) con datos abiertos."""
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return descubrimiento_mercado.descubrir_competidores(
            mi, actor, empresa, datos.zona, datos.categoria, limite=datos.limite)


@router.get("/vigilancia/estado")
def estado_vigilancia(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Contrato de #262 más `ultima_corrida` (mi_vigilancia_corridas) para el radar."""
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return vigilancia_mercado.estado(mi, actor, empresa)


@router.post("/vigilancia/ejecutar")
def ejecutar_vigilancia(datos: VigilanciaEjecutar,
                        sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Corre ahora el ciclo automático (descubrir competidores y sincronizar fuentes aprobadas). Lo mismo que hace el hilo."""
    cfg = vigilancia_mercado.configuracion_desde_entorno() or {}
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        actor.exigir("ejecutar_recoleccion_mercado", empresa, None)
        with vigilancia_mercado.candado(mi.c) as libre:
            if not libre:
                raise HTTPException(status_code=409, detail="Ya hay una revisión en curso (programada o de otra persona). Espera a que termine.")
            return vigilancia_mercado.ejecutar_ciclo(
                mi, empresa, zona=datos.zona or cfg.get("zona", "Chillán"),
                categorias=cfg.get("categorias", vigilancia_mercado.CATEGORIAS_POR_DEFECTO), intervalo_horas=1,
                descubrir=datos.descubrir, urls_semilla=cfg.get("urls_semilla", ()),
                disparada_por=actor.usuario_id)


@router.post("/fuentes/aprobar-descubiertas")
def aprobar_descubiertas(datos: AprobacionEnBloque,
                         sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Aprueba en bloque las fuentes que registró el sistema (quien aprueba es una persona distinta a quien registra)."""
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return vigilancia_mercado.aprobar_descubiertas(mi, actor, empresa, datos.motivo, datos.fuente_ids)


@router.post("/senales")
def registrar_senal(datos: SenalNueva, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.registrar_senal(actor, empresa, datos.observacion_id, datos.salida_ia)


@router.post("/senales/{senal_id}/revision")
def revisar_senal(senal_id: str, datos: DecisionBooleana,
                  sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.revisar_senal(actor, empresa, senal_id, datos.aprobar)


@router.get("/sucursales/{sucursal_id}/tendencias")
def tendencias(sucursal_id: str, desde: date | None = Query(default=None), hasta: date | None = Query(default=None),
               categoria: str | None = Query(default=None, max_length=80),
               sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.analizar_tendencias(actor, empresa, sucursal_id, desde=desde, hasta=hasta, categoria=categoria)


@router.post("/sucursales/{sucursal_id}/eventos")
def registrar_evento(sucursal_id: str, datos: EventoLocalNuevo,
                     sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.registrar_evento_local(
            actor, empresa, sucursal_id, datos.titulo, datos.organizador, datos.fecha_inicio,
            fecha_fin=datos.fecha_fin, url=datos.url, vigencia_hasta=datos.vigencia_hasta,
            capacidad_publicada=datos.capacidad_publicada,
        )


@router.post("/eventos/{evento_id}/propuestas")
def proponer_actividad(evento_id: str, datos: PropuestaEventoNueva, idempotency_key: str | None = Header(default=None),
                       sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.proponer_actividad_evento(
            actor, empresa, evento_id, datos.titulo_actividad, aforo=datos.aforo,
            costo_fijo_clp=datos.costo_fijo_clp, contribucion_unitaria_clp=datos.contribucion_unitaria_clp,
            turnos_requeridos=datos.turnos_requeridos, stock_apto_verificado=datos.stock_apto_verificado, clave=clave,
        )


@router.post("/propuestas-evento/{propuesta_id}/decision")
def decidir_propuesta_evento(propuesta_id: str, datos: DecisionBooleana,
                             sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.decidir_propuesta_evento(actor, empresa, propuesta_id, datos.aprobar, datos.motivo)


@router.post("/eventos/{evento_id}/cancelar")
def cancelar_evento(evento_id: str, datos: Motivo,
                    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mi.cancelar_evento_local(actor, empresa, evento_id, datos.motivo)


# ------------------------------------------------------------------ vistas de solo lectura (SDD-14)
@router.get("/fuentes/estado")
def estado_de_fuentes(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Panel de fuentes: vigencia, cuota, presupuesto, bloqueos y alertas."""
    with _nucleo(sesion, conexion, VistasMercado) as (v, actor, empresa):
        return v.estado_fuentes(actor, empresa)


@router.get("/comparativa-precios")
def comparativa_de_precios(sucursal_id: str | None = Query(default=None, max_length=80), categoria: str | None = Query(default=None, max_length=80),
                           competidor_id: str | None = Query(default=None, max_length=80), sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, VistasMercado) as (v, actor, empresa):
        return v.comparativa_precios(actor, empresa, sucursal_id, categoria, competidor_id)


@router.get("/posicion")
def posicion_de_mercado(sucursal_id: str | None = Query(default=None, max_length=80),
                        sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Posición de Fadwa frente al mercado por producto y tamaño equivalentes, con cobertura y certificación de fuentes."""
    with _nucleo(sesion, conexion, VistasMercado) as (vm, actor, empresa):
        return vm.posicion_mercado(actor, empresa, sucursal_id)


@router.get("/alertas-precios")
def alertas_de_precios(umbral_pct: float = Query(default=10.0, ge=1, le=100), dias: int = Query(default=30, ge=1, le=365),
                       sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, VistasMercado) as (v, actor, empresa):
        return v.alertas_precios(actor, empresa, umbral_pct, dias)


@router.get("/competidores/{competidor_id}/actividad")
def actividad_del_competidor(competidor_id: str, desde: date | None = Query(default=None), hasta: date | None = Query(default=None),
                             sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Frecuencia de publicación, hashtags e interacción agregada de un competidor (IN-01 a IN-03). Solo lectura."""
    with _nucleo(sesion, conexion, ActividadCompetencia) as (ac, actor, empresa):
        return ac.actividad(actor, empresa, competidor_id, desde=desde, hasta=hasta)


@router.get("/competidores/{competidor_id}/informe")
def informe_del_competidor(competidor_id: str, formato: str = Query(default="json", pattern="^(json|csv)$"),
                           sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)):
    with _nucleo(sesion, conexion, VistasMercado) as (v, actor, empresa):
        informe = v.informe_competidor(actor, empresa, competidor_id)
    if formato == "csv":
        return PlainTextResponse(informe_a_csv(informe), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="informe-{competidor_id}.csv"', "Cache-Control": "no-store"})
    return informe


# ------------------------------------------------------------------ Radar Comercial (Fase 1)
@router.get("/radar/resumen")
def radar_resumen(sucursal_id: str = Query(min_length=1, max_length=80),
                  sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.resumen(actor, empresa, sucursal_id)


@router.get("/radar/paridad")
def radar_paridad(sucursal_id: str = Query(min_length=1, max_length=80),
                  sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.paridad(actor, empresa, sucursal_id)


@router.get("/radar/oportunidades")
def radar_oportunidades(sucursal_id: str = Query(min_length=1, max_length=80),
                        sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.oportunidades(actor, empresa, sucursal_id)


@router.get("/radar/promociones")
def radar_promociones(dias: int = Query(default=14, ge=1, le=90),
                      sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.promociones(actor, empresa, dias=dias)


@router.get("/radar/surtido")
def radar_surtido(sucursal_id: str = Query(min_length=1, max_length=80),
                  sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.surtido(actor, empresa, sucursal_id)


@router.get("/radar/emparejamientos")
def radar_emparejamientos(estado: str | None = Query(default=None, pattern="^(sugerido|confirmado|rechazado)$"),
                          sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.listar_emparejamientos(actor, empresa, estado=estado)


@router.post("/radar/emparejamientos/{emparejamiento_id}/confirmar")
def radar_confirmar_emparejamiento(emparejamiento_id: str, datos: EmparejamientoDecision,
                                   sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.confirmar_emparejamiento(actor, empresa, emparejamiento_id, aprobar=datos.aprobar, motivo=datos.motivo)


@router.get("/radar/competidores/{competidor_id}/historial")
def radar_historial(competidor_id: str, producto: str | None = Query(default=None, max_length=120),
                    limite: int = Query(default=200, ge=1, le=1000),
                    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.historial_competidor(actor, empresa, competidor_id, producto=producto, limite=limite)


@router.post("/radar/fuentes/{fuente_id}/carta-csv")
def radar_cargar_csv(fuente_id: str, datos: CartaCsv,
                     sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Carga rápida de carta competidora (CSV) cuando el sitio no es scrapeable."""
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        radar = RadarComercial(mi.c)
        return radar.cargar_csv_carta(mi, actor, empresa, fuente_id, datos.csv)


# ------------------------------------------------------------------ Ciclo comercial (Fase 2)
class CapturaTexto(_Estricto):
    competidor_id: str = Field(min_length=1, max_length=80)
    texto: str = Field(min_length=3, max_length=200_000)
    canal: str = Field(default="carta_fisica", pattern="^(instagram|carta_fisica|delivery|web)$")
    notas: str = Field(default="", max_length=300)


class CapturaImagen(_Estricto):
    competidor_id: str = Field(min_length=1, max_length=80)
    contenido_base64: str = Field(min_length=8, max_length=20_000_000)
    tipo_mime: str = Field(pattern="^(image/jpeg|image/png|image/webp|application/pdf)$")
    canal: str = Field(default="carta_fisica", pattern="^(instagram|carta_fisica|delivery|web)$")
    solo_vista_previa: StrictBool = True
    confirmar: StrictBool = False


class DecisionEstado(_Estricto):
    estado: str = Field(pattern="^(aprobada|en_ejecucion|descartada)$")
    motivo: str = Field(default="", max_length=300)


@router.post("/radar/panel-chillan/sembrar")
def panel_chillan_sembrar(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        return cc.sembrar_panel_chillan(actor, empresa)


@router.get("/radar/panel-chillan")
def panel_chillan_estado(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        return cc.panel_chillan_estado(actor, empresa)


@router.post("/radar/captura/texto")
def captura_texto(datos: CapturaTexto, sesion=Depends(comun.requerir_sesion),
                  conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        return cc.captura_texto(
            actor, empresa, competidor_id=datos.competidor_id, texto=datos.texto,
            canal=datos.canal, notas=datos.notas,
        )


@router.post("/radar/captura/imagen")
def captura_imagen(datos: CapturaImagen, sesion=Depends(comun.requerir_sesion),
                   conexion=Depends(comun.conexion)) -> dict:
    try:
        contenido = base64.b64decode(datos.contenido_base64, validate=True)
    except Exception:
        raise HTTPException(status_code=400, detail="el archivo enviado no es válido")
    if len(contenido) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="el archivo supera el tamaño máximo (10 MB)")
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        try:
            return cc.captura_imagen(
                actor, empresa, competidor_id=datos.competidor_id, contenido=contenido,
                tipo_mime=datos.tipo_mime, canal=datos.canal,
                solo_vista_previa=datos.solo_vista_previa, confirmar=datos.confirmar,
            )
        except vision.VisionNoConfigurada as error:
            raise HTTPException(
                status_code=503,
                detail=str(error) or (
                    "La lectura automática de imágenes no está habilitada en este ambiente. "
                    "Usa captura por texto o carga CSV."
                ),
            )
        except vision.VisionFallida as error:
            raise HTTPException(
                status_code=422,
                detail=str(error) or (
                    "No se pudo leer el archivo; prueba con una foto JPG/PNG nítida "
                    "o pega el texto de la carta"
                ),
            )


@router.get("/radar/decisiones")
def listar_decisiones(
    sucursal_id: str | None = Query(default=None, max_length=80),
    estado: str | None = Query(default=None, max_length=40),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        return cc.listar_decisiones(actor, empresa, sucursal_id=sucursal_id, estado=estado)


@router.post("/radar/decisiones/generar")
def generar_decisiones(
    sucursal_id: str = Query(min_length=1, max_length=80),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        return cc.generar_decisiones(actor, empresa, sucursal_id)


@router.post("/radar/decisiones/{decision_id}/estado")
def cambiar_estado_decision(
    decision_id: str, datos: DecisionEstado,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        return cc.cambiar_estado(
            actor, empresa, decision_id, nuevo_estado=datos.estado, motivo=datos.motivo,
        )


@router.post("/radar/decisiones/{decision_id}/medir")
def medir_decision(
    decision_id: str,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        return cc.medir(actor, empresa, decision_id)


@router.get("/radar/decisiones/{decision_id}/audiencia")
def audiencia_decision(
    decision_id: str,
    formato: str | None = Query(default=None, pattern="^(csv)?$"),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
):
    with _nucleo(sesion, conexion, CicloComercial) as (cc, actor, empresa):
        if formato == "csv":
            return PlainTextResponse(
                cc.audiencia_csv(actor, empresa, decision_id),
                media_type="text/csv; charset=utf-8",
                headers={
                    "Content-Disposition": f'attachment; filename="audiencia-{decision_id}.csv"',
                    "Cache-Control": "no-store",
                },
            )
        return cc.audiencia(actor, empresa, decision_id)
