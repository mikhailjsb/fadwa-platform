"""Contrato público de la API: OpenAPI 3.1 enriquecido (JSON Schema 2020-12).

FastAPI genera las rutas, los parámetros y los esquemas desde el código; este módulo agrega lo que el
código no dice por sí solo y que un integrador necesita:

* `info`, `servers` y `tags` por dominio (el prefijo de la ruta decide la etiqueta);
* el esquema de seguridad real: cookie de sesión `sid` (HttpOnly) + allowlist de `Origin` en mutaciones;
* qué operaciones exigen sesión y cuáles son públicas (se detecta mirando las dependencias, no a mano);
* el cuerpo de error común (`Error`) y las respuestas 401/403/429 de las operaciones con sesión;
* `x-roles` (permiso que exige cada operación) cuando se puede deducir del código.

El contrato versionado vive en `docs/api/openapi.json` (lo regenera `scripts/exportar_openapi.py`; una prueba
falla si se desincroniza). En staging y producción `/docs`, `/redoc` y `/openapi.json` siguen apagados; la
administración de plataforma lo lee, con sesión, en `GET /contrato/openapi.json`.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi import routing

from . import roles
from .public.auth import exigir_bearer_publico
from .rutas import comun
from .version import VERSION

COOKIE = "sid"

DESCRIPCION = """\
API de la plataforma de Cafetería Fadwa (Chillán): punto de venta, caja, salón, cocina, bodega y compras,
carta, fidelización, tesorería, contabilidad e inteligencia comercial.

## Autenticación
Sesión por cookie `sid` (HttpOnly, `Secure` en producción, `SameSite=Lax`). Se obtiene con
`POST /sesion` (usuario y clave; el segundo factor TOTP va en el mismo cuerpo cuando el rol lo exige) o con
el inicio de sesión de Google. No hay claves de API ni tokens en cabecera para las rutas de personal.
El segundo factor es obligatorio para el súper administrador.

## Protección contra CSRF
Toda mutación (`POST`, `PUT`, `PATCH`, `DELETE`) con cookie debe llevar un `Origin` (o `Referer`) de la lista
`ORIGEN_FRONT`/`ORIGEN_LANDING`; un `Origin` ajeno responde `403` y un navegador `cross-site` sin origen
permitido también. La API no se llama desde otros sitios: el front la expone en el mismo origen.

## Idempotencia
Las acciones que cambian dinero o stock exigen la cabecera `Idempotency-Key`; sin ella responden `400`.
Repetir la misma clave con el mismo cuerpo devuelve el resultado original sin duplicar; la misma clave con
otro cuerpo responde `409`. Un `POST` hecho sin internet puede llevar la hora real en `X-Ocurrido-En`.

## Errores
Todos los errores traen `{"detail": ...}`. `detail` es un texto o, para validación (`422`), una lista de
`{loc, msg, type}`. `401` sin sesión o vencida · `403` sin permiso, sin elevar el segundo factor u origen
ajeno · `400` falta `Idempotency-Key` · `404` no existe · `409` conflicto (estado o idempotencia) · `422` dato
inválido · `429` demasiados intentos (rutas públicas y login) · `503` base de datos no disponible.

## Aislamiento
Cada consulta se acota a la empresa de la sesión (`empresa_id`) y a las sucursales que el rol puede ver;
los recursos de otra empresa no son accesibles.

