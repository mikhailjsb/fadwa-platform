"""API de Cafetería Fadwa (Incremento 1): cuentas, líneas, comandas, entregas, pagos, guías y bajas.

La empresa sale de la sesión y el ámbito de las membresías del usuario (RF-002): el
cliente nunca elige la empresa. Las mutaciones exigen `Idempotency-Key` (RF-004).
Errores: 404 inexistente o ajeno, 403 sin permiso, 409 transición inválida, versión
o clave reutilizada con otro contenido.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request

from .. import formato_numerico, idempotencia, roles as roles_plataforma
from ..core.permisos import Denegado, NoEncontrado, SegundoFactorRequerido, cargar_actor, exigir_segundo_factor
from ..rutas import comun
from ..public import mesa_qr
from ..totp_qr import uri_a_svg
from .operacion import ConflictoVersion, Nucleo, TransicionInvalida

router = APIRouter(prefix="/cafeteria")


@contextmanager
def _nucleo(sesion, conexion, clase=Nucleo):
    conexion.commit()  # cierra la transacción de la validación de sesión
    conexion.autocommit = True
    actor = cargar_actor(conexion, sesion.usuario_id)
    try:
        exigir_segundo_factor(conexion, actor)
    except SegundoFactorRequerido as error:
        raise HTTPException(status_code=403, detail={"codigo": "segundo_factor_requerido", "detalle": str(error)})
    try:
        yield clase(conexion), actor, sesion.empresa_id
    except NoEncontrado:
        raise HTTPException(status_code=404, detail="no_encontrado")
    except Denegado as error:
        raise HTTPException(status_code=403, detail=str(error))
    except ConflictoVersion as error:
        raise HTTPException(status_code=409, detail={"codigo": "conflicto_version", "detalle": str(error)})
    except idempotencia.ConflictoIdempotencia as error:
        raise HTTPException(status_code=409, detail={"codigo": "clave_reutilizada", "detalle": str(error)})
    except TransicionInvalida as error:
        raise HTTPException(status_code=409, detail={"codigo": "transicion_invalida", "detalle": str(error)})


@router.post("/catalogo/publicar")
def publicar_catalogo_publico(datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                              sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.publicar_catalogo_publico(actor, empresa, comun.texto_de(datos, "sucursal_id"), comun.texto_de(datos, "motivo"), clave=clave)


@router.post("/mesas/{mesa_id}/qr")
def gestionar_qr_mesa(mesa_id: str, request: Request, datos: dict = Body(...),
                      sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """ADR-0020. `emitir` (administración, gerencia) rota el QR y devuelve token y PIN una sola vez; no es idempotente a
    propósito (guardar la respuesta dejaría el PIN en claro). `cerrar` y `abrir` (caja, administración, gerencia) sí lo son."""
    secreto = getattr(request.app.state.configuracion, "mesa_qr_secret", None)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        try:
            r = mesa_qr.gestionar(n, secreto, actor, empresa, comun.texto_de(datos, "sucursal_id"), mesa_id, datos.get("accion", ""))
        except mesa_qr.ErrorPublico as error:
            raise HTTPException(status_code=error.estado, detail={"codigo": error.codigo, "detalle": error.mensaje})
    if "token" in r:
        # Con la landing configurada, el QR listo para imprimir. Se devuelve una sola vez, igual que el PIN.
        landing = (getattr(request.app.state.configuracion, "origen_landing", None) or "").split(",")[0].rstrip("/")
        if landing:
            r["enlace"] = f"{landing}/carta.html?m={r['token']}"
            r["qr_svg"] = "data:image/svg+xml;base64," + base64.b64encode(uri_a_svg(r["enlace"])).decode("ascii")
    return r


@router.get("/modificadores")
def listar_modificadores(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    """Los extras (leche de avena, shot extra…) con su precio, su receta y los productos donde se ofrecen. Solo quien publica productos."""
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.listar_modificadores(actor, empresa)


@router.put("/modificadores/{modificador_id}")
def definir_modificador(modificador_id: str, datos: dict = Body(...), sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Crea o actualiza un extra. Cuerpo: {nombre, precio_extra_clp, receta?: [{modo, insumo_id, cantidad, reemplaza_insumo_id}], productos?: [id], activo?, orden?}."""
    permitidas = {"nombre", "precio_extra_clp", "receta", "productos", "activo", "orden"}
    if set(datos) - permitidas or "nombre" not in datos or "precio_extra_clp" not in datos:
        raise HTTPException(status_code=422, detail="el cuerpo necesita nombre y precio_extra_clp; campos admitidos: " + ", ".join(sorted(permitidas)))
    receta, productos = datos.get("receta"), datos.get("productos")
    if (receta is not None and (not isinstance(receta, list) or any(not isinstance(x, dict) for x in receta))) or \
            (productos is not None and (not isinstance(productos, list) or any(not isinstance(x, str) for x in productos))):
        raise HTTPException(status_code=422, detail="receta es una lista de objetos y productos una lista de identificadores")
    activo, orden = datos.get("activo", True), datos.get("orden", 0)
    if not isinstance(activo, bool) or isinstance(orden, bool) or not isinstance(orden, int):
        raise HTTPException(status_code=422, detail="activo debe ser verdadero o falso y orden un entero")
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.definir_modificador(actor, empresa, modificador_id, str(datos["nombre"]), datos["precio_extra_clp"],
                                     receta=receta, productos=productos, activo=activo, orden=orden)


