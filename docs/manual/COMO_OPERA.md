# Cómo opera la plataforma Fadwa

Guía técnica para quien integra, audita o mantiene la plataforma. Todo lo que dice se comprobó contra el código;
donde algo es una decisión pendiente o una limitación, se dice. Complementa:

| Documento | Para qué |
|---|---|
| [`docs/api/openapi.json`](../api/openapi.json) | Contrato máquina-legible (OpenAPI 3.1) de **todas** las operaciones. |
| [`docs/api/REFERENCIA.md`](../api/REFERENCIA.md) | Lo mismo en texto: cada operación con sus parámetros y campos del cuerpo. |
| [`docs/api/VARIABLES.md`](../api/VARIABLES.md) | Cada variable de entorno que el servicio lee, con su valor por defecto. |
| [`contracts/public-api.yaml`](../../contracts/public-api.yaml) | Contrato congelado que consume el borde público (`fadwa-landing`). |
| [`docs/architecture/`](../architecture/README.md) | Diagramas y modelo relacional. |

Los tres archivos de `docs/api/` se **generan desde el código** (`scripts/exportar_openapi.py` y
`scripts/exportar_variables.py`). Una prueba (`servicio/tests/test_contrato_api.py`) falla si se desincronizan.

## 1. Piezas

```
Navegador ──► Front Next.js 16 ──(/api/*, mismo origen)──► API FastAPI ──► PostgreSQL 16
(personal)     rewrites a API_BASE_URL                      servicio/        (migraciones SQL numeradas)
Cliente web ─► fadwa-landing ──(Bearer + X-Fadwa-Edge)────► /api/v1/public/*
Pasarelas/Getnet ──(webhook firmado)──────────────────────► /api/v1/public/webhooks/…, /integraciones/webhooks/getnet
```

* **Front** (`frontend/`): no calcula negocio; solo llama a la API. Proxy `rewrites` de `/api/:path*` hacia
  `API_BASE_URL`, así el navegador habla con un único origen y no hace falta CORS.
* **API** (`servicio/`): monolito modular. Un módulo por dominio en `servicio/cafeteria/`, rutas en
  `servicio/rutas/` y `servicio/cafeteria/rutas_*.py`.
* **Base**: PostgreSQL 16. Las migraciones (`servicio/migraciones/*.sql`) se aplican al arrancar
  (`MIGRAR_AL_ARRANCAR`, activo por defecto) con un candado asesor para que dos instancias no migren a la vez.
* **Procesos de fondo** (si `TAREAS_DE_FONDO` ≠ 0 y no es Vercel): barrido de fidelización, Web Push,
  vigilancia de mercado y el planificador de inteligencia.

## 2. Ciclo de una petición

1. El front arma la petición con `lib/api.js`: cookie (`credentials: 'include'`), `Content-Type: application/json`
   y, en acciones que cambian datos, `Idempotency-Key` y a veces `X-Ocurrido-En`.
2. Middlewares de la API (`servicio/aplicacion.py`), por orden de intención:
   * **CSRF por `Origin`**: en `POST/PUT/PATCH/DELETE`, un `Origin` fuera de `ORIGEN_FRONT`/`ORIGEN_LANDING` →
     `403`; con cookie `sid` y sin `Origin`/`Referer` permitido, un navegador `Sec-Fetch-Site: cross-site` → `403`.
   * **Hora sin conexión** (`X-Ocurrido-En`, solo `POST`): una venta hecha sin internet llega con la hora en que
     ocurrió (RF-062). Un valor inválido → `422 hora_sin_conexion`.
   * **Cabeceras seguras**: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, CSP
     `default-src 'none'`, `Permissions-Policy` sin cámara/micrófono/geolocalización, `Cache-Control: no-store`
     y HSTS cuando `COOKIE_SEGURA=1`.
   * **Observabilidad**: log JSON con `request_id`, método, ruta, estado y milisegundos.
3. **Sesión** (`comun.requerir_sesion`): lee la cookie `sid`, busca la sesión, rechaza con `401` si falta o venció
   (`SESSION_HORAS`, 12 por defecto) y fija el contexto de empresa. Rutas de plataforma exigen segundo factor
   cuando el rol lo requiere.
4. **Permiso** (`Actor.exigir("permiso", empresa, sucursal)`): cada operación pide un permiso concreto; sin él, `403`.
5. **Transacción**: cada comando corre en una transacción; la idempotencia usa un candado asesor por clave.
6. **Respuesta**: JSON. Los errores conocidos tienen forma `{"detail": ...}` (ver §4).

## 3. Acceso, roles y aislamiento

