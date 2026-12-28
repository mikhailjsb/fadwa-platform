"""Carga masiva CSV de arranque en Bodega: stock, proveedores/precios y recetas (BOM).

Acepta `;` y `,` (Excel Chile usa `;`). Tope 500 filas de datos y 1 MB. dry_run
valida sin escribir; dry_run=false aplica en una sola transacción y deja rastro
en auditoria_operaciones. No evalúa fórmulas: al exportar se neutralizan celdas
que empiezan por = + - @.
"""
from __future__ import annotations

import csv
import io
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from .abastecimiento import Abastecimiento
from .importar_inventario import _clave
from .operacion import Nucleo, TransicionInvalida
from .. import documento
from ..core.permisos import Actor, Denegado, NoEncontrado

TIPOS = ("stock", "proveedores", "recetas")
MAX_BYTES = 1 * 1024 * 1024
MAX_FILAS = 500
BOM = "\ufeff"
FIN_LINEA = "\r\n"
INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")
ROLES_IMPORTAR = frozenset({"bodega", "administracion", "gerencia"})

CABECERAS = {
    "stock": ("insumo_id", "nombre", "unidad", "stock_actual", "stock_minimo"),
    "proveedores": ("proveedor", "rut", "telefono", "rubro", "insumo_nombre", "precio_unitario", "unidad_compra"),
    "recetas": ("producto_nombre", "insumo_nombre", "cantidad", "unidad"),
}


class ImportacionInvalida(ValueError):
    """CSV rechazado antes de validar filas (tamaño, delimitador, tipo)."""


def celda_segura(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, Decimal):
        return format(valor, "f")
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return str(valor)
    texto = str(valor)
    if texto[:1] in INICIO_FORMULA:
        return "'" + texto
    return texto


def _numero(texto: str | None) -> Decimal | None:
    if texto is None:
        return None
    t = str(texto).strip()
    if not t:
        return None
    t = t.replace(" ", "").replace(",", ".")
    try:
        return Decimal(t)
    except InvalidOperation as error:
        raise ValueError("número inválido") from error


def detectar_delimitador(texto: str) -> str:
    muestra = texto[:4096]
    # Preferir el que más aparece en la primera línea no vacía.
    for linea in muestra.splitlines():
        if not linea.strip():
            continue
        n_pyc = linea.count(";")
        n_coma = linea.count(",")
        if n_pyc == 0 and n_coma == 0:
            continue
        return ";" if n_pyc >= n_coma else ","
    return ";"


def parsear_csv(csv_texto: str) -> tuple[list[str], list[dict[str, str]], str]:
    """Devuelve (cabeceras_normalizadas, filas_dict, delimitador)."""
    if csv_texto is None:
        raise ImportacionInvalida("falta el texto CSV")
    raw = csv_texto.encode("utf-8") if isinstance(csv_texto, str) else csv_texto
    if len(raw) > MAX_BYTES:
        raise ImportacionInvalida("el archivo supera 1 MB")
    texto = csv_texto.lstrip("\ufeff") if isinstance(csv_texto, str) else raw.decode("utf-8-sig")
    texto = texto.lstrip("\ufeff")
    if not texto.strip():
        raise ImportacionInvalida("el CSV está vacío")
    delim = detectar_delimitador(texto)
    lector = csv.reader(io.StringIO(texto), delimiter=delim)
    filas_raw = list(lector)
    if not filas_raw:
        raise ImportacionInvalida("el CSV está vacío")
    # Saltar filas de comentario / ejemplo (empiezan con # o (ejemplo))
    inicio = 0
    while inicio < len(filas_raw) and (
        not any(c.strip() for c in filas_raw[inicio])
        or (filas_raw[inicio][0].strip().startswith("#"))
    ):
        inicio += 1
    if inicio >= len(filas_raw):
        raise ImportacionInvalida("no hay cabecera en el CSV")
    cabeceras = [c.strip().casefold() for c in filas_raw[inicio]]
    datos: list[dict[str, str]] = []
    for i, fila in enumerate(filas_raw[inicio + 1 :], start=inicio + 2):
        if not any(c.strip() for c in fila):
            continue
        if fila and str(fila[0]).strip().startswith("#"):
            continue
        if any("(ejemplo)" in (c or "").casefold() for c in fila):
            continue
        datos.append({cabeceras[j] if j < len(cabeceras) else f"col{j}": (fila[j].strip() if j < len(fila) else "")
                      for j in range(max(len(cabeceras), len(fila)))})
    if len(datos) > MAX_FILAS:
        raise ImportacionInvalida(f"más de {MAX_FILAS} filas de datos")
    return cabeceras, datos, delim