@router.get("/productos/{producto_id}/variantes/{variante_id}/receta")
def receta_de_variante(producto_id: str, variante_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Receta vigente de un tamaño (en la unidad base de cada insumo); sin receta propia, `rev` es null y se usa la del producto."""
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.receta_de_variante(actor, empresa, producto_id, variante_id)


@router.put("/productos/{producto_id}/variantes/{variante_id}/receta")
def definir_receta_de_variante(producto_id: str, variante_id: str, datos: dict = Body(...),
                               sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Define la receta COMPLETA de un tamaño: lo que se descuenta del inventario al venderlo. Cuerpo: {"receta": {insumo_id: cantidad}}."""
    receta = datos.get("receta")
    if not isinstance(receta, dict) or set(datos) - {"receta"}:
        raise HTTPException(status_code=422, detail='el cuerpo debe ser {"receta": {insumo_id: cantidad}}')
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.definir_receta_variante(actor, empresa, producto_id, variante_id, receta)


@router.post("/sucursales/{sucursal_id}/productos/{producto_id}/precio")
def cambiar_precio(sucursal_id: str, producto_id: str, datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                   sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Gerencia cambia el precio de un producto en una sucursal. Caja y cocina lo usan ya; el público, al publicar la carta."""
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    precio = datos.get("precio_clp")
    if isinstance(precio, bool) or not isinstance(precio, int):
        raise HTTPException(status_code=422, detail="precio_clp debe ser un entero en pesos")
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.cambiar_precio(actor, empresa, sucursal_id, producto_id, precio, str(comun.texto_de(datos, "motivo")), clave=clave)


@router.post("/sucursales/{sucursal_id}/productos/{producto_id}/ficha")
def actualizar_ficha_producto(
    sucursal_id: str,
    producto_id: str,
    datos: dict = Body(...),
    idempotency_key: str | None = Header(default=None),
    sesion=Depends(comun.requerir_sesion),
    conexion=Depends(comun.conexion),
) -> dict:
    """Gerencia actualiza descripción y nota comercial del producto (borrador hasta publicar)."""
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    if set(datos) - {"descripcion", "nota"}:
        raise HTTPException(status_code=422, detail='el cuerpo admite solo "descripcion" y/o "nota"')
    if "descripcion" not in datos and "nota" not in datos:
        raise HTTPException(status_code=422, detail='indica "descripcion" y/o "nota"')
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.actualizar_ficha_producto(
            actor, empresa, sucursal_id, producto_id,
            descripcion=None if "descripcion" not in datos else str(datos.get("descripcion") or ""),
            nota=None if "nota" not in datos else str(datos.get("nota") or ""),
            clave=clave,
        )


@router.get("/sucursales/{sucursal_id}/carta-publica")
def estado_carta_publica(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.estado_carta_publica(actor, empresa, sucursal_id)


@router.get("/sucursales/{sucursal_id}/mesas-qr")
def estado_qr_mesas(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.estado_qr_mesas(actor, empresa, sucursal_id)


@router.post("/cuentas")
def abrir_cuenta(datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                 sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.abrir_cuenta(actor, empresa, comun.texto_de(datos, "sucursal_id"), datos.get("modalidad", ""),
                              mesa_id=datos.get("mesa_id"), responsable=datos.get("responsable"),
                              cliente_id=datos.get("cliente_id"), clave=clave)


@router.get("/cuentas/{cuenta_id}")
def ver_cuenta(cuenta_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.ver_cuenta(actor, empresa, cuenta_id)


@router.post("/cuentas/{cuenta_id}/lineas")
def agregar_lineas(cuenta_id: str, datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                   sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.agregar_lineas(actor, empresa, cuenta_id, datos.get("items", []),
                                version_esperada=datos.get("version_esperada"), clave=clave)


@router.post("/cuentas/{cuenta_id}/comandas")
def enviar_comanda(cuenta_id: str, idempotency_key: str | None = Header(default=None),
                   sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.enviar_comanda(actor, empresa, cuenta_id, clave=clave)


@router.post("/cuentas/{cuenta_id}/pagos")
def registrar_pago(cuenta_id: str, datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                   sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    monto = datos.get("monto_clp", 0)
    # Un monto que no es un entero en pesos es un dato mal formado: 422, no 500.
    if isinstance(monto, bool) or not isinstance(monto, int):
        raise HTTPException(status_code=422, detail="monto_clp debe ser un entero en pesos")
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.registrar_pago(actor, empresa, cuenta_id, datos.get("medio", ""), monto,
                                str(datos.get("referencia_externa", "")), datos.get("estado", "confirmado"), clave=clave)


@router.post("/cuentas/{cuenta_id}/anular")
def anular_cuenta(cuenta_id: str, datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                  sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Anula una cuenta abierta sin consumo ni cobros (la mesa queda libre). Exige motivo; queda auditada."""
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    motivo = comun.texto_de(datos, "motivo")
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.anular_cuenta(actor, empresa, cuenta_id, motivo, clave=clave)


@router.post("/cuentas/{cuenta_id}/guias")
def registrar_guia(cuenta_id: str, datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                   sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.registrar_guia_emitida(actor, empresa, cuenta_id, str(datos.get("folio", "")), list(datos.get("unidades", [])),
                                        clave=clave)


@router.post("/unidades/{unidad_id}/preparada")
def marcar_preparada(unidad_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.marcar_preparada(actor, empresa, unidad_id)


@router.post("/unidades/{unidad_id}/entrega")
def confirmar_entrega(unidad_id: str, idempotency_key: str | None = Header(default=None),
                      sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.confirmar_entrega(actor, empresa, unidad_id, clave=clave)


@router.post("/unidades/{unidad_id}/cancelacion")
def cancelar_unidad(unidad_id: str, datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                    sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.cancelar_unidad(actor, empresa, unidad_id, str(comun.texto_de(datos, "motivo")),
                                 revision_esperada=datos.get("revision_esperada"), clave=clave)


@router.post("/unidades/{unidad_id}/baja")
def dar_de_baja(unidad_id: str, datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    motivo = str(comun.texto_de(datos, "motivo")).strip()
    if not motivo:
        raise HTTPException(status_code=422, detail="la baja exige motivo")
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.dar_de_baja_unidad(actor, empresa, unidad_id, motivo, clave=clave)


@router.post("/pagos/{pago_id}/reversa")
def revertir_pago(pago_id: str, datos: dict = Body(...), idempotency_key: str | None = Header(default=None),
                  sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    clave = comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.revertir_pago(actor, empresa, pago_id, str(comun.texto_de(datos, "motivo")), clave=clave)


@router.get("/sucursales/{sucursal_id}/carta")
def carta(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.carta(actor, empresa, sucursal_id)


@router.get("/sucursales/{sucursal_id}/mesas")
def mesas(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.mesas(actor, empresa, sucursal_id)


@router.get("/sucursales/{sucursal_id}/cuentas-abiertas")
def cuentas_abiertas(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.cuentas_abiertas(actor, empresa, sucursal_id)


@router.get("/sucursales/{sucursal_id}/estaciones/resumen")
def resumen_estaciones(sucursal_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.resumen_estaciones(actor, empresa, sucursal_id)


@router.get("/sucursales/{sucursal_id}/estaciones/{estacion}/pendientes")
def pendientes(sucursal_id: str, estacion: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> list:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.pendientes_estacion(actor, empresa, sucursal_id, estacion)


@router.get("/sucursales/{sucursal_id}/estaciones/{estacion}/historico")
def historico_estacion(sucursal_id: str, estacion: str, sesion=Depends(comun.requerir_sesion),
                       conexion=Depends(comun.conexion)) -> list:
    """Listos antiguos (>30 min) y entregados recientes para la grilla Histórico del KDS."""
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.historico_estacion(actor, empresa, sucursal_id, estacion)


@router.post("/sucursales/{sucursal_id}/estaciones/{estacion}/entregar-rezagados")
def entregar_rezagados(sucursal_id: str, estacion: str, idempotency_key: str | None = Header(default=None),
                       sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Marca entregados los listos con más de 24 h (tope por llamada; conserva auditoría)."""
    comun.clave_idempotencia_o_400(idempotency_key)
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.entregar_rezagados_estacion(actor, empresa, sucursal_id, estacion)


@router.get("/cuentas/{cuenta_id}/detalle")
def detalle(cuenta_id: str, sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        return n.detalle_cuenta(actor, empresa, cuenta_id)


@router.get("/yo")
def yo(sesion=Depends(comun.requerir_sesion), conexion=Depends(comun.conexion)) -> dict:
    """Ámbitos del usuario para que la pantalla ofrezca solo sus sucursales y estaciones.

    Incluye empresa (razón social y RUT) y localidad de cada sucursal para membretes de
    comprobantes y cortes; campos aditivos, retrocompatibles con clientes previos.
    """
    with _nucleo(sesion, conexion) as (n, actor, empresa):
        emp = conexion.execute(
            "SELECT id, rut, razon_social FROM empresas WHERE id = %s", (empresa,),
        ).fetchone()
        sucursales = conexion.execute(
            "SELECT id, nombre, COALESCE(localidad, '') FROM sucursales "
            "WHERE empresa_id = %s AND pos_habilitado ORDER BY nombre",
            (empresa,),
        ).fetchall()
        visibles = [
            {"sucursal_id": s, "nombre": nom, "localidad": loc or ""}
            for s, nom, loc in sucursales
            if any(m.empresa_id == empresa and m.sucursal_id in (None, s) for m in actor.membresias)
        ]
        return {
            "usuario": sesion.nombre,
            "roles": sorted({m.rol for m in actor.membresias if m.empresa_id == empresa}),
            "sucursales": visibles,
            # Quién puede abrir «Accesos y roles»: la administración de la plataforma no es un rol de la cafetería, así que el menú lo necesita aparte.
            "admin_plataforma": roles_plataforma.es_admin_plataforma(sesion.rol),
            # Cómo se ven los montos y los archivos de esta empresa (se aplica en toda la pantalla al cargar).
            "formato": formato_numerico.cargar(conexion, empresa).como_dict(),
            "empresa": {
                "id": emp[0] if emp else empresa,
                "rut": emp[1] if emp else None,
                "razon_social": emp[2] if emp else None,
            },
        }
