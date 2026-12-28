"""API de inteligencia de mercado y gobernanza (RF-076..080 y RF-085, SDD-14), prefijo `/cafeteria/mercado`."""
from __future__ import annotations

import base64
from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from .. import vision
from ..rutas import comun
from . import colector_mercado, descubrimiento_mercado, mercado_jobs, vigilancia_mercado
from .actividad_competencia import ActividadCompetencia
from .ciclo_comercial import CicloComercial
from .geo_competencia import GeoCompetencia
from .inteligencia_abastecimiento import InteligenciaAbastecimiento
from .inteligencia_mercado import InteligenciaMercado
from .alerta_margen import AlertaMargen
from .radar_comercial import RadarComercial
from .valoracion_competencia import ValoracionCompetencia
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
def ejecutar_vigilancia(
    datos: VigilanciaEjecutar,
    request: Request,
    response: Response,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """Encola el ciclo de vigilancia (202 Accepted + job_id). No bloquea la UI."""
    cfg = vigilancia_mercado.configuracion_desde_entorno() or {}
    database_url = getattr(request.app.state, "database_url", None)
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        actor.exigir("ejecutar_recoleccion_mercado", empresa, None)
        with vigilancia_mercado.candado(mi.c) as libre:
            if not libre:
                raise HTTPException(
                    status_code=409,
                    detail="Ya hay una revisión en curso (programada o de otra persona). Espera a que termine.",
                )
        if not database_url:
            # Entornos de prueba sin URL de app: ciclo síncrono (compatibilidad).
            out = vigilancia_mercado.ejecutar_ciclo(
                mi, empresa, zona=datos.zona or cfg.get("zona", "Chillán"),
                categorias=cfg.get("categorias", vigilancia_mercado.CATEGORIAS_POR_DEFECTO),
                intervalo_horas=1, descubrir=datos.descubrir,
                urls_semilla=cfg.get("urls_semilla", ()),
                disparada_por=actor.usuario_id,
            )
            response.status_code = 200
            return out
        out = vigilancia_mercado.encolar_vigilancia(
            mi.c, database_url, empresa, actor=actor,
            zona=datos.zona or cfg.get("zona", "Chillán"),
            descubrir=datos.descubrir,
            categorias=cfg.get("categorias", vigilancia_mercado.CATEGORIAS_POR_DEFECTO),
            urls_semilla=cfg.get("urls_semilla", ()),
            intervalo_horas=1,
        )
        response.status_code = 202
        return out


@router.get("/jobs/{job_id}")
def estado_job_mercado(
    job_id: str,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """Progreso liviano de un job de vigilancia u OSINT."""
    with _nucleo(sesion, conexion, InteligenciaMercado) as (mi, actor, empresa):
        return mercado_jobs.estado_job_para_actor(mi.c, actor, empresa, job_id)


@router.post("/osint/escanear")
def osint_escanear(
    request: Request,
    response: Response,
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """Escaneo OSINT público no bloqueante (202 + job_id)."""
    database_url = getattr(request.app.state, "database_url", None)
    with _nucleo(sesion, conexion, ActividadCompetencia) as (ac, actor, empresa):
        actor.exigir("ejecutar_recoleccion_mercado", empresa, None)
        if not database_url:
            from .osint_recolector import escanear_osint_publico
            response.status_code = 200
            return escanear_osint_publico(ac, actor, empresa)
        out = vigilancia_mercado.encolar_osint(
            ac.c, database_url, empresa, actor=actor,
        )
        response.status_code = 202
        return out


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
    """Frecuencia de publicación, hashtags e interacción agregada de un competidor. Solo lectura."""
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


# ------------------------------------------------------------------ Centro de Alertas OSINT
class SenalOsintNueva(_Estricto):
    competidor_id: str | None = Field(default=None, max_length=80)
    alcance: str = Field(default="competencia", pattern="^(audiencia_fadwa|competencia)$")
    texto: str = Field(min_length=3, max_length=8000)
    tipo: str | None = Field(default=None, pattern="^(post|comentario|promocion|cambio_precio|lanzamiento_carta|horario_evento|resena)$")
    canal: str = Field(
        default="manual",
        pattern="^(manual|web_publica|rss|instagram|facebook|x|google_maps|archivo|observacion)$",
    )
    titulo: str = Field(default="", max_length=150)
    enlace: str | None = Field(default=None, max_length=300)
    publicado_en: datetime | None = None


class AlertaOsintEstado(_Estricto):
    estado: str = Field(pattern="^(nueva|revisada|descartada)$")


@router.get("/osint/alertas")
def osint_alertas(
    competidor_id: str | None = Query(default=None, max_length=80),
    tipo: str | None = Query(default=None, pattern="^(post|comentario|promocion|cambio_precio|lanzamiento_carta|horario_evento|resena)$"),
    severidad: str | None = Query(default=None, pattern="^(alta|seguimiento|oportunidad)$"),
    estado: str | None = Query(default=None, pattern="^(nueva|revisada|descartada)$"),
    alcance: str | None = Query(default=None, pattern="^(audiencia_fadwa|competencia)$"),
    dias: int = Query(default=30, ge=1, le=180),
    limite: int = Query(default=100, ge=1, le=500),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, ActividadCompetencia) as (ac, actor, empresa):
        return ac.listar_alertas_osint(
            actor, empresa, competidor_id=competidor_id, tipo=tipo,
            severidad=severidad, estado=estado, alcance=alcance, dias=dias, limite=limite,
        )


@router.post("/osint/senales")
def osint_registrar_senal(
    datos: SenalOsintNueva,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, ActividadCompetencia) as (ac, actor, empresa):
        return ac.registrar_senal_osint(
            actor, empresa, competidor_id=datos.competidor_id, texto=datos.texto,
            tipo=datos.tipo, canal=datos.canal, titulo=datos.titulo,
            enlace=datos.enlace, publicado_en=datos.publicado_en, alcance=datos.alcance,
        )


@router.post("/osint/alertas/{alerta_id}/estado")
def osint_marcar_alerta(
    alerta_id: str, datos: AlertaOsintEstado,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, ActividadCompetencia) as (ac, actor, empresa):
        return ac.marcar_alerta_osint(actor, empresa, alerta_id, estado=datos.estado)


@router.post("/osint/ingerir-observaciones")
def osint_ingerir_observaciones(
    limite: int = Query(default=50, ge=1, le=200),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Enriquece observaciones ya recolectadas sin disparar scraping nuevo."""
    with _nucleo(sesion, conexion, ActividadCompetencia) as (ac, actor, empresa):
        return ac.ingerir_desde_observaciones(actor, empresa, limite=limite)


class DescubrirRadio(_Estricto):
    sucursal_id: str = Field(min_length=1, max_length=80)
    radio_m: StrictInt = Field(default=1000, ge=50, le=5000)


class AgregarDescubierto(_Estricto):
    nombre: str = Field(min_length=1, max_length=120)
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    direccion: str | None = Field(default=None, max_length=200)
    osm_id: str | None = Field(default=None, max_length=80)
    sitio_web: str | None = Field(default=None, max_length=300)
    zona: str = Field(default="Chillán", min_length=1, max_length=80)


@router.get("/radar/geo")
def radar_geo(
    sucursal_id: str = Query(min_length=1, max_length=80),
    radio_m: int | None = Query(default=None, ge=50, le=5000),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Radar geoespacial centrado en Cafetería Fadwa con anillos y presión por cercanía."""
    with _nucleo(sesion, conexion, GeoCompetencia) as (g, actor, empresa):
        return g.radar_geo(actor, empresa, sucursal_id, radio_m=radio_m)


@router.post("/osint/descubrir-radio")
def osint_descubrir_radio(
    datos: DescubrirRadio,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Descubre cafés/panaderías en un radio (Overpass/OSM) y guarda coordenadas de inmediato."""
    with _nucleo(sesion, conexion, GeoCompetencia) as (g, actor, empresa):
        return g.descubrir_radio(
            actor, empresa, datos.sucursal_id, radio_m=datos.radio_m, persistir=True,
        )


@router.post("/osint/descubrir-radio/agregar")
def osint_agregar_descubierto(
    datos: AgregarDescubierto,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, GeoCompetencia) as (g, actor, empresa):
        return g.agregar_descubierto(
            actor, empresa, nombre=datos.nombre, latitud=datos.latitud,
            longitud=datos.longitud, direccion=datos.direccion, osm_id=datos.osm_id,
            sitio_web=datos.sitio_web, zona=datos.zona,
        )


# ------------------------------------------------------------------ Radar Comercial (Fase 1)
@router.get("/radar/resumen")
def radar_resumen(sucursal_id: str = Query(min_length=1, max_length=80),
                  sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.resumen(actor, empresa, sucursal_id)


@router.get("/radar/alertas-costo")
def radar_alertas_costo(sucursal_id: str = Query(min_length=1, max_length=80), dias: int = Query(default=30, ge=1, le=365),
                        umbral_pp: float = Query(default=2.0, ge=0.5, le=50),
                        sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, AlertaMargen) as (r, actor, empresa):
        return r.alertas_de_costo(actor, empresa, sucursal_id, dias=dias, umbral_pp=umbral_pp)


@router.get("/radar/paridad")
def radar_paridad(sucursal_id: str = Query(min_length=1, max_length=80),
                  sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.paridad(actor, empresa, sucursal_id)


@router.get("/radar/matriz")
def radar_matriz(
    sucursal_id: str = Query(min_length=1, max_length=80),
    competidor_ids: str | None = Query(
        default=None,
        max_length=2000,
        description="IDs de competidores separados por coma; vacío = todos con precios",
    ),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Matriz multi-competidor con semáforo, KPIs e impacto CLP/mes sobre la carta real."""
    ids = [x.strip() for x in (competidor_ids or "").split(",") if x.strip()] or None
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.matriz(actor, empresa, sucursal_id, competidor_ids=ids)


@router.get("/radar/temporada")
def radar_temporada(
    sucursal_id: str = Query(min_length=1, max_length=80),
    temporada: str | None = Query(default=None, pattern="^(verano|otono|invierno|primavera)$"),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Estacionalidad Hemisferio Sur (Chillán) cruzada con carta y ventas reales."""
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.temporada_comercial(actor, empresa, sucursal_id, temporada=temporada)


@router.get("/radar/prediccion")
def radar_prediccion(
    sucursal_id: str = Query(min_length=1, max_length=80),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Proyección a 30 días por categoría y ranking de lanzamientos de temporada."""
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.prediccion(actor, empresa, sucursal_id)


class AplicarSugerencia(_Estricto):
    producto_id: str = Field(min_length=1, max_length=80)
    precio_sugerido_clp: StrictInt = Field(gt=0, le=10_000_000)
    motivo: str = Field(default="", max_length=300)


@router.post("/radar/aplicar-sugerencia")
def radar_aplicar_sugerencia(
    sucursal_id: str = Query(min_length=1, max_length=80),
    datos: AplicarSugerencia = ...,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
    idempotency_key: str | None = Header(default=None),
) -> dict:
    """Aplica de verdad el precio sugerido en la carta operativa (con auditoría)."""
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.aplicar_sugerencia_precio(
            actor, empresa, sucursal_id,
            producto_id=datos.producto_id,
            precio_sugerido_clp=datos.precio_sugerido_clp,
            motivo=datos.motivo,
            clave=idempotency_key,
        )


class IdeaLanzamiento(_Estricto):
    catalogo_id: str = Field(min_length=1, max_length=80)
    producto: str = Field(min_length=1, max_length=120)
    categoria: str = Field(default="", max_length=80)
    precio_objetivo_clp: StrictInt | None = Field(default=None, gt=0, le=10_000_000)
    motivo: str = Field(default="", max_length=500)


@router.post("/radar/lanzamientos/guardar")
def radar_guardar_lanzamiento(
    sucursal_id: str = Query(min_length=1, max_length=80),
    datos: IdeaLanzamiento = ...,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.guardar_idea_lanzamiento(
            actor, empresa, sucursal_id,
            catalogo_id=datos.catalogo_id, producto=datos.producto,
            categoria=datos.categoria, precio_objetivo_clp=datos.precio_objetivo_clp,
            motivo=datos.motivo,
        )


class LineaOrdenPrep(_Estricto):
    insumo_id: str = Field(min_length=1, max_length=80)
    cantidad: float = Field(gt=0, le=1_000_000)
    precio_unitario_clp: float | None = Field(default=None, ge=0, le=100_000_000)


class PrepararOrdenCompra(_Estricto):
    proveedor_id: str = Field(min_length=1, max_length=80)
    lineas: list[LineaOrdenPrep] = Field(min_length=1, max_length=200)


@router.get("/radar/abastecimiento")
def radar_abastecimiento(
    sucursal_id: str = Query(min_length=1, max_length=80),
    dias_cobertura: StrictInt = Query(default=14, ge=7, le=30),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Qué comprar y mejor proveedor: stock/recetas cruzados con precios históricos."""
    with _nucleo(sesion, conexion, InteligenciaAbastecimiento) as (ia, actor, empresa):
        return ia.panel_compra(actor, empresa, sucursal_id, dias_cobertura=dias_cobertura)


@router.post("/radar/abastecimiento/preparar-orden")
def radar_preparar_orden(
    sucursal_id: str = Query(min_length=1, max_length=80),
    datos: PrepararOrdenCompra = ...,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
    idempotency_key: str | None = Header(default=None),
) -> dict:
    """Crea borrador de orden de compra prellenado. No aprueba ni envía al proveedor."""
    with _nucleo(sesion, conexion, InteligenciaAbastecimiento) as (ia, actor, empresa):
        lineas = [
            {
                "insumo_id": l.insumo_id,
                "cantidad": l.cantidad,
                "precio_unitario_clp": l.precio_unitario_clp,
            }
            for l in datos.lineas
        ]
        return ia.preparar_orden_compra(
            actor, empresa, sucursal_id,
            proveedor_id=datos.proveedor_id,
            lineas=lineas,
            clave=idempotency_key,
        )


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


@router.get("/radar/competidores/{competidor_id}/analisis")
def radar_analisis_competidor(
    competidor_id: str,
    sucursal_id: str = Query(min_length=1, max_length=80),
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Ficha estratégica: precios, movimientos reales y aprendizajes OSINT."""
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.analisis_competidor(actor, empresa, sucursal_id, competidor_id)


class AltaCompetidorLibre(_Estricto):
    nombre: str = Field(min_length=1, max_length=120)
    zona: str = Field(default="Chillán", min_length=1, max_length=80)
    categoria: str = Field(default="cafeteria", min_length=1, max_length=80)
    direccion: str | None = Field(default=None, max_length=200)
    latitud: float | None = Field(default=None, ge=-90, le=90)
    longitud: float | None = Field(default=None, ge=-180, le=180)
    url_publica: str | None = Field(default=None, max_length=300)
    cuenta_profesional: str | None = Field(default=None, max_length=120)
    fuente_url: str | None = Field(default=None, max_length=300)
    fuente_metodo: str = Field(default="manual", pattern="^(api_oficial|manual|osintgram_experimental|web_publica)$")


@router.post("/radar/competidores/alta")
def radar_alta_competidor(
    datos: AltaCompetidorLibre,
    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion),
) -> dict:
    """Alta libre de competidor con dirección/coords y fuente OSINT opcional."""
    with _nucleo(sesion, conexion, RadarComercial) as (r, actor, empresa):
        return r.alta_competidor_libre(
            actor, empresa, nombre=datos.nombre, zona=datos.zona, categoria=datos.categoria,
            direccion=datos.direccion, latitud=datos.latitud, longitud=datos.longitud,
            url_publica=datos.url_publica, cuenta_profesional=datos.cuenta_profesional,
            fuente_url=datos.fuente_url, fuente_metodo=datos.fuente_metodo,
        )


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


# ------------------------------------------------------------------ Valoración pública (puntaje y reseñas agregadas)
@router.post("/valoraciones/sincronizar")
def valoraciones_sincronizar(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, ValoracionCompetencia) as (vc, actor, empresa):
        return vc.sincronizar(actor, empresa)


@router.get("/valoraciones")
def valoraciones(dias: int = Query(default=30, ge=1, le=90), sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion, ValoracionCompetencia) as (vc, actor, empresa):
        return vc.valoraciones(actor, empresa, dias=dias)