def _exigir_rol_importar(actor: Actor, empresa_id: str) -> None:
    if not any(m.empresa_id == empresa_id and m.rol in ROLES_IMPORTAR for m in actor.membresias):
        raise Denegado("tu rol no permite la carga masiva CSV")


def _mapa_insumos(conexion, empresa_id: str) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """por_id y por_nombre_clave → (id, nombre, unidad, activo)."""
    por_id: dict[str, tuple] = {}
    por_nombre: dict[str, tuple] = {}
    for iid, nombre, unidad, activo in conexion.execute(
        "SELECT id, nombre, unidad, COALESCE(activo, true) FROM insumos WHERE empresa_id = %s",
        (empresa_id,),
    ).fetchall():
        fila = (iid, nombre, unidad, activo)
        por_id[iid] = fila
        por_nombre[_clave(nombre)] = fila
    return por_id, por_nombre


def _saldo(conexion, empresa_id: str, sucursal_id: str, insumo_id: str) -> Decimal:
    return conexion.execute(
        "SELECT COALESCE(sum(cantidad), 0) FROM movimientos_kardex "
        "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s",
        (empresa_id, sucursal_id, insumo_id),
    ).fetchone()[0]


def _tuvo_movimientos(conexion, empresa_id: str, sucursal_id: str, insumo_id: str) -> bool:
    return conexion.execute(
        "SELECT 1 FROM movimientos_kardex WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s LIMIT 1",
        (empresa_id, sucursal_id, insumo_id),
    ).fetchone() is not None


def plantilla_csv(conexion, actor: Actor, empresa_id: str, sucursal_id: str, tipo: str) -> str:
    _exigir_rol_importar(actor, empresa_id)
    actor.exigir("ver", empresa_id, sucursal_id)
    if tipo not in TIPOS:
        raise ImportacionInvalida("tipo de plantilla no válido")
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";", lineterminator=FIN_LINEA)
    if tipo == "stock":
        w.writerow(CABECERAS["stock"])
        repos = {
            r[0]: r[1]
            for r in conexion.execute(
                "SELECT insumo_id, minimo FROM cafeteria_reposicion "
                "WHERE empresa_id = %s AND sucursal_id = %s",
                (empresa_id, sucursal_id),
            ).fetchall()
        }
        for iid, nombre, unidad in conexion.execute(
            "SELECT id, nombre, unidad FROM insumos WHERE empresa_id = %s AND COALESCE(activo, true) ORDER BY nombre",
            (empresa_id,),
        ).fetchall():
            saldo = _saldo(conexion, empresa_id, sucursal_id, iid)
            minimo = repos.get(iid, "")
            w.writerow([celda_segura(iid), celda_segura(nombre), celda_segura(unidad),
                        celda_segura(saldo), celda_segura(minimo)])
    elif tipo == "proveedores":
        w.writerow(CABECERAS["proveedores"])
        w.writerow(["# (ejemplo) Lácteos del Sur", "76.543.210-K", "912345678", "lácteos",
                    "Leche", "1200", "caja"])
        w.writerow(["# (ejemplo) Panadería Central", "76.111.222-3", "987654321", "panadería",
                    "Pan", "800", "u"])
    else:
        w.writerow(CABECERAS["recetas"])
        # Productos vigentes sin líneas de receta, o los primeros de la carta.
        sin_receta = conexion.execute(
            "SELECT p.nombre FROM carta_sucursal c "
            "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
            "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND COALESCE(p.activo, true) "
            "AND NOT EXISTS (SELECT 1 FROM receta_lineas r WHERE r.empresa_id = c.empresa_id "
            "  AND r.producto_id = c.producto_id AND r.version = c.version) "
            "ORDER BY p.nombre LIMIT 40",
            (empresa_id, sucursal_id),
        ).fetchall()
        if not sin_receta:
            sin_receta = conexion.execute(
                "SELECT p.nombre FROM carta_sucursal c "
                "JOIN productos_venta p ON p.empresa_id = c.empresa_id AND p.id = c.producto_id "
                "WHERE c.empresa_id = %s AND c.sucursal_id = %s AND COALESCE(p.activo, true) "
                "ORDER BY p.nombre LIMIT 20",
                (empresa_id, sucursal_id),
            ).fetchall()
        for (nombre,) in sin_receta:
            w.writerow([celda_segura(nombre), "", "", ""])
    return BOM + salida.getvalue()