* **Sesión**: `POST /sesion` con `{usuario, clave, totp?}`. Cookie `sid` `HttpOnly`, `Secure` si `COOKIE_SEGURA=1`,
  `SameSite=Lax` por defecto (`COOKIE_SAMESITE`). Si la cuenta tiene segundo factor y falta `totp`: `401` con
  `codigo_totp_requerido`. Un código TOTP no se acepta dos veces. Hay códigos de respaldo (`XXXX-XXXX`).
  Freno de fuerza bruta: 5 intentos fallidos en 5 minutos por par IP+usuario (y por usuario) → `429`.
* **Google**: `GET /auth/google` → callback → si la cuenta exige segundo factor, `POST /auth/google/totp`. Las
  transacciones OAuth y MFA viajan en cookies propias (`oauth_tx`, `mfa_tx`) atadas al navegador que las inició.
* **Roles operativos** (permisos en `servicio/core/permisos.py`): `caja`, `produccion` (cocina), `bodega`,
  `compras`, `supervisor`, `administracion`, `finanzas`, `gerencia`, `auditoria`. Además hay roles de
  plataforma (`super_admin`, `administrador`, `admin_plataforma`) que gestionan accesos; `GET /cafeteria/yo`
  entrega `admin_plataforma` para que el front muestre u oculte el menú de accesos.
* **Aislamiento**: toda consulta lleva `empresa_id` (y `sucursal_id` cuando aplica). El menú del front se
  calcula con `menuPara(roles)` (`frontend/lib/menu.js`), pero **el servidor es quien decide**: ocultar un
  enlace nunca sustituye al permiso.
* **Datos de ejemplo**: el perímetro (`/perimetro`) distingue datos sintéticos de reales; la demo
  (`scripts/demo_local.py`) usa solo sintéticos.

## 4. Convenciones de la API

| Aspecto | Regla |
|---|---|
| Formato | JSON UTF-8. Dinero en **pesos chilenos enteros** (`*_clp`), sin decimales. Fechas de negocio `AAAA-MM-DD`; instantes ISO 8601. |
| Idempotencia | Las acciones que cambian dinero o stock exigen `Idempotency-Key` (sin ella: `400`). El ámbito es `(empresa, usuario, clave)`. Misma clave y mismo cuerpo → se repite la respuesta original. Misma clave y otro cuerpo → `409`. Los campos secretos (`clave`, `totp`, `api_key`…) no entran en el huella del cuerpo. |
| Errores | `{"detail": texto}` o, en validación, `{"detail": [{"loc", "msg", "type"}]}`. `400` falta cabecera · `401` sin sesión · `403` sin permiso/origen · `404` no existe · `409` conflicto de estado · `422` dato inválido · `429` límite · `503` base de datos no disponible. |
| Paginación | No hay un esquema único: las listas largas aceptan `limite`/`desde`/`hasta` según la ruta (ver cada parámetro en `REFERENCIA.md`). `GET …/turnos` acepta hasta 92 días y devuelve como máximo 500. |
| Exportes | `corte-x`/`corte-z` aceptan `formato=json\|csv\|xlsx\|pdf`. |
| Salud | `GET /salud` (proceso), `GET /readiness` (base + migraciones; `503` si no responde), `GET /version`. |

## 5. Flujos de negocio, de punta a punta

### 5.1 Venta → caja → cierre → efectivo

| Paso | Operación | Qué pasa |
|---|---|---|
| 1 | `POST /cafeteria/caja/{sucursal}/turnos` | Abre turno con `fondo_inicial_clp`. Una caja no admite dos abiertos; si el día está cerrado, gerencia debe reabrirlo. |
| 2 | `POST /cafeteria/cuentas` | Abre una cuenta (mesa, mostrador o para llevar). |
| 3 | `POST …/cuentas/{id}/lineas` | Agrega productos; congela precio y versión de receta, y crea una unidad de consumo por cantidad. |
| 4 | `POST …/cuentas/{id}/comandas` | Envía las unidades a su estación: una comanda por estación y por envío. |
| 5 | `POST …/cuentas/{id}/pagos` | Registra el pago (efectivo, tarjeta, transferencia). Solo un pago confirmado baja el saldo. |
| 6 | `POST /cafeteria/pagos/{id}/reversa` | Revierte un pago confirmado con `motivo`; el original no se toca. |
| 7 | `POST …/turnos/{id}/movimientos` | Ingreso, egreso o **retiro** de caja. Un retiro queda `por_recoger` ante un custodio. |
| 8 | `GET …/turnos/{id}/corte-x` | Lectura parcial sin cerrar. |
| 9 | `POST …/turnos/{id}/cierre` | Arqueo: efectivo contado vs esperado. Toda diferencia exige `justificacion`. Puede incluir `retiro_al_cierre`. |
| 10 | `GET …/turnos/{id}/corte-z` | Documento de cierre (solo con el turno cerrado). Imprimible 80 mm/A4, Excel, PDF. |
| 11 | `POST …/caja/{sucursal}/dia/cierre` | Cierra el día; se rechaza con turnos abiertos. Reabrir: `…/dia/reapertura` (solo gerencia, con `motivo`). |
| 12 | `POST /cafeteria/custodia/retiros/{id}/recepcion` | Compras confirma el efectivo recibido; si difiere, `nota`. |
| 13 | `POST /cafeteria/custodia/depositos` | Registra el depósito repartido entre retiros (`aplicaciones`). |
| 14 | `POST …/depositos/{id}/conciliar` | Finanzas o gerencia concilian con la cartola (`monto_banco_clp`, `referencia_bancaria`). |