## Rutas de servicio y webhooks
`/api/v1/public/*` (carta pública, pedido web, mesa por QR) las llama el borde (`fadwa-landing`), no una
persona: llevan `Authorization: Bearer <PUBLIC_API_TOKEN>` y, si el despliegue define `EDGE_SHARED_SECRET`, la
cabecera `X-Fadwa-Edge`. Tienen límite de uso por IP y por mesa (`429`). El contrato mínimo que consume el
borde es `contracts/public-api.yaml` (OpenAPI 3.0.3, congelado por versión).
Los webhooks (`/api/v1/public/webhooks/pasarelas/{proveedor}` y `/integraciones/webhooks/getnet`) no usan
Bearer ni cookie: se autentican con la firma HMAC-SHA256 del cuerpo y, en Getnet, también con marca de tiempo y
nonce (un nonce repetido responde `409`).
"""

# Prefijo de ruta (los dos primeros segmentos) → (etiqueta, descripción). Gana el prefijo más largo.
DOMINIOS: tuple[tuple[str, str, str], ...] = (
    ("/api/v1/public/webhooks", "Webhooks de pasarelas", "Entrada de eventos de pago firmados (HMAC). Sin cookie."),
    ("/api/v1/public", "Público", "Carta pública, pedido web, club de clientes y mesa por QR. Sin cookie, con límite de uso."),
    ("/api/v1", "Integraciones", "Conectores salientes seguros: Outbox, anti-SSRF, firma HMAC."),
    ("/sesion", "Sesión y acceso", "Inicio y cierre de sesión, segundo factor, Google, cambio de clave."),
    ("/cuenta", "Sesión y acceso", "Datos y credenciales de la cuenta propia."),
    ("/usuarios", "Sesión y acceso", "Alta y baja de usuarios y claves."),
    ("/accesos", "Sesión y acceso", "Accesos y roles (solo administración de plataforma)."),
    ("/cafeteria/yo", "Sesión y acceso", "Contexto del usuario: roles, sucursales, empresa y formato de números."),
    ("/cafeteria/formato", "Configuración", "Formato de números y moneda: separadores, símbolo y formato de los archivos descargables."),
    ("/cafeteria/caja", "Caja", "Turnos, movimientos, cobros, cortes X/Z, cierre de día."),
    ("/cafeteria/cierre", "Cierre de caja", "Planilla de cierre, voucher Getnet, propinas, conciliación."),
    ("/cafeteria/custodia", "Efectivo y depósitos", "Retiros de caja, recepción, depósito y conciliación bancaria."),
    ("/cafeteria/salon", "Salón y pedidos", "Mesas, cuentas y pedidos del salón."),
    ("/cafeteria/cocina", "Cocina", "Comandas y estados de preparación."),
    ("/cafeteria/carta", "Carta y catálogo", "Carta, productos, precios, recetas."),
    ("/cafeteria/catalogo", "Carta y catálogo", "Catálogo y ciclo de vida de productos."),
    ("/cafeteria/inventario", "Bodega e inventario", "Existencias, lotes, conteos, mermas, traslados."),
    ("/cafeteria/abastecimiento", "Compras y abastecimiento", "Proveedores, pedidos, órdenes, recepción, reposición."),
    ("/cafeteria/mercado", "Inteligencia comercial", "Radar de mercado, competencia, valoraciones, fuentes y vigilancia."),
    ("/cafeteria/inteligencia", "Inteligencia interna", "Ventas, márgenes, salón y recomendaciones."),
    ("/cafeteria/fidelizacion", "Fidelización", "Club, puntos, niveles, campañas."),
    ("/cafeteria/credito", "Crédito y cobranza", "Crédito empresarial, facturación y cobro."),
    ("/cafeteria/financiamiento", "Financiamiento", "Solicitudes y decisión de financiamiento."),
    ("/cafeteria/contabilidad", "Contabilidad", "Libros, IVA y cierres contables."),
    ("/cafeteria/pasarelas", "Pasarelas de pago", "Configuración de pasarelas y su conciliación."),
    ("/cafeteria/personal", "Personal", "Turnos y asistencia del equipo."),
    ("/cafeteria/sucursales", "Sucursales", "Datos y configuración por sucursal."),
    ("/auth", "Sesión y acceso", "Inicio de sesión con Google y su segundo factor."),
    ("/roles", "Sesión y acceso", "Catálogo de roles."),
    ("/seguridad", "Seguridad", "Eventos y observabilidad de seguridad."),
    ("/perimetro", "Seguridad", "Perímetro de datos: qué es sintético y qué es real."),
    ("/publico", "Público", "Club de clientes y eventos públicos. Sin cookie, con límite de uso."),
    ("/servicio/fidelizacion", "Fidelización", "Reglas de fidelización publicadas."),
    ("/fidelizacion", "Fidelización", "Borrador, simulación y versiones de las reglas de fidelización."),
    ("/integraciones", "Integraciones", "Conectores externos (Getnet, SII, Nubox) y webhooks entrantes."),
    ("/bodega", "Bodega e inventario", "Cargas masivas y reconocimiento de documentos de compra."),
    ("/carta", "Carta y catálogo", "Plantillas de la carta de atril."),
    ("/productos", "Carta y catálogo", "Productos: alta, edición e importación."),
    ("/hotel", "Carta y catálogo", "Productos y precios del núcleo compartido."),
    ("/core", "Bodega e inventario", "Stock del núcleo compartido."),
    ("/cafeteria/precios", "Carta y catálogo", "Precios y su historial."),
    ("/cafeteria/simulacion-precios", "Carta y catálogo", "Simulación de cambios de precio."),
    ("/cafeteria/productos", "Carta y catálogo", "Productos de la cafetería."),
    ("/cafeteria/modificadores", "Carta y catálogo", "Modificadores y opciones de producto."),
    ("/cafeteria/unidades", "Bodega e inventario", "Unidades de medida y conversiones."),
    ("/cafeteria/descongelacion", "Bodega e inventario", "Descongelación de lotes y porciones."),
    ("/cafeteria/correcciones", "Bodega e inventario", "Correcciones y ajustes con aprobación."),
    ("/cafeteria/pagos-proveedores", "Compras y abastecimiento", "Pagos a proveedores."),
    ("/cafeteria/promociones", "Promociones y experimentos", "Promociones y su medición."),
    ("/cafeteria/experimentos", "Promociones y experimentos", "Experimentos comerciales con grupo de control."),
    ("/cafeteria/conciliacion-getnet", "Pasarelas de pago", "Conciliación de ventas con Getnet."),
    ("/cafeteria/documentos-venta", "Contabilidad", "Boletas y facturas de venta (DTE)."),
    ("/cafeteria/pagos", "Caja", "Pagos de una cuenta."),
    ("/cafeteria/cuentas", "Salón y pedidos", "Cuentas abiertas, ítems y cobro."),
    ("/cafeteria/mesas", "Salón y pedidos", "Mesas del salón."),
    ("/cafeteria/encargos", "Salón y pedidos", "Encargos y pedidos programados."),
    ("/cafeteria/clientes", "Fidelización", "Clientes y su búsqueda."),
    ("/cafeteria/avisos", "Operación", "Avisos internos para el equipo."),
    ("/cafeteria/memoria", "Inteligencia interna", "Memoria operativa y aprendizajes."),
    ("/cafeteria/operabilidad", "Operación", "Estado operativo de la sucursal."),
    ("/cafeteria", "Cafetería (otros)", "Otros recursos del dominio cafetería."),
    ("/salud", "Operación", "Vida del proceso."),
    ("/readiness", "Operación", "Preparación: base de datos y migraciones."),
    ("/version", "Operación", "Versión desplegada."),
)


# Resumen y explicación escritos a mano para los flujos de dinero y acceso (lo que el código no dice solo).
# La prueba `test_los_textos_a_mano_apuntan_a_operaciones_que_existen` evita que queden huérfanos.
TEXTOS: dict[tuple[str, str], tuple[str, str]] = {
    ("POST", "/sesion"): ("Iniciar sesión", "Cuerpo `{usuario, clave, totp?}`. Si la cuenta tiene segundo factor y falta `totp` responde 401 con `codigo_totp_requerido` en `detail`; un código ya usado se rechaza. Tras 5 intentos fallidos en 5 minutos se frena (429). Fija la cookie `sid`."),
    ("DELETE", "/sesion"): ("Cerrar sesión", "Invalida la sesión en el servidor y borra la cookie `sid`."),
    ("GET", "/sesion"): ("Ver la sesión vigente", "Devuelve los datos de la sesión vigente (usuario y rol); `401` si no hay sesión."),
    ("GET", "/cafeteria/yo"): ("Contexto del usuario", "Roles, sucursales visibles, empresa, `admin_plataforma` y `formato` (cómo se ven los montos). El front construye el menú y los montos con esto."),
    ("GET", "/cafeteria/formato"): ("Formato de números y moneda vigente", "Cualquier sesión. Sin configurar rige el chileno: `$1.234`, coma decimal, CSV con `;` y coma decimal."),
    ("PUT", "/cafeteria/formato"): ("Cambiar el formato de números y moneda", "Exige `configurar_estructura` (administración y gerencia); queda auditado. Rechaza (422) un decimal igual al separador de miles, o un separador de campos del archivo igual a su decimal. No toca ningún monto guardado."),
    ("GET", "/cafeteria/caja/{sucursal_id}/estado"): ("Estado de la caja", "Turno abierto de la sucursal (si lo hay) y su arqueo en curso."),
    ("GET", "/cafeteria/caja/{sucursal_id}/turnos"): ("Listar turnos por fecha de negocio", "`desde` y `hasta` (AAAA-MM-DD, por defecto hoy); máximo 92 días y 500 turnos. Cada turno trae sus totales."),
    ("POST", "/cafeteria/caja/{sucursal_id}/turnos"): ("Abrir turno de caja", "Registra el fondo inicial. Una caja no puede tener dos turnos abiertos; si el día ya se cerró, Gerencia debe reabrirlo antes. Idempotente por `Idempotency-Key`."),
    ("GET", "/cafeteria/caja/turnos/{turno_id}"): ("Detalle de un turno", "Movimientos, totales por medio de pago y diferencia de arqueo si ya cerró."),
    ("POST", "/cafeteria/caja/turnos/{turno_id}/movimientos"): ("Registrar ingreso, egreso o retiro de caja", "Un retiro entrega el efectivo a un custodio (`custodio_receptor`); queda `por_recoger` hasta que compras confirme la recepción."),
    ("POST", "/cafeteria/caja/turnos/{turno_id}/cierre"): ("Cerrar el turno con arqueo", "Compara lo contado con lo esperado. Toda diferencia exige `justificacion`; sobre la tolerancia el cierre queda para revisión. Solo quien abrió el turno o Administración puede cerrarlo. El retiro al cierre no puede superar el efectivo contado."),
    ("GET", "/cafeteria/caja/turnos/{turno_id}/corte-x"): ("Corte X (parcial)", "Totales del turno sin cerrarlo (el turno puede estar abierto o cerrado). `formato`: json, csv, xlsx o pdf."),
    ("GET", "/cafeteria/caja/turnos/{turno_id}/corte-z"): ("Corte Z (cierre de turno)", "Documento del cierre; solo si el turno ya está cerrado (si no, 409). `formato`: json, csv, xlsx o pdf."),
    ("GET", "/cafeteria/caja/{sucursal_id}/dia"): ("Resumen del día", "Turnos del día con sus diferencias, saldos pendientes y si el día está cerrado, con historial de cierres y reaperturas."),
    ("POST", "/cafeteria/caja/{sucursal_id}/dia/cierre"): ("Cerrar el día", "Se rechaza si el día ya está cerrado, si aún no llega o si queda algún turno abierto de la sucursal (también uno olvidado de un día anterior)."),
    ("POST", "/cafeteria/caja/{sucursal_id}/dia/reapertura"): ("Reabrir un día cerrado", "Solo el rol gerencia (permiso `reabrir_dia`); exige `motivo` y queda en el historial."),
    ("POST", "/cafeteria/cuentas"): ("Abrir una cuenta", "Cuenta de mesa, para llevar o mostrador. Todo cobro, línea y comanda cuelga de una cuenta."),
    ("POST", "/cafeteria/cuentas/{cuenta_id}/anular"): ("Anular una cuenta vacía", "Solo una cuenta abierta sin consumo ni cobros (total 0): la mesa queda libre. Exige `motivo` (mínimo 5 caracteres) y `Idempotency-Key`; queda auditada. No mueve dinero ni stock; una cuenta con consumo se cancela por unidad y una con cobros se revierte."),
    ("POST", "/cafeteria/cuentas/{cuenta_id}/lineas"): ("Agregar líneas a la cuenta", "Congela el precio y la versión de la receta de cada línea y crea una unidad de consumo por cantidad."),
    ("POST", "/cafeteria/cuentas/{cuenta_id}/comandas"): ("Enviar comanda a cocina", "Envía las unidades registradas a su estación: una comanda por estación y por envío."),
    ("POST", "/cafeteria/cuentas/{cuenta_id}/pagos"): ("Registrar un pago", "Medios: efectivo, tarjeta o transferencia. Solo un pago confirmado reduce el saldo; uno pendiente o rechazado no lo cambia. Una referencia externa no puede repetirse en otro pago."),
    ("POST", "/cafeteria/pagos/{pago_id}/reversa"): ("Revertir un pago", "Exige `motivo`. Solo se revierte un pago confirmado; el pago original no se modifica y la reversa aparece en el corte."),
    ("GET", "/cafeteria/custodia"): ("Efectivo en custodia", "Retiros de caja con su estado (`por_recoger`, `en_custodia`, `depositado`), depósitos y totales."),
    ("POST", "/cafeteria/custodia/retiros/{movimiento_id}/recepcion"): ("Confirmar el efectivo recibido", "Quien custodia (compras, administración, finanzas, gerencia, auditoría) confirma el monto. Si difiere del retirado exige `nota`. Un retiro ya recibido se rechaza."),
    ("POST", "/cafeteria/custodia/depositos"): ("Registrar un depósito bancario", "Reparte el depósito entre retiros en custodia (`aplicaciones`: `movimiento_id` y `monto_clp`). Lleva banco, comprobante y fecha."),
    ("POST", "/cafeteria/custodia/depositos/{deposito_id}/conciliar"): ("Conciliar el depósito con la cartola", "Solo finanzas y gerencia (permiso `conciliar_depositos`): comparan `monto_banco_clp` con el depósito y exigen `referencia_bancaria`; una diferencia exige `nota`."),
    ("GET", "/integraciones/estado"): ("Estado de los conectores", "Por proveedor: modo (`simulado` o `produccion`), circuito y último error. Nunca devuelve secretos."),
    ("PUT", "/integraciones/config/{proveedor}"): ("Configurar un conector", "Guarda las credenciales cifradas con Fernet (AES-128-CBC + HMAC) usando `INTEGRACIONES_MASTER_KEY`, o `PASARELAS_SECRETO_MAESTRO`, o `JWT_SECRET`. Solo se admiten URLs https que no resuelvan a IP privada; en producción además deben estar en la lista de permitidos."),
    ("POST", "/integraciones/probar/{proveedor}"): ("Probar un conector", "Llamada de verificación (3 s de conexión, 10 s de lectura, respuesta máx. 2 MB)."),
    ("POST", "/integraciones/getnet/intent"): ("Crear intención de cobro Getnet", "Encola el cobro en el outbox; idempotente."),
    ("POST", "/integraciones/sii/emitir-boleta"): ("Emitir boleta electrónica (DTE)", "Encola la emisión; en modo simulado no llega al SII."),
    ("POST", "/integraciones/nubox/sincronizar-comprobante"): ("Sincronizar un comprobante con Nubox", "Encola el comprobante contable."),
    ("GET", "/integraciones/outbox"): ("Listar la cola de salida", "Eventos pendientes, enviados o con error, con su número de intentos."),
    ("POST", "/integraciones/outbox/procesar"): ("Procesar la cola de salida", "Despacha hasta 100 eventos pendientes por llamada con reintentos; el circuito de un proveedor se abre tras 5 fallos y espera 60 s."),
    ("POST", "/integraciones/outbox/{outbox_id}/reintentar"): ("Reintentar un evento", "Vuelve a poner un evento fallido en la cola."),
    ("POST", "/integraciones/webhooks/getnet"): ("Webhook de Getnet", "Verifica HMAC, marca de tiempo (máx. 300 s de antigüedad) y nonce; un nonce repetido responde 409. Luego concilia la venta."),
    ("POST", "/api/v1/public/webhooks/pasarelas/{proveedor}"): ("Webhook de pasarela de pago", "Verifica `X-Fadwa-Signature` sobre el cuerpo exacto. Responde 400 proveedor inválido y 403 si la firma falta o es inválida o la pasarela está inactiva; un rechazo no actualiza el último webhook."),
    ("GET", "/api/v1/public/catalog"): ("Carta pública vigente", "Solo la última revisión publicada; sin datos internos ni personales."),
    ("POST", "/api/v1/public/orders"): ("Crear un pedido web", "Idempotente; con límite por IP y por mesa. Devuelve token privado y código de retiro de 5 caracteres."),
    ("GET", "/publico/club/mis-puntos"): ("Consultar puntos del club", "**Sin autenticación**: identifica al socio por celular, RUN o código. Solo límite por IP: ver el issue de seguridad del club."),
}

_MUTACIONES = {"post", "put", "patch", "delete"}


def etiqueta_de(ruta: str) -> tuple[str, str]:
    """Etiqueta y descripción del dominio al que pertenece la ruta (prefijo más largo)."""
    mejor = max((d for d in DOMINIOS if ruta == d[0] or ruta.startswith(d[0] + "/")), key=lambda d: len(d[0]), default=None)
    if mejor is None:
        return "Otros", "Rutas sin dominio asignado."
    return mejor[1], mejor[2]


def _dependencias(dependiente) -> list:
    salida = []
    for d in dependiente.dependencies:
        salida.append(d.call)
        salida.extend(_dependencias(d))
    return salida


# Webhooks: autenticación por firma, no por sesión ni Bearer (ruta → cabeceras que se firman o validan).
FIRMAS: dict[str, str] = {
    "/api/v1/public/webhooks/pasarelas/{proveedor}": "firmaHmacPasarelas",
    "/integraciones/webhooks/getnet": "firmaHmacGetnet",
}


def exige_sesion(ruta) -> bool:
    return comun.requerir_sesion in _dependencias(ruta.dependant)


def exige_bearer_servicio(ruta) -> bool:
    return exigir_bearer_publico in _dependencias(ruta.dependant)


def seguridad_de(ruta: str, metodo: str, api) -> list[dict[str, list]]:
    """Requisito de seguridad de una operación según lo que el código realmente exige."""
    if metodo == "post" and ruta in FIRMAS:
        return [{FIRMAS[ruta]: []}]
    if api is None:
        return []
    if exige_sesion(api):
        return [{"cookieSesion": []}]
    if exige_bearer_servicio(api):
        return [{"bearerServicio": []}]
    return []


def enriquecer(app: FastAPI, esquema: dict[str, Any]) -> dict[str, Any]:
    """Devuelve el esquema OpenAPI de `app` con info, tags, seguridad y errores comunes."""
    esquema["info"] = {
        "title": "Plataforma Fadwa — API",
        "version": VERSION,
        "summary": "ERP y punto de venta de Cafetería Fadwa",
        "description": DESCRIPCION,
        "license": {"name": "Propietaria", "identifier": "LicenseRef-Proprietary"},
    }
    esquema["servers"] = [
        {"url": "/", "description": "Mismo origen: el front reenvía a la API (no hay CORS en el uso normal)"},
    ]
    componentes = esquema.setdefault("components", {})
    componentes["securitySchemes"] = {
        "cookieSesion": {
            "type": "apiKey", "in": "cookie", "name": COOKIE,
            "description": "Sesión opaca HttpOnly emitida por POST /sesion. Las mutaciones exigen además un Origin permitido.",
        },
        "bearerServicio": {
            "type": "http", "scheme": "bearer",
            "description": "Token de servicio del borde (PUBLIC_API_TOKEN). Con EDGE_SHARED_SECRET definido también exige la cabecera X-Fadwa-Edge.",
        },
        "firmaHmacPasarelas": {
            "type": "apiKey", "in": "header", "name": "X-Fadwa-Signature",
            "description": "sha256=<HMAC-SHA256 hexadecimal del cuerpo exacto>, con el secreto de la pasarela de la empresa. También se acepta X-Signature.",
        },
        "firmaHmacGetnet": {
            "type": "apiKey", "in": "header", "name": "X-Getnet-Signature",
            "description": "HMAC-SHA256 del cuerpo, con X-Getnet-Timestamp y X-Getnet-Nonce (anti-repetición); X-Empresa-Id elige la empresa.",
        },
    }
    componentes.setdefault("schemas", {})["Error"] = {
        "type": "object", "required": ["detail"],
        "properties": {"detail": {"description": "Texto del error, o lista de errores de validación.", "anyOf": [
            {"type": "string"}, {"type": "array", "items": {"type": "object"}}]}},
    }
    respuestas = componentes.setdefault("responses", {})
    for codigo, texto in (("401", "Sin sesión, o sesión inválida o vencida."),
                          ("403", "Sin permiso, origen no permitido o falta elevar con segundo factor."),
                          ("409", "Conflicto de estado o de idempotencia."),
                          ("429", "Demasiados intentos; reintentar más tarde.")):
        respuestas["Error" + codigo] = {"description": texto, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}}}

    por_ruta = {(r.path, m.lower()): r for r in routing.iter_route_contexts(app.routes) if r.path and getattr(r, 'dependant', None) is not None
                for m in (r.methods or ())}
    usadas: dict[str, str] = {}
    for ruta, metodos in esquema.get("paths", {}).items():
        for metodo, op in metodos.items():
            if metodo not in {"get", "post", "put", "patch", "delete", "head", "options"}:
                continue
            etiqueta, descripcion = etiqueta_de(ruta)
            usadas[etiqueta] = descripcion
            op["tags"] = [etiqueta]
            api = por_ruta.get((ruta, metodo))
            op["security"] = seguridad_de(ruta, metodo, api)
            con_sesion = op["security"] == [{"cookieSesion": []}]
            op.setdefault("responses", {})
            if con_sesion:
                op["responses"].setdefault("401", {"$ref": "#/components/responses/Error401"})
                op["responses"].setdefault("403", {"$ref": "#/components/responses/Error403"})
            if metodo in _MUTACIONES:
                op["responses"].setdefault("409", {"$ref": "#/components/responses/Error409"})
            if op["security"] and not con_sesion:
                # El webhook de pasarelas responde 403 (no 401) cuando la firma falta o es inválida.
                codigo = "403" if op["security"] == [{"firmaHmacPasarelas": []}] else "401"
                op["responses"].setdefault(codigo, {"$ref": f"#/components/responses/Error{codigo}"})
            if ruta.startswith("/api/v1/public") or ruta == "/sesion":
                op["responses"].setdefault("429", {"$ref": "#/components/responses/Error429"})
            texto = TEXTOS.get((metodo.upper(), ruta))
            if texto:
                op["summary"], op["description"] = texto
            elif not op.get("description"):
                op["description"] = op.get("summary", "")
    esquema["tags"] = [{"name": n, "description": d} for n, d in sorted(usadas.items())]
    return esquema


def instalar(app: FastAPI) -> None:
    """Sustituye `app.openapi` por la versión enriquecida (con caché) y publica la vista protegida."""
    original = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            app.openapi_schema = enriquecer(app, original())
        return app.openapi_schema

    app.openapi = openapi  # type: ignore[method-assign]

    router = APIRouter(tags=["Operación"])

    @router.get("/contrato/openapi.json", summary="Contrato OpenAPI de esta versión",
                description="Solo administración de plataforma, con sesión. Es el mismo documento de docs/api/openapi.json.",
                include_in_schema=False)
    def contrato(sesion=Depends(comun.requerir_sesion)) -> dict:
        if not roles.es_admin_plataforma(getattr(sesion, "rol", None)):
            raise HTTPException(status_code=403, detail="acceso denegado")
        return app.openapi()

    app.include_router(router)