def _cabeceras_ok(tipo: str, cabeceras: list[str]) -> bool:
    esperadas = set(CABECERAS[tipo])
    presentes = set(cabeceras)
    return esperadas.issubset(presentes)


def importar(
    nucleo: Nucleo,
    actor: Actor,
    conexion,
    empresa_id: str,
    sucursal_id: str,
    tipo: str,
    csv_texto: str,
    *,
    dry_run: bool = True,
) -> dict:
    _exigir_rol_importar(actor, empresa_id)
    actor.exigir("ver", empresa_id, sucursal_id)
    if tipo not in TIPOS:
        raise ImportacionInvalida("tipo de importación no válido")
    cabeceras, filas, _delim = parsear_csv(csv_texto)
    if not _cabeceras_ok(tipo, cabeceras):
        raise ImportacionInvalida(
            f"faltan columnas; se esperan: {', '.join(CABECERAS[tipo])}"
        )
    if tipo == "stock":
        return _importar_stock(nucleo, actor, conexion, empresa_id, sucursal_id, filas, dry_run=dry_run)
    if tipo == "proveedores":
        return _importar_proveedores(nucleo, actor, conexion, empresa_id, sucursal_id, filas, dry_run=dry_run)
    return _importar_recetas(nucleo, actor, conexion, empresa_id, sucursal_id, filas, dry_run=dry_run)


def _resultado(ok, dry_run, total, validas, errores, resumen, aplicados) -> dict:
    return {
        "ok": ok,
        "dry_run": dry_run,
        "total_filas": total,
        "validas": validas,
        "errores": errores,
        "resumen_cambios": resumen,
        "aplicados": aplicados,
    }