Estados del efectivo retirado: `por_recoger` → `en_custodia` → `depositado`. La conciliación del depósito:
`pendiente` → `conciliado` o `excepcion`. La pantalla `/efectivo` muestra esos tres tramos y, arriba, los
**cortes X/Z** de cualquier día (hasta 92 días atrás) y turno.

Además del cierre de caja general hay el **cierre estructurado** (`/cafeteria/cierre/*`): planilla del turno,
lectura del voucher Getnet con visión artificial, partidas, personas, propinas y liquidación de terceros.

### 5.2 Bodega, compras y precios
Insumos con lotes (FEFO: primero en vencer, primero en salir), recepción con cuarentena, conteos, mermas,
traslados bodega↔cocina, descongelación por porciones, recetas, reposición con mínimos y nivel ideal, pedidos y
órdenes a proveedores, XML DTE de proveedor y pagos. Rutas: `/cafeteria/inventario/*`,
`/cafeteria/abastecimiento/*`, `/cafeteria/descongelacion/*`, `/cafeteria/correcciones/*`,
`/cafeteria/precios/*`, `/cafeteria/pagos-proveedores/*`.

### 5.3 Fidelización
Club de clientes con puntos y niveles (`/cafeteria/fidelizacion/*`), reglas versionadas (borrador → simulación →
publicación) y un libro de movimientos idempotente. El público consulta sus puntos en `/publico/club/*`.

## 6. Integraciones

Cada conector tiene un **modo**: `simulado` (no sale a internet; es el estado inicial) o `produccion`
(requiere aprobación explícita). `GET /integraciones/estado` muestra el modo, el circuito y el último error de
cada uno; nunca devuelve secretos.