def _importar_stock(nucleo, actor, conexion, empresa_id, sucursal_id, filas, *, dry_run) -> dict:
    por_id, por_nombre = _mapa_insumos(conexion, empresa_id)
    abast = Abastecimiento(conexion)
    errores: list[dict] = []
    resumen: list[dict] = []
    pendientes: list[dict] = []
    vistos: set[str] = set()

    for n, fila in enumerate(filas, start=2):
        iid = (fila.get("insumo_id") or "").strip()
        nombre = (fila.get("nombre") or "").strip()
        try:
            stock = _numero(fila.get("stock_actual"))
            minimo = _numero(fila.get("stock_minimo"))
        except ValueError:
            errores.append({"fila": n, "motivo": "stock_actual o stock_minimo no es un número válido"})
            continue
        if stock is None and minimo is None:
            errores.append({"fila": n, "motivo": "indica stock_actual o stock_minimo"})
            continue
        if stock is not None and stock < 0:
            errores.append({"fila": n, "motivo": "stock_actual no puede ser negativo"})
            continue
        if minimo is not None and minimo < 0:
            errores.append({"fila": n, "motivo": "stock_minimo no puede ser negativo"})
            continue
        ins = None
        if iid:
            ins = por_id.get(iid)
        if ins is None and nombre:
            ins = por_nombre.get(_clave(nombre))
        if ins is None:
            errores.append({"fila": n, "motivo": "insumo no encontrado"})
            continue
        if not ins[3]:
            errores.append({"fila": n, "motivo": f"insumo «{ins[1]}» está inactivo"})
            continue
        if ins[0] in vistos:
            errores.append({"fila": n, "motivo": "insumo repetido en el archivo"})
            continue
        vistos.add(ins[0])
        if minimo is not None:
            try:
                actor.exigir("configurar_reposicion", empresa_id, sucursal_id)
            except (Denegado, NoEncontrado):
                errores.append({"fila": n, "motivo": "tu rol no puede actualizar el mínimo de reposición"})
                continue
        if stock is not None:
            try:
                actor.exigir("inventario_inicial", empresa_id, sucursal_id)
            except (Denegado, NoEncontrado):
                try:
                    actor.exigir("registrar_conteo", empresa_id, sucursal_id)
                except (Denegado, NoEncontrado):
                    errores.append({"fila": n, "motivo": "tu rol no puede registrar stock"})
                    continue
        actual = _saldo(conexion, empresa_id, sucursal_id, ins[0])
        cambio = {
            "fila": n,
            "insumo_id": ins[0],
            "nombre": ins[1],
            "unidad": ins[2],
            "stock_actual": str(stock) if stock is not None else None,
            "stock_sistema": str(actual),
            "stock_minimo": str(minimo) if minimo is not None else None,
        }
        resumen.append(cambio)
        pendientes.append({**cambio, "stock": stock, "minimo": minimo})

    validas = len(pendientes)
    if dry_run or validas == 0:
        return _resultado(len(errores) == 0 and validas > 0, True, len(filas), validas, errores, resumen, 0)

    aplicados = 0
    with conexion.transaction():
        for p in pendientes:
            if p["stock"] is not None:
                if not _tuvo_movimientos(conexion, empresa_id, sucursal_id, p["insumo_id"]):
                    nucleo.inventario_inicial(actor, empresa_id, sucursal_id, {p["insumo_id"]: p["stock"]})
                else:
                    # Conteo + ajuste inmediato si administración puede aprobar.
                    r = abast.registrar_conteo(
                        actor, empresa_id, sucursal_id, p["insumo_id"], p["stock"],
                        "carga masiva CSV", clave=uuid.uuid4().hex,
                    )
                    if Decimal(str(r["diferencia"])) != 0:
                        try:
                            actor.exigir("aprobar_ajuste", empresa_id, sucursal_id)
                            abast.resolver_conteo(
                                actor, empresa_id, r["conteo_id"], "aprobado",
                                "ajuste por carga masiva CSV",
                            )
                        except (Denegado, NoEncontrado):
                            # Queda pendiente de aprobación; el conteo ya quedó registrado.
                            pass
            if p["minimo"] is not None:
                prev = conexion.execute(
                    "SELECT minimo, objetivo, factor_compra, canal, proveedor_id, minimo_operativa "
                    "FROM cafeteria_reposicion WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s",
                    (empresa_id, sucursal_id, p["insumo_id"]),
                ).fetchone()
                if prev:
                    objetivo = max(prev[1], p["minimo"]) if prev[1] is not None else max(p["minimo"], Decimal(1))
                    abast.configurar_reposicion(
                        actor, empresa_id, sucursal_id, p["insumo_id"],
                        minimo=p["minimo"], objetivo=objetivo, canal=prev[3],
                        proveedor_id=prev[4], factor_compra=prev[2], minimo_operativa=prev[5],
                    )
                else:
                    objetivo = p["minimo"] if p["minimo"] > 0 else Decimal(1)
                    if objetivo < p["minimo"]:
                        objetivo = p["minimo"]
                    if objetivo == 0:
                        objetivo = Decimal(1)
                    abast.configurar_reposicion(
                        actor, empresa_id, sucursal_id, p["insumo_id"],
                        minimo=p["minimo"], objetivo=max(objetivo, p["minimo"] or Decimal(1)),
                        canal="compras",
                    )
            aplicados += 1
        nucleo._auditar(
            actor, empresa_id, sucursal_id, "importar_csv_bodega", "importacion", sucursal_id,
            motivo="stock", datos={"tipo": "stock", "aplicados": aplicados, "errores": len(errores)},
        )
    return _resultado(True, False, len(filas), validas, errores, resumen, aplicados)


def _importar_proveedores(nucleo, actor, conexion, empresa_id, sucursal_id, filas, *, dry_run) -> dict:
    try:
        actor.exigir("gestionar_proveedores", empresa_id, None)
    except (Denegado, NoEncontrado):
        raise Denegado("tu rol no permite importar proveedores")
    por_id, por_nombre = _mapa_insumos(conexion, empresa_id)
    abast = Abastecimiento(conexion)
    errores: list[dict] = []
    resumen: list[dict] = []
    pendientes: list[dict] = []

    for n, fila in enumerate(filas, start=2):
        proveedor = (fila.get("proveedor") or "").strip()
        rut = (fila.get("rut") or "").strip()
        telefono = (fila.get("telefono") or "").strip()
        rubro = (fila.get("rubro") or "").strip()
        insumo_nombre = (fila.get("insumo_nombre") or "").strip()
        try:
            precio = _numero(fila.get("precio_unitario"))
        except ValueError:
            errores.append({"fila": n, "motivo": "precio_unitario no es un número válido"})
            continue
        unidad_compra = (fila.get("unidad_compra") or "").strip() or "u"
        if not proveedor:
            errores.append({"fila": n, "motivo": "falta el nombre del proveedor"})
            continue
        if not rut:
            errores.append({"fila": n, "motivo": "falta el RUT del proveedor"})
            continue
        try:
            rut_n = documento.normalizar_rut(rut)
        except documento.DocumentoInvalido as error:
            errores.append({"fila": n, "motivo": str(error)})
            continue
        if not insumo_nombre:
            errores.append({"fila": n, "motivo": "falta insumo_nombre"})
            continue
        ins = por_nombre.get(_clave(insumo_nombre))
        if ins is None:
            errores.append({"fila": n, "motivo": f"insumo «{insumo_nombre}» no encontrado"})
            continue
        if precio is None or precio < 0:
            errores.append({"fila": n, "motivo": "precio_unitario debe ser ≥ 0"})
            continue
        cambio = {
            "fila": n,
            "proveedor": proveedor,
            "rut": rut_n,
            "telefono": telefono or None,
            "rubro": rubro or None,
            "insumo_id": ins[0],
            "insumo_nombre": ins[1],
            "precio_unitario": str(precio),
            "unidad_compra": unidad_compra,
        }
        resumen.append(cambio)
        pendientes.append(cambio)

    validas = len(pendientes)
    if dry_run or validas == 0:
        return _resultado(len(errores) == 0 and validas > 0, True, len(filas), validas, errores, resumen, 0)

    aplicados = 0
    with conexion.transaction():
        for p in pendientes:
            reg = abast.registrar_proveedor(actor, empresa_id, p["rut"], p["proveedor"])
            proveedor_id = reg["proveedor_id"]
            if p["telefono"]:
                try:
                    abast.configurar_pedido_proveedor(
                        actor, empresa_id, proveedor_id, "whatsapp", whatsapp=p["telefono"],
                    )
                except TransicionInvalida:
                    pass  # teléfono opcional: no tumba la fila ya validada
            # Precio unitario ofrecido (no cambia costos de kardex).
            conexion.execute(
                "INSERT INTO precios_compra (empresa_id, insumo_id, proveedor_id, costo_unitario_clp, origen, referencia) "
                "VALUES (%s, %s, %s, %s, 'cotizacion', %s)",
                (empresa_id, p["insumo_id"], proveedor_id, Decimal(p["precio_unitario"]),
                 f"csv:{uuid.uuid4().hex[:10]}"),
            )
            # Proveedor habitual + mínimo conservado si ya existía.
            prev = conexion.execute(
                "SELECT minimo, objetivo, factor_compra, minimo_operativa FROM cafeteria_reposicion "
                "WHERE empresa_id = %s AND sucursal_id = %s AND insumo_id = %s",
                (empresa_id, sucursal_id, p["insumo_id"]),
            ).fetchone()
            if prev:
                abast.configurar_reposicion(
                    actor, empresa_id, sucursal_id, p["insumo_id"],
                    minimo=prev[0], objetivo=prev[1], canal="directo",
                    proveedor_id=proveedor_id, factor_compra=prev[2], minimo_operativa=prev[3],
                )
            else:
                try:
                    actor.exigir("configurar_reposicion", empresa_id, sucursal_id)
                    abast.configurar_reposicion(
                        actor, empresa_id, sucursal_id, p["insumo_id"],
                        minimo=0, objetivo=1, canal="directo", proveedor_id=proveedor_id,
                    )
                except (Denegado, NoEncontrado):
                    pass
            aplicados += 1
        nucleo._auditar(
            actor, empresa_id, sucursal_id, "importar_csv_bodega", "importacion", sucursal_id,
            motivo="proveedores", datos={"tipo": "proveedores", "aplicados": aplicados, "errores": len(errores)},
        )
    return _resultado(True, False, len(filas), validas, errores, resumen, aplicados)