| Integración | Proveedor | Estado | Cómo entra o sale | Variables / permiso |
|---|---|---|---|---|
| Cobro con tarjeta | Getnet | simulado hasta aprobar | Sale: `POST /integraciones/getnet/intent` (outbox). Entra: `POST /integraciones/webhooks/getnet` firmado. | `GETNET_WEBHOOK_SECRET` o credencial cifrada de la empresa |
| Boleta electrónica | SII / DTE | simulado (`EMISION_DTE_REAL_APROBADA`) | Sale: `POST /integraciones/sii/emitir-boleta` (outbox) | — |
| Contabilidad | Nubox | simulado | Sale: `POST /integraciones/nubox/sincronizar-comprobante` | — |
| Remuneraciones | Previred | simulado (`PREVIRED_INTEGRACION_APROBADA`) | `cafeteria/personal_simulado.py` | — |
| Pasarelas de pago | proveedores configurables | por empresa | Entra: `POST /api/v1/public/webhooks/pasarelas/{proveedor}` con `X-Fadwa-Signature: sha256=<hmac>` | `PASARELAS_SECRETO_MAESTRO` cifra las credenciales |
| Inicio de sesión | Google OAuth | activo si hay credenciales | `/auth/google*` | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` |
| Lectura de vouchers y facturas | Google Gemini u otro compatible con OpenAI | activo si hay llave | Sale: `leer-voucher`, `reconocer-documento` | `GEMINI_API_KEY`, o `VISION_PROVEEDOR=openai` + `VISION_API_KEY`, `VISION_URL_BASE`, `VISION_MODELO` |
| Notificaciones | Web Push (VAPID), correo SMTP, WhatsApp | apagadas sin variables | Procesos de fondo | `VAPID_PRIVATE_KEY`, `SMTP_*`, `WHATSAPP_*` |
| Inteligencia comercial | JSON público de Instagram, HikerAPI, Google Places, Chrome sin cabeza + Tesseract | por fuente aprobada | Procesos de fondo y `GET /cafeteria/mercado/*` | `MERCADO_VIGILANCIA`, `HIKERAPI_KEY`, `GOOGLE_PLACES_API_KEY`, `GOOGLE_PLACE_ID_FADWA` |
| Borde público | `fadwa-landing` | activo | Entra: `/api/v1/public/*` con Bearer | `PUBLIC_API_TOKEN`, `EDGE_SHARED_SECRET`, `PUBLIC_*` |

### 6.1 Cómo sale un dato (outbox)
Un comando (p. ej. emitir boleta) **no llama al proveedor**: escribe un evento en la tabla outbox dentro de la
misma transacción del negocio. `POST /integraciones/outbox/procesar` (o el proceso de fondo) despacha hasta 100
eventos por llamada con reintentos; un evento fallido se reintenta con `…/outbox/{id}/reintentar`. Así una caída
del proveedor no pierde ni duplica la venta.

### 6.2 Cliente saliente seguro (`servicio/integraciones/cliente_seguro.py`)
* Solo `https://`; se bloquean hosts locales, IP privadas, de enlace local y de metadatos (anti-SSRF), también
  cuando el nombre resuelve a una IP no pública. En producción la URL debe estar en la lista de permitidos.
* Timeouts de 3 s de conexión y 10 s de lectura; respuesta máxima 2 MB; reintentos; **circuito**: tras 5 fallos
  seguidos del proveedor se abre y espera 60 s.
* Credenciales cifradas con Fernet. La clave sale de `INTEGRACIONES_MASTER_KEY`, o `PASARELAS_SECRETO_MAESTRO`, o
  `JWT_SECRET`; fuera de pruebas y demo, sin ninguna el servicio se niega a cifrar.

### 6.3 Webhooks entrantes
Se autentican por **firma HMAC-SHA256 del cuerpo exacto**, no por cookie. Getnet exige además marca de tiempo
(no más de 300 s de antigüedad) y *nonce* (repetido → `409`). Un webhook de Getnet sin secreto configurado responde `401`.

### 6.4 Inteligencia comercial (gobernanza)
Solo fuentes aprobadas por una persona; sin datos personales; nunca se evaden `401/403/429`; las
recomendaciones **nunca** cambian precios solos. Valoraciones de Google: puntaje y cantidad agregados, retención
30 días y tope diario de consultas (`VALORACION_MAX_CONSULTAS_DIA`, `VALORACION_RETENCION_DIAS`). Detalle en
[`docs/runbooks/vigilancia-mercado.md`](../runbooks/vigilancia-mercado.md).

## 7. Rutas públicas y su superficie de riesgo

Lista completa en `REFERENCIA.md` (las marcadas 🌐, 🔑 y ✍️). Las que **no piden ninguna autenticación**:

| Ruta | Qué expone | Defensa actual |
|---|---|---|
| `GET /salud`, `/readiness`, `/version` | Estado del proceso, número de migraciones, versión | ninguna necesaria |
| `POST /sesion`, `DELETE /sesion` | Inicio y cierre de sesión | freno de 5 intentos / 5 min |
| `/auth/google*` | Flujo OAuth | `oauth_tx` atada al navegador |
| `GET /publico/club/mis-puntos`, `POST /publico/club/consentimiento` | Ficha del socio (nombre, saldo, cartola, teléfono enmascarado) y su consentimiento de WhatsApp | **solo límite por IP**; se identifica con celular, RUN o código |
| `GET /publico/eventos` | Eventos públicos | límite por IP |

⚠️ **Hallazgo abierto**: las dos rutas del club permiten a cualquiera que conozca un celular, RUN o código de socio
leer esa ficha y cambiar su consentimiento. Es una decisión de producto (verificar al cliente con un código por
WhatsApp/SMS) y está registrada como issue de seguridad.

## 8. Despliegue y operación

* `main` es la rama de producción; no hay PR ni CI de GitHub (decisión del dueño). La red de seguridad es local:
  `scripts/verificar.sh` (`--rapido`, `--completo`, `--e2e`, `--e2e-completo`) y el gancho `pre-push`.
* Railway (ver `docs/despliegue-railway.md`); migraciones al arrancar. Staging y producción corren con `COOKIE_SEGURA=1`,
  por lo que `/docs`, `/redoc` y `/openapi.json` **están apagados**; el contrato vive en `docs/api/` y, con
  sesión de administración de plataforma, en `GET /contrato/openapi.json`.
* Variables: ver [`VARIABLES.md`](../api/VARIABLES.md). Secretos solo en el servidor; `NEXT_PUBLIC_*` es público.
* Respaldo y restauración, puesta en marcha de caja y demás procedimientos: [`docs/runbooks/`](../runbooks/README.md).

## 9. Cómo mantener este contrato

1. Cambió una ruta o un modelo → `python scripts/exportar_openapi.py` y commitear `docs/api/`.
2. Cambió una variable de entorno → `python scripts/exportar_variables.py`.
3. Ruta nueva → asignarle dominio en `servicio/contrato_api.py` (`DOMINIOS`). La prueba falla si cae en "Otros".
4. Una operación de dinero o acceso merece resumen y explicación a mano en `contrato_api.TEXTOS`.
5. `scripts/verificar.sh` ejecuta `--revisar` de ambos exportadores.