def _importar_recetas(nucleo, actor, conexion, empresa_id, sucursal_id, filas, *, dry_run) -> dict:
    try:
        actor.exigir("publicar_producto", empresa_id, None)
        actor.exigir("configurar_estructura", empresa_id, sucursal_id)
    except (Denegado, NoEncontrado):
        raise Denegado("tu rol no permite importar recetas")
    por_id, por_nombre = _mapa_insumos(conexion, empresa_id)
    productos: dict[str, list[str]] = {}
    for pid, nombre in conexion.execute(
        "SELECT id, nombre FROM productos_venta WHERE empresa_id = %s", (empresa_id,),
    ).fetchall():
        productos.setdefault(_clave(nombre), []).append(pid)

    errores: list[dict] = []
    resumen: list[dict] = []
    # Agrupar por producto: {pid: {insumo_id: cantidad, ...}}
    por_producto: dict[str, dict[str, Decimal]] = {}
    nombres_prod: dict[str, str] = {}

    for n, fila in enumerate(filas, start=2):
        producto_nombre = (fila.get("producto_nombre") or "").strip()
        insumo_nombre = (fila.get("insumo_nombre") or "").strip()
        unidad = (fila.get("unidad") or "").strip()
        try:
            cantidad = _numero(fila.get("cantidad"))
        except ValueError:
            errores.append({"fila": n, "motivo": "cantidad no es un número válido"})
            continue
        if not producto_nombre:
            errores.append({"fila": n, "motivo": "falta producto_nombre"})
            continue
        if not insumo_nombre:
            errores.append({"fila": n, "motivo": "falta insumo_nombre"})
            continue
        if cantidad is None or cantidad <= 0:
            errores.append({"fila": n, "motivo": "cantidad debe ser mayor que 0"})
            continue
        cands = productos.get(_clave(producto_nombre), [])
        if len(cands) != 1:
            errores.append({
                "fila": n,
                "motivo": "producto no está en la carta" if not cands else "nombre de producto ambiguo",
            })
            continue
        pid = cands[0]
        ins = por_nombre.get(_clave(insumo_nombre))
        if ins is None:
            errores.append({"fila": n, "motivo": f"insumo «{insumo_nombre}» no encontrado"})
            continue
        if unidad and unidad.casefold() not in {ins[2].casefold()}:
            # Aviso suave: unidad distinta a la del insumo.
            pass
        vigencia = conexion.execute(
            "SELECT version FROM carta_sucursal WHERE empresa_id = %s AND sucursal_id = %s AND producto_id = %s",
            (empresa_id, sucursal_id, pid),
        ).fetchone()
        if vigencia is None:
            errores.append({"fila": n, "motivo": "el producto no está vigente en este local"})
            continue
        por_producto.setdefault(pid, {})
        por_producto[pid][ins[0]] = por_producto[pid].get(ins[0], Decimal(0)) + cantidad
        nombres_prod[pid] = producto_nombre
        resumen.append({
            "fila": n,
            "producto_id": pid,
            "producto_nombre": producto_nombre,
            "insumo_id": ins[0],
            "insumo_nombre": ins[1],
            "cantidad": str(cantidad),
            "unidad": ins[2],
        })

    validas = len(resumen)
    if dry_run or validas == 0:
        return _resultado(len(errores) == 0 and validas > 0, True, len(filas), validas, errores, resumen, 0)

    aplicados = 0
    with conexion.transaction():
        for pid, receta_csv in por_producto.items():
            vig = conexion.execute(
                "SELECT version FROM carta_sucursal WHERE empresa_id = %s AND sucursal_id = %s AND producto_id = %s",
                (empresa_id, sucursal_id, pid),
            ).fetchone()[0]
            # Partir de la receta vigente y sobrescribir/agregar líneas del CSV.
            actual = {
                i: Decimal(c)
                for i, c in conexion.execute(
                    "SELECT insumo_id, cantidad FROM receta_lineas "
                    "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
                    (empresa_id, pid, vig),
                ).fetchall()
            }
            nueva_receta = {**actual, **receta_csv}
            if nueva_receta == actual:
                continue
            conexion.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (empresa_id, pid))
            precio, estacion = conexion.execute(
                "SELECT precio_clp, estacion FROM producto_versiones "
                "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
                (empresa_id, pid, vig),
            ).fetchone()
            nueva = conexion.execute(
                "SELECT COALESCE(max(version), 0) + 1 FROM producto_versiones "
                "WHERE empresa_id = %s AND producto_id = %s",
                (empresa_id, pid),
            ).fetchone()[0]
            conexion.execute(
                "INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (empresa_id, pid, nueva, precio, estacion, actor.usuario_id),
            )
            for iid, cantidad in nueva_receta.items():
                conexion.execute(
                    "INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (empresa_id, pid, nueva, iid, cantidad),
                )
            conexion.execute(
                "UPDATE carta_sucursal SET version = %s "
                "WHERE empresa_id = %s AND producto_id = %s AND version = %s",
                (nueva, empresa_id, pid, vig),
            )
            aplicados += 1
        nucleo._auditar(
            actor, empresa_id, sucursal_id, "importar_csv_bodega", "importacion", sucursal_id,
            motivo="recetas",
            datos={"tipo": "recetas", "productos": aplicados, "filas": validas, "errores": len(errores)},
        )
    return _resultado(True, False, len(filas), validas, errores, resumen, aplicados)
