# Referencia de la API (generada)

> Generado desde el código por `scripts/exportar_openapi.py` · versión 0.18.0 · OpenAPI 3.1.0 · **466 operaciones**. No editar a mano: el contrato máquina-legible es [`openapi.json`](openapi.json). La explicación de cómo opera la plataforma está en [`../manual/COMO_OPERA.md`](../manual/COMO_OPERA.md).

Convenciones: 🔒 sesión (cookie `sid`) · 🔑 token de servicio del borde (Bearer) · ✍️ firma HMAC del cuerpo · 🌐 sin autenticación. Las mutaciones llevan `Idempotency-Key`. Los permisos finos (rol y sucursal) los aplica el servidor; esta referencia no los lista porque dependen del rol de cada sesión.

## Índice

- [Bodega e inventario](#bodega-e-inventario) — 42 operaciones
- [Caja](#caja) — 14 operaciones
- [Carta y catálogo](#carta-y-catálogo) — 39 operaciones
- [Cierre de caja](#cierre-de-caja) — 17 operaciones
- [Compras y abastecimiento](#compras-y-abastecimiento) — 56 operaciones
- [Configuración](#configuración) — 2 operaciones
- [Contabilidad](#contabilidad) — 8 operaciones
- [Crédito y cobranza](#crédito-y-cobranza) — 9 operaciones
- [Efectivo y depósitos](#efectivo-y-depósitos) — 4 operaciones
- [Fidelización](#fidelización) — 23 operaciones
- [Financiamiento](#financiamiento) — 7 operaciones
- [Integraciones](#integraciones) — 10 operaciones
- [Inteligencia comercial](#inteligencia-comercial) — 72 operaciones
- [Inteligencia interna](#inteligencia-interna) — 18 operaciones
- [Operación](#operación) — 10 operaciones
- [Pasarelas de pago](#pasarelas-de-pago) — 10 operaciones
- [Personal](#personal) — 5 operaciones
- [Promociones y experimentos](#promociones-y-experimentos) — 17 operaciones
- [Público](#público) — 9 operaciones
- [Salón y pedidos](#salón-y-pedidos) — 13 operaciones
- [Seguridad](#seguridad) — 8 operaciones
- [Sesión y acceso](#sesión-y-acceso) — 29 operaciones
- [Sucursales](#sucursales) — 42 operaciones
- [Webhooks de pasarelas](#webhooks-de-pasarelas) — 2 operaciones

## Bodega e inventario

Descongelación de lotes y porciones.

### 🔒 `GET /bodega/catalogo-carga`

Catalogo Para Carga

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 64) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /bodega/confirmar-documento`

Confirmar Doc

Respuestas: 200, 401, 403, 409

### 🔒 `POST /bodega/importar-csv/{tipo}`

Importar Csv

JSON `{csv_texto, dry_run, sucursal_id}` o multipart (`.csv` / `.xlsx` + `sucursal_id` + `dry_run`).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `tipo` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /bodega/plantilla-csv/{tipo}`

Descargar Plantilla

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `tipo` | path | string | sí |  |
| `sucursal_id` | query | string (mín. largo 1; máx. largo 64) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /bodega/plantilla-xlsx/{tipo}`

Descargar Plantilla Xlsx

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `tipo` | path | string | sí |  |
| `sucursal_id` | query | string (mín. largo 1; máx. largo 64) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /bodega/reconocer-documento`

Reconocer Doc

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `archivo` | string | sí | Archivo |
| `sucursal_id` | string | sí | Sucursal Id |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/correcciones/facturas/{factura_id}`

Corregir Importe

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `factura_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nuevo_clp` | integer (mín. 0.0; máx. 10000000000.0) | sí | Nuevo Clp |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/correcciones/recepciones/{recepcion_id}/lineas/{linea}`

Corregir Recepcion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `recepcion_id` | path | string | sí |  |
| `linea` | path | integer | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nueva` | number (mín. 0.0; máx. 100000000.0) \| string | sí | Nueva |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/correcciones/{sucursal_id}`

Por Corregir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `dias` | query | integer (mín. 1; máx. 180) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/correcciones/{sucursal_id}/historial`

Historial

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string | no |  |
| `hasta` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/correcciones/{sucursal_id}/historial.csv`

Planilla

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string | no |  |
| `hasta` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/descongelacion/lotes/{lote_id}/condicion`

Definir Condicion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `lote_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `condicion` | string (patrón ^(ambiente|refrigerado|congelado)$) | sí | Condicion |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/descongelacion/{descongelacion_id}/cierre`

Cerrar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `descongelacion_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `estado` | string (patrón ^(usada|descartada)$) | sí | Estado |
| `motivo` | null \| string (máx. largo 300) | no | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/descongelacion/{sucursal_id}/insumos/{insumo_id}`

Estado

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `insumo_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/descongelacion/{sucursal_id}/insumos/{insumo_id}/propuesta`

Propuesta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `insumo_id` | path | string | sí |  |
| `demanda` | query | integer (mín. 0; máx. 100000) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/descongelacion/{sucursal_id}/lotes/{lote_id}`

Descongelar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `lote_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `porciones` | integer (mín. 1.0; máx. 10000.0) | sí | Porciones |
| `plazo_horas` | integer (mín. 1.0; máx. 720.0) | sí | Plazo Horas |
| `modo` | string (patrón ^(simulado|real)$) | no | Modo Por defecto `"simulado"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/inventario/bajas/{baja_id}/pdf`

Baja Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `baja_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/inventario/insumos/{insumo_id}/guardado`

Configurar Guardado

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `insumo_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `guardado` | boolean | sí | Guardado |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/inventario/traslados/{traslado_id}/anulacion`

Anular Traslado

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `traslado_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/inventario/traslados/{traslado_id}/pdf`

Traslado Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `traslado_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}`

Inventario

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/inventario/{sucursal_id}/bajas`

Dar De Baja

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `ubicacion_id` | string (mín. largo 1; máx. largo 80) | sí | Ubicacion Id |
| `insumo_id` | string (mín. largo 1; máx. largo 80) | sí | Insumo Id |
| `cantidad` | number (máx. 100000000.0) \| string | sí | Cantidad |
| `tipo` | string (patrón ^(vencido|danado|vencimiento|rotura|preparacion|cortesia)$) | sí | Tipo |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/diferencias/{anio}/{mes}`

Diferencias

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `anio` | path | integer | sí |  |
| `mes` | path | integer | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/kardex/{insumo_id}`

Kardex

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `insumo_id` | path | string | sí |  |
| `desde` | query | null \| string | no |  |
| `hasta` | query | null \| string | no |  |
| `formato` | query | string (patrón ^(json|csv|xlsx|pdf)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/inventario/{sucursal_id}/leer-conteo`

Leer Conteo Foto

Lee una foto/PDF de hoja de conteo y sugiere cantidades por insumo.

No registra el conteo: solo prellena la pantalla para validar y guardar.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `archivo` | string | sí | Archivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/movimientos`

Movimientos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string | no |  |
| `hasta` | query | null \| string | no |  |
| `ubicacion` | query | null \| string | no |  |
| `insumo` | query | null \| string | no |  |
| `tipo` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/inventario/{sucursal_id}/produccion`

Producir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `producto_id` | string (mín. largo 1; máx. largo 80) | sí | Producto Id |
| `cantidad` | number (máx. 100000000.0) \| string | sí | Cantidad |
| `ubicacion_id` | null \| string (máx. largo 80) | no | Ubicacion Id |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/reportes/diferencias/{anio}/{mes}.csv`

Planilla Diferencias

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `anio` | path | integer | sí |  |
| `mes` | path | integer | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/reportes/inventario.csv`

Planilla Inventario

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/reportes/inventario.pdf`

Planilla Inventario Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/reportes/inventario.xlsx`

Planilla Inventario Xlsx

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/reportes/movimientos.csv`

Planilla Movimientos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string | no |  |
| `hasta` | query | null \| string | no |  |
| `ubicacion` | query | null \| string | no |  |
| `insumo` | query | null \| string | no |  |
| `tipo` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/reportes/movimientos.pdf`

Planilla Movimientos Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string | no |  |
| `hasta` | query | null \| string | no |  |
| `ubicacion` | query | null \| string | no |  |
| `insumo` | query | null \| string | no |  |
| `tipo` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inventario/{sucursal_id}/reportes/movimientos.xlsx`

Planilla Movimientos Xlsx

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string | no |  |
| `hasta` | query | null \| string | no |  |
| `ubicacion` | query | null \| string | no |  |
| `insumo` | query | null \| string | no |  |
| `tipo` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/inventario/{sucursal_id}/traslados`

Trasladar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `insumo_id` | string (mín. largo 1; máx. largo 80) | sí | Insumo Id |
| `cantidad` | number (máx. 100000000.0) \| string | sí | Cantidad |
| `origen_id` | null \| string (máx. largo 80) | no | Origen Id |
| `destino_id` | null \| string (máx. largo 80) | no | Destino Id |
| `en_envases` | boolean | no | En Envases Por defecto `false`. |
| `nota` | null \| string (máx. largo 300) | no | Nota |
| `excepcional` | boolean | no | Excepcional Por defecto `false`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/unidades/{unidad_id}/baja`

Dar De Baja

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `unidad_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/unidades/{unidad_id}/cancelacion`

Cancelar Unidad

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `unidad_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/unidades/{unidad_id}/entrega`

Confirmar Entrega

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `unidad_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/unidades/{unidad_id}/preparada`

Marcar Preparada

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `unidad_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /core/stock/bodegas`

Listar Bodegas Stock

Bodegas compartidas del core (#358): bodega_principal, minibar y cafetería.

Respuestas: 200, 401, 403

### 🔒 `GET /core/stock/reposicion`

Reporte Stock Reposicion

Reporte transversal de stock y sugerencias de reposición (#358).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `bodega` | query | null \| string (patrón ^(bodega_principal|minibar|cafeteria)$) | no |  |
| `categoria` | query | null \| string (patrón ^(minibar|cafeteria|servicio|extra)$) | no |  |
| `solo_alertas` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /core/stock/transferencias`

Transferir Stock Core

Endpoint core de transferencia entre bodegas compartido por hotel y cafetería (#358).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `origen` | string (uno de: `bodega_principal`, `minibar`, `cafeteria`) | sí | Origen |
| `destino` | string (uno de: `bodega_principal`, `minibar`, `cafeteria`) | sí | Destino |
| `cantidad` | integer (máx. 100000.0) | sí | Cantidad |
| `motivo` | string (mín. largo 3; máx. largo 200) | no | Motivo Por defecto `"reposición interna"`. |
| `producto_id` | string (mín. largo 3; máx. largo 60) | sí | Producto Id |

Respuestas: 200, 401, 403, 409, 422


## Caja

Turnos, movimientos, cobros, cortes X/Z, cierre de día.

### 🔒 `GET /cafeteria/caja/turnos/{turno_id}`

Detalle de un turno

Movimientos, totales por medio de pago y diferencia de arqueo si ya cerró.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/caja/turnos/{turno_id}/cierre`

Cerrar el turno con arqueo

Compara lo contado con lo esperado. Toda diferencia exige `justificacion`; sobre la tolerancia el cierre queda para revisión. Solo quien abrió el turno o Administración puede cerrarlo. El retiro al cierre no puede superar el efectivo contado.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `arqueo` | object | sí | Arqueo |
| `declarado` | Declarado | no |  |
| `justificacion` | null \| string (máx. largo 1000) | no | Justificacion |
| `retiro_al_cierre` | RetiroCierre \| null | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/caja/turnos/{turno_id}/corte-x`

Corte X (parcial)

Totales del turno sin cerrarlo (el turno puede estar abierto o cerrado). `formato`: json, csv, xlsx o pdf.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |
| `formato` | query | string (patrón ^(json|csv|xlsx|pdf)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/caja/turnos/{turno_id}/corte-z`

Corte Z (cierre de turno)

Documento del cierre; solo si el turno ya está cerrado (si no, 409). `formato`: json, csv, xlsx o pdf.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |
| `formato` | query | string (patrón ^(json|csv|xlsx|pdf)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/caja/turnos/{turno_id}/movimientos`

Registrar ingreso, egreso o retiro de caja

Un retiro entrega el efectivo a un custodio (`custodio_receptor`); queda `por_recoger` hasta que compras confirme la recepción.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `tipo` | string (uno de: `ingreso`, `egreso`, `retiro`) | sí | Tipo |
| `monto_clp` | integer (máx. 1000000000.0) | sí | Monto Clp |
| `motivo` | string (mín. largo 3; máx. largo 500) | sí | Motivo |
| `respaldo` | null \| string (máx. largo 120) | no | Respaldo |
| `custodio_receptor` | null \| string (máx. largo 120) | no | Custodio Receptor |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/caja/{sucursal_id}/clientes`

Buscar Clientes

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `q` | query | string (mín. largo 2; máx. largo 80) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/caja/{sucursal_id}/dia`

Resumen del día

Turnos del día con sus diferencias, saldos pendientes y si el día está cerrado, con historial de cierres y reaperturas.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `fecha` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/caja/{sucursal_id}/dia/cierre`

Cerrar el día

Se rechaza si el día ya está cerrado, si aún no llega o si queda algún turno abierto de la sucursal (también uno olvidado de un día anterior).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `fecha` | string (date) | sí | Fecha |
| `observacion` | null \| string (máx. largo 1000) | no | Observacion |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/caja/{sucursal_id}/dia/reapertura`

Reabrir un día cerrado

Solo el rol gerencia (permiso `reabrir_dia`); exige `motivo` y queda en el historial.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `fecha` | string (date) | sí | Fecha |
| `motivo` | string (mín. largo 10; máx. largo 1000) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/caja/{sucursal_id}/estado`

Estado de la caja

Turno abierto de la sucursal (si lo hay) y su arqueo en curso.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `caja` | query | string (máx. largo 40) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/caja/{sucursal_id}/productos-rapidos`

Productos Rapidos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `limite` | query | integer (mín. 1; máx. 30) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/caja/{sucursal_id}/turnos`

Listar turnos por fecha de negocio

`desde` y `hasta` (AAAA-MM-DD, por defecto hoy); máximo 92 días y 500 turnos. Cada turno trae sus totales.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string | no |  |
| `hasta` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/caja/{sucursal_id}/turnos`

Abrir turno de caja

Registra el fondo inicial. Una caja no puede tener dos turnos abiertos; si el día ya se cerró, Gerencia debe reabrirlo antes. Idempotente por `Idempotency-Key`.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `fondo_inicial_clp` | integer (mín. 0.0; máx. 1000000000.0) | sí | Fondo Inicial Clp |
| `nota` | null \| string (máx. largo 500) | no | Nota |
| `caja` | string (mín. largo 1; máx. largo 40) | no | Caja Por defecto `"principal"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/pagos/{pago_id}/reversa`

Revertir un pago

Exige `motivo`. Solo se revierte un pago confirmado; el pago original no se modifica y la reversa aparece en el corte.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `pago_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422


## Carta y catálogo

Precios y su historial.

### 🔒 `GET /cafeteria/catalogo/ciclo-vida/candidatos`

Candidatos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `ventana_dias` | query | integer (mín. 1; máx. 3650) | no |  |
| `tipo_item` | query | null \| string (patrón ^(producto|insumo)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/catalogo/ciclo-vida/historial`

Historial

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `tipo_item` | query | null \| string (patrón ^(producto|insumo)$) | no |  |
| `item_id` | query | null \| string (máx. largo 80) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/catalogo/ciclo-vida/propuestas`

Proponer

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `tipo_item` | string (patrón ^(producto|insumo)$) | sí | Tipo Item |
| `item_id` | string (mín. largo 1; máx. largo 80) | sí | Item Id |
| `clasificacion` | string (patrón ^(temporal|discontinuado)$) | sí | Clasificacion |
| `justificacion` | string (mín. largo 5; máx. largo 300) | sí | Justificacion |
| `ventana_dias` | integer (mín. 1.0; máx. 3650.0) | no | Ventana Dias Por defecto `90`. |
| `alcance_bloqueo` | null \| string (patrón ^(ventas|compras|ambos)$) | no | Alcance Bloqueo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/catalogo/ciclo-vida/propuestas/{propuesta_id}/decision`

Decidir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `propuesta_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `aprobar` | boolean | sí | Aprobar |
| `motivo` | string (mín. largo 5; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/catalogo/ciclo-vida/reactivaciones`

Reactivar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `tipo_item` | string (patrón ^(producto|insumo)$) | sí | Tipo Item |
| `item_id` | string (mín. largo 1; máx. largo 80) | sí | Item Id |
| `motivo` | string (mín. largo 5; máx. largo 300) | sí | Motivo |
| `sucursales` | lista de string \| null | no | Sucursales |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/catalogo/publicar`

Publicar Catalogo Publico

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/modificadores`

Listar Modificadores

Los extras (leche de avena, shot extra…) con su precio, su receta y los productos donde se ofrecen. Solo quien publica productos.

Respuestas: 200, 401, 403

### 🔒 `PUT /cafeteria/modificadores/{modificador_id}`

Definir Modificador

Crea o actualiza un extra. Cuerpo: {nombre, precio_extra_clp, receta?: [{modo, insumo_id, cantidad, reemplaza_insumo_id}], productos?: [id], activo?, orden?}.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `modificador_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/precios/{sucursal_id}`

Comparacion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/precios/{sucursal_id}/comparacion.csv`

Comparacion Csv

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/precios/{sucursal_id}/cotizaciones`

Registrar Cotizacion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `proveedor_id` | string (mín. largo 1; máx. largo 80) | sí | Proveedor Id |
| `insumo_id` | string (mín. largo 1; máx. largo 80) | sí | Insumo Id |
| `precio_clp` | number (máx. 1000000000.0) \| string | sí | Precio Clp |
| `contenido` | number (máx. 100000000.0) \| string | sí | Contenido |
| `fecha` | string (date) | sí | Fecha |
| `incluye_iva` | boolean | no | Incluye Iva Por defecto `false`. |
| `vigente_hasta` | null \| string (date) | no | Vigente Hasta |
| `nota` | null \| string (máx. largo 300) | no | Nota |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/precios/{sucursal_id}/insumos/{insumo_id}`

Detalle

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `insumo_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/precios/{sucursal_id}/referencias`

Registrar Referencia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `insumo_id` | string (mín. largo 1; máx. largo 80) | sí | Insumo Id |
| `comercio` | string (mín. largo 1; máx. largo 120) | sí | Comercio |
| `producto` | string (mín. largo 1; máx. largo 200) | sí | Producto |
| `precio_clp` | number (máx. 1000000000.0) \| string | sí | Precio Clp |
| `contenido` | number (máx. 100000000.0) \| string | sí | Contenido |
| `tipo_precio` | string (mín. largo 1; máx. largo 20) | sí | Tipo Precio |
| `fecha_consulta` | string (date) | sí | Fecha Consulta |
| `incluye_iva` | boolean | no | Incluye Iva Por defecto `true`. |
| `fuente` | null \| string (máx. largo 300) | no | Fuente |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/productos/{producto_id}/variantes/{variante_id}/receta`

Receta De Variante

Receta vigente de un tamaño (en la unidad base de cada insumo); sin receta propia, `rev` es null y se usa la del producto.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `producto_id` | path | string | sí |  |
| `variante_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `PUT /cafeteria/productos/{producto_id}/variantes/{variante_id}/receta`

Definir Receta De Variante

Define la receta COMPLETA de un tamaño: lo que se descuenta del inventario al venderlo. Cuerpo: {"receta": {insumo_id: cantidad}}.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `producto_id` | path | string | sí |  |
| `variante_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/simulacion-precios/{simulacion_id}`

Ver

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `simulacion_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/simulacion-precios/{simulacion_id}/decision`

Decidir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `simulacion_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `decision` | string (patrón ^(aprobada|rechazada)$) | sí | Decision |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/simulacion-precios/{sucursal_id}/productos/{producto_id}`

Simular

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `producto_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `escenarios` | lista de Escenario | sí | Escenarios |
| `costo_variable_neto_clp` | integer (mín. 0.0; máx. 100000000.0) \| null | no | Costo Variable Neto Clp |
| `elasticidad` | null \| number (mín. -10.0; máx. 0.0) \| string | no | Elasticidad |
| `benchmark_neto_clp` | integer (mín. 1.0; máx. 100000000.0) \| null | no | Benchmark Neto Clp |
| `vigencia_dias` | integer (mín. 1.0; máx. 90.0) | no | Vigencia Dias Por defecto `14`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/simulacion-precios/{sucursal_id}/productos/{producto_id}`

Listar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `producto_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /carta/plantilla-atril`

Obtener Plantilla Atril

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `PUT /carta/plantilla-atril`

Guardar Plantilla Atril

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /carta/plantilla-atril/generar-arte`

Generar Arte Atril

Genera arte editorial (Gemini si hay clave; si no, SVG vectorial Fadwa). Tope 20/día por local.

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /hotel/productos/cuentas-por-pagar`

Listar Cuentas Por Pagar

#402 / PUR-004: cuentas por pagar de facturas de proveedor con historial append-only.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `estado` | query | string (patrón ^(pendientes|abierta|parcial|pagada|anulada|todos)$) | no |  |
| `emisor_rut` | query | null \| string (máx. largo 20) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /hotel/productos/cuentas-por-pagar/{cxp_id}/pagos`

Registrar Pago Cuenta Por Pagar

#402 / PUR-004: abono o pago a proveedor sobre una cuenta por pagar (append-only e idempotente).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cxp_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `monto_clp` | integer (máx. 10000000000.0) | sí | Monto Clp |
| `medio` | string (uno de: `transferencia`, `efectivo`, `cheque`, `tarjeta`) | no | Medio Por defecto `"transferencia"`. |
| `comprobante` | null \| string (máx. largo 60) | no | Comprobante |
| `motivo` | null \| string (máx. largo 200) | no | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /hotel/productos/documentos/{documento_id}/aplicar-nota-credito`

Aplicar Nota Credito Proveedor

#402 / PUR-004: vincula una NC de proveedor (DTE 61) a su factura cargada,
rebajando stock (0055) y cuenta por pagar de forma append-only e idempotente.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `documento_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `factura_id` | string (patrón ^DOC-[a-f0-9]{12,32}$) | sí | Factura Id |
| `lineas_stock` | lista de LineaNotaCreditoStockIn | no | Lineas Stock |
| `monto_rebaja_clp` | integer (mín. 0.0; máx. 10000000000.0) \| null | no | Monto Rebaja Clp |
| `motivo` | null \| string (máx. largo 200) | no | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /hotel/productos/equivalencias`

Listar Equivalencias

Respuestas: 200, 401, 403

### 🔒 `PUT /hotel/productos/equivalencias/{equivalencia_id}`

Cambiar Equivalencia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `equivalencia_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `producto_id` | null \| string (patrón ^PRD-[A-Za-z0-9]{1,40}$) | no | Producto Id |
| `unidades_por_paquete` | integer (mín. 1.0; máx. 10000.0) \| null | no | Unidades Por Paquete |
| `nota` | null \| string (máx. largo 120) | no | Nota |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `DELETE /hotel/productos/equivalencias/{equivalencia_id}`

Eliminar Equivalencia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `equivalencia_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /productos`

Listar Productos

Búsqueda incremental por palabra y filtro por categoría (#357).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `texto` | query | null \| string (máx. largo 80) | no |  |
| `categoria` | query | null \| string (patrón ^(minibar|cafeteria|servicio|extra)$) | no |  |
| `inactivos` | query | boolean | no |  |
| `codigo` | query | null \| string (máx. largo 60) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /productos`

Crear Producto

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 2; máx. largo 120) | sí | Nombre |
| `categoria` | string (uno de: `minibar`, `cafeteria`, `servicio`, `extra`) | sí | Categoria |
| `precio_clp` | integer (máx. 100000000.0) | sí | Precio Clp |
| `controla_stock` | boolean | no | Controla Stock Por defecto `false`. |
| `stock` | integer (mín. 0.0; máx. 1000000.0) | no | Stock Por defecto `0`. |
| `stock_minimo` | integer (mín. 0.0; máx. 1000000.0) | no | Stock Minimo Por defecto `0`. |
| `codigo` | null \| string (patrón ^[A-Za-z0-9._/-]{1,60}$) | no | Codigo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /productos/bodegas`

Listar Bodegas Stock

Bodegas compartidas del core (#358): bodega_principal, minibar y cafetería.

Respuestas: 200, 401, 403

### 🔒 `POST /productos/importacion`

Confirmar Importacion

Crea productos y suma stock en una sola transacción. Una factura
(emisor + tipo + folio, leídos del XML en el servidor) se carga una vez.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `origen` | string (uno de: `factura_xml`, `planilla`, `lector`) | sí | Origen |
| `xml` | null \| string (máx. largo 1500000) | no | Xml |
| `lineas` | lista de LineaImportacionIn | sí | Lineas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /productos/importacion/vista-previa`

Vista Previa Importacion

Lee la fuente y empareja cada línea con el catálogo. No escribe nada.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `origen` | string (uno de: `factura_xml`, `planilla`, `lector`, `foto`) | sí | Origen |
| `xml` | null \| string (máx. largo 1500000) | no | Xml |
| `lineas` | lista de LineaLeidaIn \| null | no | Lineas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /productos/importaciones`

Historial Importaciones

Respuestas: 200, 401, 403

### 🔒 `GET /productos/reposicion`

Reporte Stock Reposicion

Reporte transversal de stock y sugerencias de reposición (#358).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `bodega` | query | null \| string (patrón ^(bodega_principal|minibar|cafeteria)$) | no |  |
| `categoria` | query | null \| string (patrón ^(minibar|cafeteria|servicio|extra)$) | no |  |
| `solo_alertas` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `PUT /productos/{producto_id}`

Cambiar Producto

Cambia nombre, categoría, precio, activo o control de stock. Los cargos
ya asentados conservan su precio (#357, criterio 2).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `producto_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | null \| string (mín. largo 2; máx. largo 120) | no | Nombre |
| `categoria` | null \| string (uno de: `minibar`, `cafeteria`, `servicio`, `extra`) | no | Categoria |
| `precio_clp` | integer (máx. 100000000.0) \| null | no | Precio Clp |
| `activo` | boolean \| null | no | Activo |
| `controla_stock` | boolean \| null | no | Controla Stock |
| `stock_minimo` | integer (mín. 0.0; máx. 1000000.0) \| null | no | Stock Minimo |
| `codigo` | null \| string (patrón ^[A-Za-z0-9._/-]{1,60}$) | no | Codigo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /productos/{producto_id}/movimientos`

Movimientos Stock

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `producto_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /productos/{producto_id}/stock`

Ajustar Stock

Reposición (+) o merma (−) con motivo; el stock nunca queda negativo.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `producto_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `delta` | integer (mín. -100000.0; máx. 100000.0) | sí | Delta |
| `motivo` | string (mín. largo 3; máx. largo 200) | sí | Motivo |
| `bodega_codigo` | null \| string (uno de: `bodega_principal`, `minibar`, `cafeteria`) | no | Bodega Codigo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /productos/{producto_id}/transferencia`

Transferir Stock Producto

Transfiere unidades entre bodegas (ej. bodega_principal → minibar o cafetería).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `producto_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `origen` | string (uno de: `bodega_principal`, `minibar`, `cafeteria`) | sí | Origen |
| `destino` | string (uno de: `bodega_principal`, `minibar`, `cafeteria`) | sí | Destino |
| `cantidad` | integer (máx. 100000.0) | sí | Cantidad |
| `motivo` | string (mín. largo 3; máx. largo 200) | no | Motivo Por defecto `"reposición interna"`. |

Respuestas: 200, 401, 403, 409, 422


## Cierre de caja

Planilla de cierre, voucher Getnet, propinas, conciliación.

### 🔒 `PUT /cafeteria/cierre/conceptos/{concepto_id}`

Definir Concepto

Crea o cambia un ítem del cierre. Gerencia y Administración.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `concepto_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 1; máx. largo 60) | sí | Nombre |
| `grupo` | null \| string | no | Grupo |
| `naturaleza` | null \| string | no | Naturaleza |
| `rol` | null \| string | no | Rol |
| `con_cantidad` | boolean \| null | no | Con Cantidad |
| `orden` | integer (mín. 0.0; máx. 1000.0) \| null | no | Orden |
| `activo` | boolean \| null | no | Activo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/cierre/lectura-voucher`

Estado Lectura

¿Está activa la lectura automática del voucher? (depende del proveedor de visión configurado)

Respuestas: 200, 401, 403

### 🔒 `PUT /cafeteria/cierre/plantillas/{tipo}`

Definir Plantilla

Papel, copias, textos y secciones del documento. Gerencia y Administración.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `tipo` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `PUT /cafeteria/cierre/productos/{producto_id}/titular`

Asignar Titular

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `producto_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `titular_id` | string (mín. largo 2; máx. largo 40) | sí | Titular Id |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `PUT /cafeteria/cierre/titulares/{titular_id}`

Definir Titular

Crea o cambia un titular de venta: nombre, si es propio o de un tercero, IVA y documento. Gerencia y Administración.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `titular_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 1; máx. largo 80) | sí | Nombre |
| `tipo` | null \| string | no | Tipo |
| `afecta_iva` | boolean \| null | no | Afecta Iva |
| `documento` | null \| string (máx. largo 200) | no | Documento |
| `activo` | boolean \| null | no | Activo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/cierre/turnos/{turno_id}`

Estado

El cierre del turno por bloques: efectivo, tarjeta (voucher), transferencias, Fundación, propinas, personas y validaciones.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/cierre/turnos/{turno_id}/evidencias`

Subir Evidencia

Guarda el voucher o el comprobante tal como llega (foto o PDF, hasta 10 MB). No se modifica nunca.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `archivo` | string | sí | Archivo |
| `tipo` | string | sí | Tipo |
| `nota` | null \| string | no | Nota |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/cierre/turnos/{turno_id}/evidencias/{evidencia_id}`

Ver Evidencia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |
| `evidencia_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/cierre/turnos/{turno_id}/leer-voucher`

Leer Voucher

Guarda el voucher de Getnet tal cual y lo lee con el proveedor de visión: devuelve montos SUGERIDOS (no entran al cierre hasta confirmarlos).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `archivo` | string | sí | Archivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `PUT /cafeteria/cierre/turnos/{turno_id}/partidas`

Partidas

Anota o corrige montos del cierre. Corregir un monto ya anotado exige `nota` (queda el historial).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `partidas` | lista de object | sí | Partidas |
| `nota` | null \| string (máx. largo 500) | no | Nota |
| `origen` | string | no | Origen Por defecto `"manual"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `PUT /cafeteria/cierre/turnos/{turno_id}/personas`

Personas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario_ids` | lista de string | sí | Usuario Ids |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/cierre/{sucursal_id}/conceptos`

Conceptos

Los ítems del cierre de la empresa (crédito, débito, propinas, Fundación…).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `todos` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/cierre/{sucursal_id}/personal`

Personal

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/cierre/{sucursal_id}/plantillas/{tipo}`

Plantilla

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `tipo` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/cierre/{sucursal_id}/propinas`

Propinas

Propinas del mes: lo contado por turno repartido entre las personas de ese turno.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mes` | query | string (patrón ^\d{4}-(0[1-9]|1[0-2])$) | sí |  |
| `formato` | query | string (patrón ^(json|csv)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/cierre/{sucursal_id}/terceros`

Liquidacion

Liquidación del mes de un tercero (la Fundación): lo recaudado por producto y por día, para rendirle.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `titular_id` | query | string (mín. largo 2; máx. largo 40) | sí |  |
| `mes` | query | string (patrón ^\d{4}-(0[1-9]|1[0-2])$) | sí |  |
| `formato` | query | string (patrón ^(json|csv)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/cierre/{sucursal_id}/titulares`

Titulares

Los titulares de venta (Fadwa, la Fundación…) y a quién pertenece cada producto.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `todos` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422


## Compras y abastecimiento

Pagos a proveedores.

### 🔒 `POST /cafeteria/abastecimiento/conteos/{conteo_id}/resolucion`

Resolver Conteo

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `conteo_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/diferencias`

Diferencias

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/abastecimiento/diferencias/{diferencia_id}/aprobacion`

Aprobar Diferencia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `diferencia_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/diferencias/{diferencia_id}/asociacion`

Asociar Item

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `diferencia_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/facturas`

Registrar Factura

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/facturas`

Facturas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor_id` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/facturas/xml`

Registrar Factura Xml

`contenido_base64`: el XML del SII; `equivalencias`: ítem del proveedor → insumo.
Una factura repetida (mismo proveedor, tipo y folio) no se duplica.

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/facturas/{factura_id}/reclamos`

Abrir Reclamo

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `factura_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/lotes/{lote_id}/bloqueo`

Bloquear Lote

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `lote_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/lotes/{lote_id}/cuarentena`

Resolver Cuarentena

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `lote_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/notas-credito`

Registrar Nota Credito

Nota de crédito manual; la del XML del SII entra por `/facturas/xml` junto a las facturas.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/ordenes/{orden_id}/aprobacion`

Aprobar Orden

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `orden_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/ordenes/{orden_id}/cancelacion`

Cancelar Orden

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `orden_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/pedidos-compras`

Pedidos A Compras

Respuestas: 200, 401, 403

### 🔒 `GET /cafeteria/abastecimiento/pedidos-contabilidad`

Pedidos Para Contabilidad

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/abastecimiento/proveedores`

Registrar Proveedor

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/proveedores/{proveedor_id}/equivalencias`

Equivalencias

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/proveedores/{proveedor_id}/pedido`

Configurar Pedido Proveedor

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `canal` | null \| string (uno de: `web`, `whatsapp`) | no | Canal |
| `sitio` | null \| string (máx. largo 300) | no | Sitio |
| `whatsapp` | null \| string (máx. largo 30) | no | Whatsapp |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/reclamos`

Reclamos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `todos` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/reclamos/{reclamo_id}/desistimiento`

Desistir Reclamo

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `reclamo_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/solicitudes/{solicitud_id}/orden`

Convertir Solicitud

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `solicitud_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/solicitudes/{solicitud_id}/rechazo`

Rechazar Solicitud

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `solicitud_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/abastecimiento/temperaturas/{registro_id}/correccion`

Corregir Temperatura

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `registro_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/ajustes/{anio}/{mes}`

Informe Ajustes

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `anio` | path | integer | sí |  |
| `mes` | path | integer | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/conteo-rapido`

Conteo Rapido Bodega

Atajo desde el panel de abastecimiento: inventario inicial o conteo en un paso.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/conteos`

Conteos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/conteos`

Registrar Conteo

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/cuarentena`

Cuarentena

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/existencias`

Existencias

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/insumos/{insumo_id}/lotes`

Lotes

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `insumo_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/leer-documento`

Leer Documento Recepcion

Lee factura, guía o XML del SII y sugiere proveedor + líneas de recepción.

No escribe inventario: solo prellena la pantalla de recepción para validar.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `archivo` | string | sí | Archivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/lista-compras.csv`

Lista Compras Csv

Planilla para Excel: la lista guardada de la semana o, si no hay, lo que falta en este momento.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/lista-semanal`

Lista Semanal

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/lista-semanal`

Preparar Lista Semanal

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/ordenes`

Ordenes

Órdenes abiertas; con `recibidas_dias` (máx. 120) suma las ya recibidas completas, que aún se pueden facturar.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `recibidas_dias` | query | integer | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/ordenes`

Crear Orden

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/ordenes/{orden_id}/pdf`

Orden Compra Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `orden_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/pedidos-por-recibir`

Pedidos Por Recibir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/proveedores`

Proveedores

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/recepciones`

Registrar Recepcion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/recepciones/{recepcion_id}/pdf`

Recepcion Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `recepcion_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/reposicion`

Reposicion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/reposicion/{insumo_id}`

Configurar Reposicion

Configuración (repetirla deja el mismo resultado).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `insumo_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/solicitudes`

Solicitudes

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `todas` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/solicitudes`

Solicitar Compra

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/sugerencia`

Sugerencia Compra

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/sugerencia/autorizacion`

Autorizar Sugerencia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/temperaturas`

Historial Temperaturas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | string | sí |  |
| `hasta` | query | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/abastecimiento/{sucursal_id}/temperaturas`

Registrar Temperatura

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/abastecimiento/{sucursal_id}/temperaturas.csv`

Historial Temperaturas Csv

Planilla para fiscalización: separador punto y coma y coma decimal (Excel en Chile), UTF-8 con BOM.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | string | sí |  |
| `hasta` | query | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/pagos-proveedores`

Resumen

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/pagos-proveedores`

Registrar Pago

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `proveedor_id` | string (mín. largo 1; máx. largo 80) | sí | Proveedor Id |
| `fecha` | string (date) | sí | Fecha |
| `medio` | string (uno de: `transferencia`, `cheque`, `efectivo`, `tarjeta`) | sí | Medio |
| `comprobante` | string (mín. largo 3; máx. largo 80) | sí | Comprobante |
| `monto_clp` | integer (máx. 1000000000.0) | sí | Monto Clp |
| `aplicaciones` | lista de servicio__cafeteria__rutas_pagos_proveedores__Aplicacion | no | Aplicaciones |
| `nota` | null \| string (máx. largo 500) | no | Nota |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/pagos-proveedores/facturas/{factura_id}/datos`

Completar Factura

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `factura_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `fecha_vencimiento` | null \| string (date) | no | Fecha Vencimiento |
| `monto_total_clp` | integer (máx. 1000000000.0) \| null | no | Monto Total Clp |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/pagos-proveedores/movimientos.csv`

Movimientos Csv

Planilla para contabilidad: punto y coma, UTF-8 con BOM (Excel en Chile).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `desde` | query | string (date) | sí |  |
| `hasta` | query | string (date) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/pagos-proveedores/{pago_id}/anulacion`

Anular Pago

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `pago_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 10; máx. largo 500) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/pagos-proveedores/{pago_id}/aplicaciones`

Aplicar Anticipo

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `pago_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `aplicaciones` | lista de servicio__cafeteria__rutas_pagos_proveedores__Aplicacion | sí | Aplicaciones |

Respuestas: 200, 401, 403, 409, 422


## Configuración

Formato de números y moneda: separadores, símbolo y formato de los archivos descargables.

### 🔒 `GET /cafeteria/formato`

Formato de números y moneda vigente

Cualquier sesión. Sin configurar rige el chileno: `$1.234`, coma decimal, CSV con `;` y coma decimal.

Respuestas: 200, 401, 403

### 🔒 `PUT /cafeteria/formato`

Cambiar el formato de números y moneda

Exige `configurar_estructura` (administración y gerencia); queda auditado. Rechaza (422) un decimal igual al separador de miles, o un separador de campos del archivo igual a su decimal. No toca ningún monto guardado.

Respuestas: 200, 401, 403, 409, 422


## Contabilidad

Boletas y facturas de venta (DTE).

### 🔒 `GET /cafeteria/contabilidad/exportaciones`

Listar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `periodo` | query | null \| string (máx. largo 7) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/contabilidad/exportaciones/{lote_id}`

Manifiesto

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `lote_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/contabilidad/exportaciones/{lote_id}/envio`

Enviar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `lote_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `rechazar` | lista de string | no | Rechazar |
| `modo` | string (patrón ^(simulado|real)$) | no | Modo Por defecto `"simulado"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/contabilidad/exportaciones/{lote_id}/reverso`

Revertir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `lote_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/contabilidad/periodos/{periodo}/exportaciones`

Exportar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `periodo` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `modo` | string (patrón ^(simulado|real)$) | no | Modo Por defecto `"simulado"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/documentos-venta/cuentas/{cuenta_id}`

De Cuenta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/documentos-venta/pagos/{pago_id}`

Emitir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `pago_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `modo` | string (patrón ^(simulado|real)$) | no | Modo Por defecto `"simulado"`. |
| `resultado_emisor` | string (patrón ^(emitido|incierto)$) | no | Resultado Emisor Por defecto `"emitido"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/documentos-venta/{documento_id}/conciliacion`

Conciliar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `documento_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `resultado` | string (patrón ^(emitido|rechazado)$) | sí | Resultado |

Respuestas: 200, 401, 403, 409, 422


## Crédito y cobranza

Crédito empresarial, facturación y cobro.

### 🔒 `POST /cafeteria/credito/facturas/{factura_id}/abonos`

Abonar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `factura_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `monto_clp` | integer (mín. 1.0; máx. 10000000000.0) | sí | Monto Clp |
| `medio` | string (patrón ^(transferencia|cheque|efectivo|otro)$) | sí | Medio |
| `referencia` | string (mín. largo 3; máx. largo 60) | sí | Referencia |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/credito/facturas/{factura_id}/anulacion`

Anular

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `factura_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/credito/facturas/{factura_id}/documento`

Documento Factura

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `factura_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/credito/facturas/{factura_id}/documento.pdf`

Documento Factura Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `factura_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/credito/guias/{guia_id}/documento`

Documento Guia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `guia_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/credito/guias/{guia_id}/documento.pdf`

Documento Guia Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `guia_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/credito/{sucursal_id}/clientes/{cliente_id}/cuenta-corriente`

Cuenta Corriente

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `cliente_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/credito/{sucursal_id}/clientes/{cliente_id}/facturas`

Facturar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `cliente_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `periodo` | string (patrón ^[0-9]{4}-(0[1-9]|1[0-2])$) | sí | Periodo |
| `guias` | lista de string \| null | no | Guias |
| `plazo_dias` | integer (mín. 0.0; máx. 120.0) | no | Plazo Dias Por defecto `30`. |
| `folio` | null \| string (mín. largo 3; máx. largo 40) | no | Folio |
| `modo` | string (patrón ^(simulado|real)$) | no | Modo Por defecto `"simulado"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/credito/{sucursal_id}/clientes/{cliente_id}/guias-elegibles`

Guias Elegibles

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `cliente_id` | path | string | sí |  |
| `periodo` | query | string (patrón ^[0-9]{4}-(0[1-9]|1[0-2])$) | sí |  |

Respuestas: 200, 401, 403, 422


## Efectivo y depósitos

Retiros de caja, recepción, depósito y conciliación bancaria.

### 🔒 `GET /cafeteria/custodia`

Efectivo en custodia

Retiros de caja con su estado (`por_recoger`, `en_custodia`, `depositado`), depósitos y totales.

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/custodia/depositos`

Registrar un depósito bancario

Reparte el depósito entre retiros en custodia (`aplicaciones`: `movimiento_id` y `monto_clp`). Lleva banco, comprobante y fecha.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `fecha` | string (date) | sí | Fecha |
| `banco` | string (mín. largo 2; máx. largo 80) | sí | Banco |
| `comprobante` | string (mín. largo 3; máx. largo 80) | sí | Comprobante |
| `aplicaciones` | lista de servicio__cafeteria__rutas_custodia__Aplicacion | sí | Aplicaciones |
| `nota` | null \| string (máx. largo 500) | no | Nota |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/custodia/depositos/{deposito_id}/conciliar`

Conciliar el depósito con la cartola

Solo finanzas y gerencia (permiso `conciliar_depositos`): comparan `monto_banco_clp` con el depósito y exigen `referencia_bancaria`; una diferencia exige `nota`.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `deposito_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `monto_banco_clp` | integer (mín. 0.0; máx. 1000000000.0) | sí | Monto Banco Clp |
| `referencia_bancaria` | string (mín. largo 3; máx. largo 120) | sí | Referencia Bancaria |
| `nota` | null \| string (máx. largo 500) | no | Nota |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/custodia/retiros/{movimiento_id}/recepcion`

Confirmar el efectivo recibido

Quien custodia (compras, administración, finanzas, gerencia, auditoría) confirma el monto. Si difiere del retirado exige `nota`. Un retiro ya recibido se rechaza.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `movimiento_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `monto_recibido_clp` | integer (mín. 0.0; máx. 1000000000.0) | sí | Monto Recibido Clp |
| `nota` | null \| string (máx. largo 500) | no | Nota |

Respuestas: 200, 401, 403, 409, 422


## Fidelización

Clientes y su búsqueda.

### 🔒 `GET /cafeteria/clientes`

Buscar Clientes

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `q` | query | string (máx. largo 120) | no |  |
| `limite` | query | integer (mín. 1; máx. 40) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/clientes`

Alta Cliente

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 2; máx. largo 120) | sí | Nombre |
| `telefono` | null \| string (máx. largo 40) | no | Telefono |
| `correo` | null \| string (máx. largo 120) | no | Correo |
| `rut` | null \| string (máx. largo 20) | no | Rut |
| `run` | null \| string (máx. largo 20) | no | Run |
| `notas_preferencias` | null \| string (máx. largo 500) | no | Notas Preferencias |
| `consentimiento_whatsapp` | boolean | no | Consentimiento Whatsapp Por defecto `false`. |
| `inscribir_club` | boolean | no | Inscribir Club Por defecto `true`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/clientes/{cliente_id}`

Obtener Cliente

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cliente_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/clientes/{cliente_id}/consentimiento-whatsapp`

Consentimiento Whatsapp

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cliente_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `consentimiento_whatsapp` | boolean | sí | Consentimiento Whatsapp |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/fidelizacion/campanas/elegibles`

Elegibles

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `canal` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/fidelizacion/migraciones/ensayo`

Ensayar Migracion

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `origen` | string (mín. largo 1; máx. largo 120) | sí | Origen |
| `registros` | lista de RegistroMigracion | sí | Registros |
| `puntos_esperados_total` | integer (mín. 0.0) | sí | Puntos Esperados Total |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/fidelizacion/migraciones/{migracion_id}/activar`

Activar Migracion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `migracion_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/fidelizacion/socios`

Listar Socios

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/fidelizacion/socios`

Registrar Socio

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `identificador` | string (mín. largo 2; máx. largo 120) | sí | Identificador |
| `nombre` | string (mín. largo 1; máx. largo 120) | sí | Nombre |
| `nivel` | string (mín. largo 2; máx. largo 30) | no | Nivel Por defecto `"bronce"`. |
| `opt_out_campanas` | boolean | no | Opt Out Campanas Por defecto `false`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/fidelizacion/socios/exportar.csv`

Exportar Socios Csv

CSV de socios con teléfono y RUN enmascarados y el saldo vigente. Exige `gestionar_fidelizacion`; queda auditado.

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/fidelizacion/socios/{socio_id}/acumulaciones`

Acumular

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `socio_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `puntos` | integer (máx. 1000000.0) | sí | Puntos |
| `referencia_venta` | string (mín. largo 1; máx. largo 120) | sí | Referencia Venta |
| `version_reglas` | integer (mín. 1.0) \| null | no | Version Reglas |
| `motivo` | string (máx. largo 200) | no | Motivo Por defecto `"acumulación por compra"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/fidelizacion/socios/{socio_id}/canjes`

Canjear

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `socio_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `puntos` | integer (máx. 1000000.0) | sí | Puntos |
| `recompensa` | string (mín. largo 1; máx. largo 120) | sí | Recompensa |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/fidelizacion/socios/{socio_id}/opt-out`

Configurar Opt Out

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `socio_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `opt_out_campanas` | boolean | sí | Opt Out Campanas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/fidelizacion/socios/{socio_id}/reversas`

Revertir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `socio_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `referencia_venta` | string (mín. largo 1; máx. largo 120) | sí | Referencia Venta |
| `motivo` | string (mín. largo 5; máx. largo 200) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/fidelizacion/vencimientos/estado`

Estado Vencimientos

Estado del barrido de vencimientos: encendido, próxima hora, último vencimiento y puntos vencidos aún sin descontar.

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/fidelizacion/vencimientos/procesar`

Procesar Vencimientos

Respuestas: 200, 401, 403, 409

### 🔒 `GET /fidelizacion/borrador`

Ver Borrador

Respuestas: 200, 401, 403

### 🔒 `PUT /fidelizacion/borrador`

Guardar Borrador

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /fidelizacion/borrador/publicar`

Publicar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nota` | null \| string | no | Nota |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /fidelizacion/reglas`

Reglas Activas

Respuestas: 200, 401, 403

### 🔒 `POST /fidelizacion/simular`

Simular

Cuántos puntos daría una compra con las reglas publicadas o con el borrador, sin registrar nada.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `monto` | integer | sí | Monto |
| `nivel` | string | sí | Nivel |
| `fecha` | null \| string (date-time) | no | Fecha |
| `usar_borrador` | boolean | no | Usar Borrador Por defecto `false`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /fidelizacion/versiones`

Versiones

Respuestas: 200, 401, 403

### 🌐 `GET /servicio/fidelizacion/reglas`

Reglas Para Servicios

Reglas publicadas para el club y el POS. Sin token configurado en la plataforma, 503.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `x-servicio-token` | header | null \| string | no |  |
| `if-none-match` | header | null \| string | no |  |

Respuestas: 200, 422


## Financiamiento

Solicitudes y decisión de financiamiento.

### 🔒 `GET /cafeteria/financiamiento`

Listar

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/financiamiento`

Crear

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `titulo` | string (mín. largo 1; máx. largo 120) | sí | Titulo |
| `monto_necesario_clp` | integer (mín. 1.0; máx. 1000000000000.0) | sí | Monto Necesario Clp |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/financiamiento/vencimientos`

Vencimientos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `dias` | query | integer (mín. 1; máx. 3650) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/financiamiento/{financiamiento_id}`

Expediente

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `financiamiento_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/financiamiento/{financiamiento_id}/comparacion`

Comparar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `financiamiento_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/financiamiento/{financiamiento_id}/decision`

Decidir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `financiamiento_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `decision` | string (patrón ^(aceptar|rechazar)$) | sí | Decision |
| `oferta_id` | null \| string (máx. largo 80) | no | Oferta Id |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |
| `referencia_contable` | null \| string (máx. largo 80) | no | Referencia Contable |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/financiamiento/{financiamiento_id}/ofertas`

Registrar Oferta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `financiamiento_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `entidad` | string (mín. largo 1; máx. largo 80) | sí | Entidad |
| `monto_clp` | integer (mín. 1.0; máx. 1000000000000.0) | sí | Monto Clp |
| `plazo_meses` | integer (mín. 1.0; máx. 600.0) | sí | Plazo Meses |
| `tasa_anual_bps` | integer (mín. 0.0; máx. 20000.0) | sí | Tasa Anual Bps |
| `vigente_hasta` | string (date) | sí | Vigente Hasta |
| `referencia` | null \| string (máx. largo 80) | no | Referencia |

Respuestas: 200, 401, 403, 409, 422


## Integraciones

Conectores externos (Getnet, SII, Nubox) y webhooks entrantes.

### 🔒 `PUT /integraciones/config/{proveedor}`

Configurar un conector

Guarda las credenciales cifradas con Fernet (AES-128-CBC + HMAC) usando `INTEGRACIONES_MASTER_KEY`, o `PASARELAS_SECRETO_MAESTRO`, o `JWT_SECRET`. Solo se admiten URLs https que no resuelvan a IP privada; en producción además deben estar en la lista de permitidos.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `modo` | null \| string (patrón ^(simulado|sandbox|produccion)$) | no | Modo |
| `endpoint_url` | null \| string (máx. largo 500) | no | Endpoint Url |
| `activo` | boolean \| null | no | Activo |
| `credenciales` | null \| servicio__integraciones__rutas__CredencialesBody | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /integraciones/estado`

Estado de los conectores

Por proveedor: modo (`simulado` o `produccion`), circuito y último error. Nunca devuelve secretos.

Respuestas: 200, 401, 403

### 🔒 `POST /integraciones/getnet/intent`

Crear intención de cobro Getnet

Encola el cobro en el outbox; idempotente.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `monto_clp` | integer (máx. 100000000.0) | sí | Monto Clp |
| `referencia` | null \| string (máx. largo 80) | no | Referencia |
| `descripcion` | null \| string (máx. largo 200) | no | Descripcion |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /integraciones/nubox/sincronizar-comprobante`

Sincronizar un comprobante con Nubox

Encola el comprobante contable.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `tipo` | string (patrón ^(venta|compra)$) | no | Tipo Por defecto `"venta"`. |
| `monto_clp` | integer (máx. 1000000000.0) | sí | Monto Clp |
| `glosa` | null \| string (máx. largo 200) | no | Glosa |
| `fecha` | null \| string (máx. largo 10) | no | Fecha |
| `referencia` | null \| string (máx. largo 80) | no | Referencia |
| `cuenta_debe` | null \| string (máx. largo 20) | no | Cuenta Debe |
| `cuenta_haber` | null \| string (máx. largo 20) | no | Cuenta Haber |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /integraciones/outbox`

Listar la cola de salida

Eventos pendientes, enviados o con error, con su número de intentos.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `estado` | query | null \| string | no |  |
| `proveedor` | query | null \| string | no |  |
| `pagina` | query | integer (mín. 1) | no |  |
| `por_pagina` | query | integer (mín. 1; máx. 100) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /integraciones/outbox/procesar`

Procesar la cola de salida

Despacha hasta 100 eventos pendientes por llamada con reintentos; el circuito de un proveedor se abre tras 5 fallos y espera 60 s.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `limite` | integer (mín. 1.0; máx. 100.0) | no | Limite Por defecto `20`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /integraciones/outbox/{outbox_id}/reintentar`

Reintentar un evento

Vuelve a poner un evento fallido en la cola.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `outbox_id` | path | integer | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /integraciones/probar/{proveedor}`

Probar un conector

Llamada de verificación (3 s de conexión, 10 s de lectura, respuesta máx. 2 MB).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /integraciones/sii/emitir-boleta`

Emitir boleta electrónica (DTE)

Encola la emisión; en modo simulado no llega al SII.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `items` | lista de ItemBoleta | sí | Items |
| `folio` | integer (mín. 1.0) \| null | no | Folio |
| `rut_emisor` | null \| string (máx. largo 12) | no | Rut Emisor |
| `referencia_venta` | null \| string (máx. largo 80) | no | Referencia Venta |

Respuestas: 200, 401, 403, 409, 422

### ✍️ `POST /integraciones/webhooks/getnet`

Webhook de Getnet

Verifica HMAC, marca de tiempo (máx. 300 s de antigüedad) y nonce; un nonce repetido responde 409. Luego concilia la venta.

Respuestas: 200, 401, 409


## Inteligencia comercial

Radar de mercado, competencia, valoraciones, fuentes y vigilancia.

### 🔒 `GET /cafeteria/mercado/alertas-precios`

Alertas De Precios

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `umbral_pct` | query | number (mín. 1; máx. 100) | no |  |
| `dias` | query | integer (mín. 1; máx. 365) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/comparativa-precios`

Comparativa De Precios

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | null \| string (máx. largo 80) | no |  |
| `categoria` | query | null \| string (máx. largo 80) | no |  |
| `competidor_id` | query | null \| string (máx. largo 80) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/competidores`

Registrar Competidor

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 1; máx. largo 120) | sí | Nombre |
| `categoria` | string (mín. largo 1; máx. largo 80) | sí | Categoria |
| `zona` | string (mín. largo 1; máx. largo 80) | sí | Zona |
| `url_publica` | null \| string (máx. largo 300) | no | Url Publica |
| `cuenta_profesional` | null \| string (máx. largo 120) | no | Cuenta Profesional |
| `es_perfil_personal` | boolean | no | Es Perfil Personal Por defecto `false`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/competidores/{competidor_id}/actividad`

Actividad Del Competidor

Frecuencia de publicación, hashtags e interacción agregada de un competidor. Solo lectura.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `competidor_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/competidores/{competidor_id}/informe`

Informe Del Competidor

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `competidor_id` | path | string | sí |  |
| `formato` | query | string (patrón ^(json|csv)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/descubrir`

Descubrir

Descubre competidores y otras tiendas por categoría y zona (cualquier país) con datos abiertos.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `zona` | string (mín. largo 1; máx. largo 80) | sí | Zona |
| `categoria` | string (mín. largo 1; máx. largo 80) | sí | Categoria |
| `limite` | integer (mín. 1.0; máx. 200.0) | no | Limite Por defecto `50`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/eventos/{evento_id}/cancelar`

Cancelar Evento

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `evento_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 5; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/eventos/{evento_id}/propuestas`

Proponer Actividad

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `evento_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `titulo_actividad` | string (mín. largo 1; máx. largo 150) | sí | Titulo Actividad |
| `aforo` | integer (mín. 1.0; máx. 100000.0) | sí | Aforo |
| `costo_fijo_clp` | integer (mín. 0.0; máx. 100000000.0) | sí | Costo Fijo Clp |
| `contribucion_unitaria_clp` | integer (mín. 1.0; máx. 10000000.0) | sí | Contribucion Unitaria Clp |
| `turnos_requeridos` | integer (mín. 1.0; máx. 50.0) | no | Turnos Requeridos Por defecto `1`. |
| `stock_apto_verificado` | boolean | no | Stock Apto Verificado Por defecto `true`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/fuentes`

Listar Fuentes

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/mercado/fuentes`

Registrar Fuente

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `competidor_id` | string (mín. largo 1; máx. largo 80) | sí | Competidor Id |
| `url` | string (mín. largo 8; máx. largo 300) | sí | Url |
| `metodo` | string (patrón ^(api_oficial|manual|osintgram_experimental|web_publica)$) | sí | Metodo |
| `responsable` | string (mín. largo 1; máx. largo 120) | sí | Responsable |
| `licencia` | string (mín. largo 1; máx. largo 120) | sí | Licencia |
| `uso_comercial` | boolean | no | Uso Comercial Por defecto `true`. |
| `retencion_dias` | integer (mín. 1.0; máx. 3650.0) | no | Retencion Dias Por defecto `90`. |
| `cuota_diaria_items` | integer (mín. 1.0; máx. 100000.0) | no | Cuota Diaria Items Por defecto `100`. |
| `presupuesto_mensual_clp` | integer (mín. 0.0; máx. 100000000.0) | no | Presupuesto Mensual Clp Por defecto `0`. |
| `campos_permitidos` | lista de string | no | Campos Permitidos |
| `vigencia_hasta` | string (date) | sí | Vigencia Hasta |
| `es_perfil_personal` | boolean | no | Es Perfil Personal Por defecto `false`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/fuentes/aprobar-descubiertas`

Aprobar Descubiertas

Aprueba en bloque las fuentes que registró el sistema (quien aprueba es una persona distinta a quien registra).

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 5; máx. largo 300) | sí | Motivo |
| `fuente_ids` | lista de string \| null | no | Fuente Ids |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/fuentes/estado`

Estado De Fuentes

Panel de fuentes: vigencia, cuota, presupuesto, bloqueos y alertas.

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/mercado/fuentes/{fuente_id}/aprobar`

Aprobar Fuente

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `fuente_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 5; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/fuentes/{fuente_id}/recolectar`

Recolectar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `fuente_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `items` | lista de object | no | Items |
| `http_status` | integer (mín. 100.0; máx. 599.0) | no | Http Status Por defecto `200`. |
| `cursor_entrada` | null \| string (máx. largo 120) | no | Cursor Entrada |
| `cursor_salida` | null \| string (máx. largo 120) | no | Cursor Salida |
| `costo_clp` | integer (mín. 0.0; máx. 10000000.0) | no | Costo Clp Por defecto `0`. |
| `backoff_segundos` | integer (mín. 60.0; máx. 86400.0) | no | Backoff Segundos Por defecto `900`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/fuentes/{fuente_id}/revocar`

Revocar Fuente

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `fuente_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 5; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/fuentes/{fuente_id}/sincronizar`

Sincronizar Fuente

Sincroniza una fuente `api_oficial` aprobada vía HTTPS público (bloquea OSINTgram por RF-085).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `fuente_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/fuentes/{fuente_id}/vista-previa`

Vista Previa

Qué leería el colector de esta fuente antes de aprobarla. No guarda nada; solo para quien puede aprobar fuentes.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `fuente_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/jobs/{job_id}`

Estado Job Mercado

Progreso liviano de un job de vigilancia u OSINT.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `job_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/observaciones`

Listar Observaciones

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `fuente_id` | query | null \| string (máx. largo 80) | no |  |
| `limite` | query | integer (mín. 1; máx. 200) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/osint/alertas`

Osint Alertas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `competidor_id` | query | null \| string (máx. largo 80) | no |  |
| `tipo` | query | null \| string (patrón ^(post|comentario|promocion|cambio_precio|lanzamiento_carta|horario_evento|resena)$) | no |  |
| `severidad` | query | null \| string (patrón ^(alta|seguimiento|oportunidad)$) | no |  |
| `estado` | query | null \| string (patrón ^(nueva|revisada|descartada)$) | no |  |
| `alcance` | query | null \| string (patrón ^(audiencia_fadwa|competencia)$) | no |  |
| `dias` | query | integer (mín. 1; máx. 180) | no |  |
| `limite` | query | integer (mín. 1; máx. 500) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/osint/alertas/{alerta_id}/estado`

Osint Marcar Alerta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `alerta_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `estado` | string (patrón ^(nueva|revisada|descartada)$) | sí | Estado |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/osint/descubrir-radio`

Osint Descubrir Radio

Descubre cafés/panaderías en un radio (Overpass/OSM) y guarda coordenadas de inmediato.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `sucursal_id` | string (mín. largo 1; máx. largo 80) | sí | Sucursal Id |
| `radio_m` | integer (mín. 50.0; máx. 5000.0) | no | Radio M Por defecto `1000`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/osint/descubrir-radio/agregar`

Osint Agregar Descubierto

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 1; máx. largo 120) | sí | Nombre |
| `latitud` | number (mín. -90.0; máx. 90.0) | sí | Latitud |
| `longitud` | number (mín. -180.0; máx. 180.0) | sí | Longitud |
| `direccion` | null \| string (máx. largo 200) | no | Direccion |
| `osm_id` | null \| string (máx. largo 80) | no | Osm Id |
| `sitio_web` | null \| string (máx. largo 300) | no | Sitio Web |
| `zona` | string (mín. largo 1; máx. largo 80) | no | Zona Por defecto `"Chillán"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/osint/escanear`

Osint Escanear

Escaneo OSINT público no bloqueante (202 + job_id).

Respuestas: 200, 401, 403, 409

### 🔒 `POST /cafeteria/mercado/osint/ingerir-observaciones`

Osint Ingerir Observaciones

Enriquece observaciones ya recolectadas sin disparar scraping nuevo.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `limite` | query | integer (mín. 1; máx. 200) | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/osint/senales`

Osint Registrar Senal

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `competidor_id` | null \| string (máx. largo 80) | no | Competidor Id |
| `alcance` | string (patrón ^(audiencia_fadwa|competencia)$) | no | Alcance Por defecto `"competencia"`. |
| `texto` | string (mín. largo 3; máx. largo 8000) | sí | Texto |
| `tipo` | null \| string (patrón ^(post|comentario|promocion|cambio_precio|lanzamiento_carta|horario_evento|resena)$) | no | Tipo |
| `canal` | string (patrón ^(manual|web_publica|rss|instagram|facebook|x|google_maps|archivo|observacion)$) | no | Canal Por defecto `"manual"`. |
| `titulo` | string (máx. largo 150) | no | Titulo Por defecto `""`. |
| `enlace` | null \| string (máx. largo 300) | no | Enlace |
| `publicado_en` | null \| string (date-time) | no | Publicado En |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/posicion`

Posicion De Mercado

Posición de Fadwa frente al mercado por producto y tamaño equivalentes, con cobertura y certificación de fuentes.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | null \| string (máx. largo 80) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/propuestas-evento/{propuesta_id}/decision`

Decidir Propuesta Evento

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `propuesta_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `aprobar` | boolean | sí | Aprobar |
| `motivo` | string (mín. largo 5; máx. largo 300) | no | Motivo Por defecto `"revisión humana"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/abastecimiento`

Radar Abastecimiento

Qué comprar: demanda real 14d × BOM, paradas curadas y cobertura objetivo.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `dias_cobertura` | query | integer (mín. 1; máx. 30) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/radar/abastecimiento/conteo-rapido`

Radar Conteo Rapido

Ingreso rápido de stock desde el panel (resuelve «Sin conteo»).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `insumo_id` | string (mín. largo 1; máx. largo 80) | sí | Insumo Id |
| `cantidad` | number (mín. 0.0; máx. 1000000.0) | sí | Cantidad |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/abastecimiento/donde-comprar`

Radar Donde Comprar

Dónde comprar / encontrar un insumo (3 niveles). OSM bajo demanda con caché.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `q` | query | string (mín. largo 1; máx. largo 200) | sí |  |
| `incluir_osm` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/radar/abastecimiento/ingresar-comprados`

Radar Ingresar Comprados

Marca ítems del checklist como comprados e ingresa a bodega.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `proveedor_id` | null \| string (máx. largo 80) | no | Proveedor Id |
| `lineas` | lista de LineaComprada | sí | Lineas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/abastecimiento/lista-compra`

Radar Lista Compra

Lista de compra consolidada con paradas, checklist y ruta Google Maps.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `dias_cobertura` | query | integer (mín. 1; máx. 30) | no |  |
| `incluir_osm` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/radar/abastecimiento/preparar-orden`

Radar Preparar Orden

Crea borrador de orden de compra prellenado. No aprueba ni envía al proveedor.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `proveedor_id` | string (mín. largo 1; máx. largo 80) | sí | Proveedor Id |
| `lineas` | lista de LineaOrdenPrep | sí | Lineas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/radar/abastecimiento/preparar-ordenes-lote`

Radar Preparar Ordenes Lote

Borradores de OC agrupados por proveedor. Tope diario seguro; no envía sola.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `dias_cobertura` | integer (mín. 1.0; máx. 30.0) | no | Dias Cobertura Por defecto `7`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/alertas-costo`

Radar Alertas Costo

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `dias` | query | integer (mín. 1; máx. 365) | no |  |
| `umbral_pp` | query | number (mín. 0.5; máx. 50) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/radar/aplicar-sugerencia`

Radar Aplicar Sugerencia

Aplica de verdad el precio sugerido en la carta operativa (con auditoría).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `producto_id` | string (mín. largo 1; máx. largo 80) | sí | Producto Id |
| `precio_sugerido_clp` | integer (máx. 10000000.0) | sí | Precio Sugerido Clp |
| `motivo` | string (máx. largo 300) | no | Motivo Por defecto `""`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/radar/captura/imagen`

Captura Imagen

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `competidor_id` | string (mín. largo 1; máx. largo 80) | sí | Competidor Id |
| `contenido_base64` | string (mín. largo 8; máx. largo 20000000) | sí | Contenido Base64 |
| `tipo_mime` | string (patrón ^(image/jpeg|image/png|image/webp|application/pdf)$) | sí | Tipo Mime |
| `canal` | string (patrón ^(instagram|carta_fisica|delivery|web)$) | no | Canal Por defecto `"carta_fisica"`. |
| `solo_vista_previa` | boolean | no | Solo Vista Previa Por defecto `true`. |
| `confirmar` | boolean | no | Confirmar Por defecto `false`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/radar/captura/texto`

Captura Texto

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `competidor_id` | string (mín. largo 1; máx. largo 80) | sí | Competidor Id |
| `texto` | string (mín. largo 3; máx. largo 200000) | sí | Texto |
| `canal` | string (patrón ^(instagram|carta_fisica|delivery|web)$) | no | Canal Por defecto `"carta_fisica"`. |
| `notas` | string (máx. largo 300) | no | Notas Por defecto `""`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/radar/competidores/alta`

Radar Alta Competidor

Alta libre de competidor con dirección/coords y fuente OSINT opcional.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 1; máx. largo 120) | sí | Nombre |
| `zona` | string (mín. largo 1; máx. largo 80) | no | Zona Por defecto `"Chillán"`. |
| `categoria` | string (mín. largo 1; máx. largo 80) | no | Categoria Por defecto `"cafeteria"`. |
| `direccion` | null \| string (máx. largo 200) | no | Direccion |
| `latitud` | null \| number (mín. -90.0; máx. 90.0) | no | Latitud |
| `longitud` | null \| number (mín. -180.0; máx. 180.0) | no | Longitud |
| `url_publica` | null \| string (máx. largo 300) | no | Url Publica |
| `cuenta_profesional` | null \| string (máx. largo 120) | no | Cuenta Profesional |
| `fuente_url` | null \| string (máx. largo 300) | no | Fuente Url |
| `fuente_metodo` | string (patrón ^(api_oficial|manual|osintgram_experimental|web_publica)$) | no | Fuente Metodo Por defecto `"manual"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/competidores/{competidor_id}/analisis`

Radar Analisis Competidor

Ficha estratégica: precios, movimientos reales y aprendizajes OSINT.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `competidor_id` | path | string | sí |  |
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/competidores/{competidor_id}/historial`

Radar Historial

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `competidor_id` | path | string | sí |  |
| `producto` | query | null \| string (máx. largo 120) | no |  |
| `limite` | query | integer (mín. 1; máx. 1000) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/decisiones`

Listar Decisiones

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | null \| string (máx. largo 80) | no |  |
| `estado` | query | null \| string (máx. largo 40) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/radar/decisiones/generar`

Generar Decisiones

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/decisiones/{decision_id}/audiencia`

Audiencia Decision

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `decision_id` | path | string | sí |  |
| `formato` | query | null \| string (patrón ^(csv)?$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/radar/decisiones/{decision_id}/estado`

Cambiar Estado Decision

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `decision_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `estado` | string (patrón ^(aprobada|en_ejecucion|descartada)$) | sí | Estado |
| `motivo` | string (máx. largo 300) | no | Motivo Por defecto `""`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/radar/decisiones/{decision_id}/medir`

Medir Decision

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `decision_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/emparejamientos`

Radar Emparejamientos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `estado` | query | null \| string (patrón ^(sugerido|confirmado|rechazado)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/radar/emparejamientos/{emparejamiento_id}/confirmar`

Radar Confirmar Emparejamiento

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `emparejamiento_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `aprobar` | boolean | no | Aprobar Por defecto `true`. |
| `motivo` | string (mín. largo 3; máx. largo 300) | no | Motivo Por defecto `"confirmación humana"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/radar/fuentes/{fuente_id}/carta-csv`

Radar Cargar Csv

Carga rápida de carta competidora (CSV) cuando el sitio no es scrapeable.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `fuente_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `csv` | string (mín. largo 10; máx. largo 500000) | sí | Csv |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/geo`

Radar Geo

Radar geoespacial centrado en Cafetería Fadwa con anillos y presión por cercanía.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `radio_m` | query | integer (mín. 50; máx. 5000) \| null | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/radar/lanzamientos/guardar`

Radar Guardar Lanzamiento

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `catalogo_id` | string (mín. largo 1; máx. largo 80) | sí | Catalogo Id |
| `producto` | string (mín. largo 1; máx. largo 120) | sí | Producto |
| `categoria` | string (máx. largo 80) | no | Categoria Por defecto `""`. |
| `precio_objetivo_clp` | integer (máx. 10000000.0) \| null | no | Precio Objetivo Clp |
| `motivo` | string (máx. largo 500) | no | Motivo Por defecto `""`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/radar/matriz`

Radar Matriz

Matriz multi-competidor con semáforo, KPIs e impacto CLP/mes sobre la carta real.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `competidor_ids` | query | null \| string (máx. largo 2000) | no | IDs de competidores separados por coma; vacío = todos con precios |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/oportunidades`

Radar Oportunidades

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/panel-chillan`

Panel Chillan Estado

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/mercado/radar/panel-chillan/sembrar`

Panel Chillan Sembrar

Respuestas: 200, 401, 403, 409

### 🔒 `GET /cafeteria/mercado/radar/paridad`

Radar Paridad

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/prediccion`

Radar Prediccion

Proyección a 30 días por categoría y ranking de lanzamientos de temporada.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/promociones`

Radar Promociones

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `dias` | query | integer (mín. 1; máx. 90) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/resumen`

Radar Resumen

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/surtido`

Radar Surtido

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/radar/temporada`

Radar Temporada

Estacionalidad Hemisferio Sur (Chillán) cruzada con carta y ventas reales.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | string (mín. largo 1; máx. largo 80) | sí |  |
| `temporada` | query | null \| string (patrón ^(verano|otono|invierno|primavera)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/senales`

Listar Senales

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `estado` | query | null \| string (máx. largo 40) | no |  |
| `limite` | query | integer (mín. 1; máx. 200) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/senales`

Registrar Senal

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `observacion_id` | string (mín. largo 1; máx. largo 80) | sí | Observacion Id |
| `salida_ia` | object | sí | Salida Ia |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mercado/senales/{senal_id}/revision`

Revisar Senal

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `senal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `aprobar` | boolean | sí | Aprobar |
| `motivo` | string (mín. largo 5; máx. largo 300) | no | Motivo Por defecto `"revisión humana"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/sucursales/{sucursal_id}/eventos`

Listar Eventos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/sucursales/{sucursal_id}/eventos`

Registrar Evento

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `titulo` | string (mín. largo 1; máx. largo 150) | sí | Titulo |
| `organizador` | string (mín. largo 1; máx. largo 120) | sí | Organizador |
| `fecha_inicio` | string (date-time) | sí | Fecha Inicio |
| `fecha_fin` | null \| string (date-time) | no | Fecha Fin |
| `url` | null \| string (máx. largo 300) | no | Url |
| `vigencia_hasta` | null \| string (date) | no | Vigencia Hasta |
| `capacidad_publicada` | integer (mín. 1.0; máx. 1000000.0) \| null | no | Capacidad Publicada |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/sucursales/{sucursal_id}/tendencias`

Tendencias

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `categoria` | query | null \| string (máx. largo 80) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/mercado/valoraciones`

Valoraciones

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `dias` | query | integer (mín. 1; máx. 90) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/mercado/valoraciones/sincronizar`

Valoraciones Sincronizar

Respuestas: 200, 401, 403, 409

### 🔒 `POST /cafeteria/mercado/vigilancia/ejecutar`

Ejecutar Vigilancia

Encola el ciclo de vigilancia (202 Accepted + job_id). No bloquea la UI.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `zona` | null \| string (mín. largo 1; máx. largo 80) | no | Zona |
| `descubrir` | boolean | no | Descubrir Por defecto `true`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/mercado/vigilancia/estado`

Estado Vigilancia

Contrato de #262 más `ultima_corrida` (mi_vigilancia_corridas) para el radar.

Respuestas: 200, 401, 403


## Inteligencia interna

Memoria operativa y aprendizajes.

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/comercial`

Reporte Comercial

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `canal` | query | null \| string (patrón ^(pos|qr_publico|virtual|credito)$) | no |  |
| `hora` | query | integer (mín. 0; máx. 23) \| null | no |  |
| `estacion` | query | null \| string (patrón ^(barra|cocina|vitrina)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/estadisticas`

Estadisticas D14

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `agrupar_por` | query | string (patrón ^(dia|semana|mes|hora|tipo)$) | no |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/exportar.csv`

Exportar Csv

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `canal` | query | null \| string (patrón ^(pos|qr_publico|virtual|credito)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/exportar.pdf`

Exportar Pdf

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `canal` | query | null \| string (patrón ^(pos|qr_publico|virtual|credito)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/exportar.xlsx`

Exportar Xlsx

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `canal` | query | null \| string (patrón ^(pos|qr_publico|virtual|credito)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/resumen-diario`

Resumen Diario

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `fecha` | query | null \| string (date) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/salon`

Reporte Salon

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `zona` | query | null \| string (máx. largo 60) | no |  |
| `turno` | query | null \| string (patrón ^(manana|tarde|noche|todo)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/salon/exportar-visitas.csv`

Exportar Visitas Csv

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `zona` | query | null \| string (máx. largo 60) | no |  |
| `turno` | query | null \| string (patrón ^(manana|tarde|noche|todo)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/salon/exportar-visitas.json`

Exportar Visitas Json

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `zona` | query | null \| string (máx. largo 60) | no |  |
| `turno` | query | null \| string (patrón ^(manana|tarde|noche|todo)$) | no |  |
| `nivel` | query | null \| string (patrón ^(visita|linea)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/salon/exportar.csv`

Exportar Salon Csv

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `zona` | query | null \| string (máx. largo 60) | no |  |
| `turno` | query | null \| string (patrón ^(manana|tarde|noche|todo)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/inteligencia/sucursales/{sucursal_id}/salon/exportar.xlsx`

Exportar Salon Xlsx

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | null \| string (date) | no |  |
| `hasta` | query | null \| string (date) | no |  |
| `zona` | query | null \| string (máx. largo 60) | no |  |
| `turno` | query | null \| string (patrón ^(manana|tarde|noche|todo)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/memoria/experiencias`

Registrar Experiencia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `tipo` | string (patrón ^(campana|experimento|regla|otro)$) | sí | Tipo |
| `referencia` | string (mín. largo 1; máx. largo 200) | sí | Referencia |
| `hipotesis` | string (mín. largo 1; máx. largo 2000) | sí | Hipotesis |
| `decision_humana` | string (mín. largo 1; máx. largo 2000) | sí | Decision Humana |
| `resultado` | string (patrón ^(exito|fracaso|inconcluso)$) | sí | Resultado |
| `leccion` | string (mín. largo 1; máx. largo 2000) | sí | Leccion |
| `evidencia` | string (mín. largo 1; máx. largo 2000) | sí | Evidencia |
| `sucursal_id` | null \| string (máx. largo 80) | no | Sucursal Id |
| `version_modelo` | null \| string (máx. largo 120) | no | Version Modelo |
| `referencias` | lista de string \| null | no | Referencias |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/memoria/experiencias`

Experiencias

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | null \| string (máx. largo 80) | no |  |
| `resultado` | query | null \| string (patrón ^(exito|fracaso|inconcluso)$) | no |  |
| `historial` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/memoria/experiencias/{experiencia_id}/correccion`

Corregir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `experiencia_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `leccion` | string (mín. largo 1; máx. largo 2000) | sí | Leccion |
| `evidencia` | string (mín. largo 1; máx. largo 2000) | sí | Evidencia |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |
| `resultado` | null \| string (patrón ^(exito|fracaso|inconcluso)$) | no | Resultado |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/memoria/modelos/versiones`

Registrar Version

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 1; máx. largo 120) | sí | Nombre |
| `version` | string (mín. largo 1; máx. largo 60) | sí | Version |
| `descripcion` | string (mín. largo 1; máx. largo 2000) | sí | Descripcion |
| `usa_datos_externos` | boolean | no | Usa Datos Externos Por defecto `false`. |
| `permiso_datos_externos` | null \| string (máx. largo 300) | no | Permiso Datos Externos |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/memoria/modelos/versiones/{version_id}/evaluacion`

Evaluar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `version_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `linea_base_id` | string (mín. largo 1; máx. largo 80) | sí | Linea Base Id |
| `metrica` | string (mín. largo 1; máx. largo 120) | sí | Metrica |
| `conjunto` | string (mín. largo 1; máx. largo 300) | sí | Conjunto |
| `valor_linea_base` | number (mín. -1000000000000000.0; máx. 1000000000000000.0) \| string | sí | Valor Linea Base |
| `valor_version` | number (mín. -1000000000000000.0; máx. 1000000000000000.0) \| string | sí | Valor Version |
| `mayor_es_mejor` | boolean | no | Mayor Es Mejor Por defecto `true`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/memoria/modelos/versiones/{version_id}/promocion`

Promover

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `version_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `evaluacion_id` | string (mín. largo 1; máx. largo 80) | sí | Evaluacion Id |
| `decision` | string (patrón ^(aprobada|rechazada)$) | sí | Decision |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/memoria/modelos/{nombre}`

Modelo

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `nombre` | path | string | sí |  |

Respuestas: 200, 401, 403, 422


## Operación

Estado operativo de la sucursal.

### 🔒 `GET /cafeteria/avisos`

Mis Avisos

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/avisos/push/baja`

Desuscribir

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `endpoint` | string (mín. largo 12; máx. largo 1000) | sí | Endpoint |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/avisos/push/clave`

Clave Push

Clave pública VAPID para suscribir el teléfono. Si Web Push no está configurado, 200 con habilitado=false (sin 404).

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/avisos/push/suscripcion`

Suscribir

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `endpoint` | string (mín. largo 12; máx. largo 1000) | sí | Endpoint |
| `keys` | _Claves | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/avisos/{aviso_id}/leido`

Marcar Leido

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `aviso_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/operabilidad/fallos`

Fallos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | query | null \| string (máx. largo 80) | no |  |
| `todos` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/operabilidad/fallos/{fallo_id}/reintento`

Reintentar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `fallo_id` | path | integer | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🌐 `GET /readiness`

Readiness

Consulta real a la base y a las migraciones; 503 si no responde.

Respuestas: 200

### 🌐 `GET /salud`

Salud

Respuestas: 200

### 🌐 `GET /version`

Version

Respuestas: 200


## Pasarelas de pago

Configuración de pasarelas y su conciliación.

### 🔒 `POST /cafeteria/conciliacion-getnet/transacciones/{referencia}/confirmar-pago`

Confirmar Pago

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `referencia` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/conciliacion-getnet/transacciones/{referencia}/decision`

Decidir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `referencia` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `tipo` | string (patrón ^(venta|reversa)$) | sí | Tipo |
| `decision` | string (patrón ^(aceptar_diferencia|rechazar)$) | sí | Decision |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/conciliacion-getnet/turnos/{turno_id}/subtotal`

Subtotal Turno

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `turno_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/conciliacion-getnet/{sucursal_id}`

Estado

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `todas` | query | boolean | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/conciliacion-getnet/{sucursal_id}/lotes`

Importar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `fecha_liquidacion` | string (mín. largo 10; máx. largo 10) | sí | Fecha Liquidacion |
| `lineas` | lista de Linea | sí | Lineas |
| `origen` | string (patrón ^(simulado|real)$) | no | Origen Por defecto `"simulado"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/conciliacion-getnet/{sucursal_id}/pagos-sin-liquidar`

Pagos Sin Liquidar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `desde` | query | string (date) | sí |  |
| `hasta` | query | string (date) | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/pasarelas`

Listar

Respuestas: 200, 401, 403

### 🔒 `POST /cafeteria/pasarelas/politica`

Politica

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `pago_online_obligatorio` | boolean | sí | Pago Online Obligatorio |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/pasarelas/{proveedor}`

Configurar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `activa` | boolean \| null | no | Activa |
| `entorno` | null \| string (patrón ^(sandbox|produccion)$) | no | Entorno |
| `prioridad` | integer (mín. 1.0; máx. 999.0) \| null | no | Prioridad |
| `comercio_id` | null \| string (máx. largo 120) | no | Comercio Id |
| `credenciales` | null \| servicio__cafeteria__rutas_pasarelas__CredencialesBody | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/pasarelas/{proveedor}/probar`

Probar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422


## Personal

Turnos y asistencia del equipo.

### 🔒 `POST /cafeteria/personal/remuneraciones/{periodo}`

Calcular

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `periodo` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `personas` | lista de Persona | sí | Personas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/personal/remuneraciones/{periodo}`

Ver

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `periodo` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/personal/remuneraciones/{periodo}/planilla`

Planilla

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `periodo` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `modo` | string (patrón ^(simulado|real)$) | no | Modo Por defecto `"simulado"`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/personal/{sucursal_id}/turnos`

Registrar Turno

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `persona_ref` | string (mín. largo 3; máx. largo 12) | sí | Persona Ref |
| `turno` | string (patrón ^(manana|tarde|noche|partido)$) | sí | Turno |
| `inicio` | null \| string (date-time) | no | Inicio |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/personal/{sucursal_id}/turnos`

Turnos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `persona_ref` | query | null \| string (máx. largo 12) | no |  |

Respuestas: 200, 401, 403, 422


## Promociones y experimentos

Promociones y su medición.

### 🔒 `GET /cafeteria/experimentos/sucursales/{sucursal_id}`

Listar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/experimentos/sucursales/{sucursal_id}`

Planear

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `hipotesis` | string (mín. largo 10; máx. largo 600) | sí | Hipotesis |
| `kpi_primario` | string (patrón ^(ventas_netas_clp|unidades|cuentas|margen_clp)$) | sí | Kpi Primario |
| `periodo_desde` | string (date) | sí | Periodo Desde |
| `periodo_hasta` | string (date) | sí | Periodo Hasta |
| `base_desde` | string (date) | sí | Base Desde |
| `base_hasta` | string (date) | sí | Base Hasta |
| `grupo_comparable` | string (mín. largo 5; máx. largo 300) | sí | Grupo Comparable |
| `exclusiones` | lista de string | sí | Exclusiones |
| `minimo_dias_evidencia` | integer (mín. 1.0; máx. 366.0) | sí | Minimo Dias Evidencia |
| `presupuesto_clp` | integer (mín. 0.0; máx. 10000000000.0) | sí | Presupuesto Clp |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/experimentos/sucursales/{sucursal_id}/{experimento_id}/plan`

Nueva Version

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `experimento_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `hipotesis` | string (mín. largo 10; máx. largo 600) | sí | Hipotesis |
| `kpi_primario` | string (patrón ^(ventas_netas_clp|unidades|cuentas|margen_clp)$) | sí | Kpi Primario |
| `periodo_desde` | string (date) | sí | Periodo Desde |
| `periodo_hasta` | string (date) | sí | Periodo Hasta |
| `base_desde` | string (date) | sí | Base Desde |
| `base_hasta` | string (date) | sí | Base Hasta |
| `grupo_comparable` | string (mín. largo 5; máx. largo 300) | sí | Grupo Comparable |
| `exclusiones` | lista de string | sí | Exclusiones |
| `minimo_dias_evidencia` | integer (mín. 1.0; máx. 366.0) | sí | Minimo Dias Evidencia |
| `presupuesto_clp` | integer (mín. 0.0; máx. 10000000000.0) | sí | Presupuesto Clp |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/experimentos/{experimento_id}`

Ver

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `experimento_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/experimentos/{experimento_id}/cancelacion`

Cancelar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `experimento_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 10; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/experimentos/{experimento_id}/cierre`

Cerrar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `experimento_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/experimentos/{experimento_id}/decision`

Decision

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `experimento_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `decision` | string (mín. largo 5; máx. largo 300) | sí | Decision |
| `motivo` | string (mín. largo 10; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/experimentos/{experimento_id}/exposicion`

Exposicion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `experimento_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `fecha` | string (date) | sí | Fecha |
| `descripcion` | string (mín. largo 5; máx. largo 300) | sí | Descripcion |
| `expuestos` | integer (mín. 0.0; máx. 10000000.0) | sí | Expuestos |
| `promocion_simultanea` | boolean | no | Promocion Simultanea Por defecto `false`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/experimentos/{experimento_id}/inicio`

Iniciar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `experimento_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/promociones/politica`

Fijar Politica

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `margen_minimo_pct` | number (mín. 0.0) \| string | sí | Margen Minimo Pct |
| `ventana_dias` | integer (mín. 1.0; máx. 60.0) | sí | Ventana Dias |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/promociones/sucursales/{sucursal_id}`

Listar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `estado` | query | null \| string (patrón ^(propuesta|bloqueada|aprobada|rechazada|activa|cerrada)$) | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/promociones/sucursales/{sucursal_id}/candidatos`

Candidatos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/promociones/sucursales/{sucursal_id}/propuestas`

Proponer

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `items` | lista de Item | sí | Items |
| `descuento_pct` | number \| string | sí | Descuento Pct |
| `demanda_base_diaria` | number (mín. 0.0; máx. 100000.0) \| string | no | Demanda Base Diaria Por defecto `"0"`. |
| `incremento_demanda_pct` | number (mín. 0.0; máx. 1000.0) \| string | no | Incremento Demanda Pct Por defecto `"0"`. |
| `capacidad_diaria` | integer (mín. 1.0; máx. 100000.0) \| null | no | Capacidad Diaria |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/promociones/{promocion_id}`

Ver

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `promocion_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/promociones/{promocion_id}/activacion`

Activar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `promocion_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/promociones/{promocion_id}/cierre`

Cerrar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `promocion_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/promociones/{promocion_id}/decision`

Decidir

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `promocion_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `aprobar` | boolean | sí | Aprobar |
| `motivo` | null \| string (máx. largo 300) | no | Motivo |

Respuestas: 200, 401, 403, 409, 422


## Público

Club de clientes y eventos públicos. Sin cookie, con límite de uso.

### 🔑 `GET /api/v1/public/availability`

Availability

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `branch` | query | null \| string | no |  |
| `authorization` | header | null \| string | no |  |

Respuestas: 200, 401, 422, 429

### 🔑 `GET /api/v1/public/catalog`

Carta pública vigente

Solo la última revisión publicada; sin datos internos ni personales.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `branch` | query | null \| string | no |  |
| `menu` | query | null \| string | no |  |
| `if-none-match` | header | null \| string | no |  |
| `authorization` | header | null \| string | no |  |

Respuestas: 200, 401, 422, 429

### 🔑 `GET /api/v1/public/categories`

Categories

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `branch` | query | null \| string | no |  |
| `menu` | query | null \| string | no |  |
| `authorization` | header | null \| string | no |  |

Respuestas: 200, 401, 422, 429

### 🔑 `POST /api/v1/public/orders`

Crear un pedido web

Idempotente; con límite por IP y por mesa. Devuelve token privado y código de retiro de 5 caracteres.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `branch` | query | null \| string | no |  |
| `idempotency-key` | header | null \| string | no |  |
| `authorization` | header | null \| string | no |  |

Respuestas: 202, 401, 409, 422, 429

### 🔑 `GET /api/v1/public/orders/{token}`

Ver Pedido

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `token` | path | string | sí |  |
| `authorization` | header | null \| string | no |  |

Respuestas: 200, 401, 422, 429

### 🔑 `GET /api/v1/public/orders/{token}/pickup-qr`

Qr De Retiro

QR (SVG) del código de retiro. Solo tras pago confirmado; con pago pendiente responde 409.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `token` | path | string | sí |  |
| `authorization` | header | null \| string | no |  |

Respuestas: 200, 401, 422, 429

### 🌐 `POST /publico/club/consentimiento`

Consentimiento

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `q` | string (mín. largo 2; máx. largo 80) | sí | Q |
| `consentimiento_whatsapp` | boolean | sí | Consentimiento Whatsapp |

Respuestas: 200, 409, 422

### 🌐 `GET /publico/club/mis-puntos`

Consultar puntos del club

**Sin autenticación**: identifica al socio por celular, RUN o código. Solo límite por IP: ver el issue de seguridad del club.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `q` | query | string (mín. largo 2; máx. largo 80) | sí |  |

Respuestas: 200, 422

### 🌐 `GET /publico/eventos`

Eventos Publicos

Eventos vigentes próximos para la landing (cacheable, con rate limit).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `If-None-Match` | header | null \| string | no |  |

Respuestas: 200, 422


## Salón y pedidos

Encargos y pedidos programados.

### 🔒 `POST /cafeteria/cuentas`

Abrir una cuenta

Cuenta de mesa, para llevar o mostrador. Todo cobro, línea y comanda cuelga de una cuenta.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/cuentas/{cuenta_id}`

Ver Cuenta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/cuentas/{cuenta_id}/anular`

Anular una cuenta vacía

Solo una cuenta abierta sin consumo ni cobros (total 0): la mesa queda libre. Exige `motivo` (mínimo 5 caracteres) y `Idempotency-Key`; queda auditada. No mueve dinero ni stock; una cuenta con consumo se cancela por unidad y una con cobros se revierte.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/cuentas/{cuenta_id}/canje-fidelizacion`

Canje Fidelizacion Cuenta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `codigo` | null \| string (máx. largo 40) | no | Codigo |
| `puntos` | integer (mín. 1.0; máx. 1000000.0) \| null | no | Puntos |
| `tipo` | null \| string (máx. largo 20) | no | Tipo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/cuentas/{cuenta_id}/cliente`

Vincular Cliente Cuenta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `cliente_id` | null \| string (máx. largo 80) | no | Cliente Id |
| `socio_id` | null \| string (máx. largo 80) | no | Socio Id |
| `telefono` | null \| string (máx. largo 40) | no | Telefono |
| `desvincular` | boolean | no | Desvincular Por defecto `false`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/cuentas/{cuenta_id}/comandas`

Enviar comanda a cocina

Envía las unidades registradas a su estación: una comanda por estación y por envío.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/cuentas/{cuenta_id}/detalle`

Detalle

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/cuentas/{cuenta_id}/guias`

Registrar Guia

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/cuentas/{cuenta_id}/lineas`

Agregar líneas a la cuenta

Congela el precio y la versión de la receta de cada línea y crea una unidad de consumo por cantidad.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/cuentas/{cuenta_id}/pagos`

Registrar un pago

Medios: efectivo, tarjeta o transferencia. Solo un pago confirmado reduce el saldo; uno pendiente o rechazado no lo cambia. Una referencia externa no puede repetirse en otro pago.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cuenta_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/encargos/{sucursal_id}`

Encargos

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/encargos/{tipo}/{encargo_id}/revision`

Revisar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `tipo` | path | string (uno de: `orden`, `pedido`) | sí |  |
| `encargo_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `lineas` | lista de LineaRevisada | sí | Lineas |
| `motivo` | string (mín. largo 1; máx. largo 300) | sí | Motivo |
| `version_esperada` | integer (mín. 1.0) | sí | Version Esperada |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/mesas/{mesa_id}/qr`

Gestionar Qr Mesa

ADR-0020. `emitir` (administración, gerencia) rota el QR y devuelve token y PIN una sola vez; no es idempotente a
propósito (guardar la respuesta dejaría el PIN en claro). `cerrar` y `abrir` (caja, administración, gerencia) sí lo son.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `mesa_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422


## Seguridad

Eventos y observabilidad de seguridad.

### 🔒 `GET /perimetro`

Ver Perimetro

Todo el perímetro para administración y dueño; el resto solo ve la sociedad de su sesión.

Respuestas: 200, 401, 403

### 🔒 `GET /perimetro/estado`

Estado Del Perimetro

Respuestas: 200, 401, 403

### 🔒 `POST /perimetro/simulador/sembrar`

Sembrar

Respuestas: 200, 401, 403, 409

### 🔒 `POST /perimetro/sociedades`

Crear Sociedad

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `id` | string | sí | Id |
| `rut` | string | sí | Rut |
| `razon_social` | string | sí | Razon Social |

Respuestas: 201, 401, 403, 409, 422

### 🔒 `POST /perimetro/sociedades/{sociedad_id}/unidades`

Crear Unidad

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sociedad_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string | sí | Nombre |
| `tiene_pos` | boolean | sí | Tiene Pos |

Respuestas: 201, 401, 403, 409, 422

### 🔒 `POST /seguridad/ips-bloqueadas`

Bloquear Ip

Respuestas: 200, 401, 403, 409, 422

### 🔒 `DELETE /seguridad/ips-bloqueadas/{ip}`

Desbloquear Ip

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `ip` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /seguridad/observabilidad`

Observabilidad

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `horas` | query | integer (mín. 1; máx. 168) | no |  |
| `tipo` | query | null \| string (máx. largo 60) | no |  |
| `severidad` | query | null \| string (máx. largo 20) | no |  |
| `buscar` | query | null \| string (máx. largo 120) | no |  |
| `pagina` | query | integer (mín. 1) | no |  |
| `por_pagina` | query | integer (mín. 1; máx. 100) | no |  |

Respuestas: 200, 401, 403, 422


## Sesión y acceso

Contexto del usuario: roles, sucursales, empresa y formato de números.

### 🔒 `GET /accesos`

Ver Accesos

Respuestas: 200, 401, 403

### 🔒 `POST /accesos`

Conceder Acceso

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario_id` | string (mín. largo 1; máx. largo 64) | sí | Usuario Id |
| `rol` | string (mín. largo 1; máx. largo 32) | sí | Rol |
| `sucursal_id` | null \| string (máx. largo 64) | no | Sucursal Id |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /accesos/retirar`

Retirar Acceso

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario_id` | string (mín. largo 1; máx. largo 64) | sí | Usuario Id |
| `rol` | string (mín. largo 1; máx. largo 32) | sí | Rol |
| `sucursal_id` | null \| string (máx. largo 64) | no | Sucursal Id |

Respuestas: 200, 401, 403, 409, 422

### 🌐 `GET /auth/google`

Iniciar Login Google

Respuestas: 200

### 🌐 `GET /auth/google/callback`

Callback Login Google

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `state` | query | null \| string | no |  |
| `code` | query | null \| string | no |  |
| `error` | query | null \| string | no |  |

Respuestas: 200, 422

### 🌐 `GET /auth/google/estado`

Estado Login Google

Respuestas: 200

### 🌐 `POST /auth/google/totp`

Completar Login Google Totp

Segundo paso del login Google de un administrador con TOTP activo.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `codigo` | string (mín. largo 6; máx. largo 16) | sí | Codigo |

Respuestas: 200, 409, 422

### 🔒 `GET /cafeteria/yo`

Contexto del usuario

Roles, sucursales visibles, empresa, `admin_plataforma` y `formato` (cómo se ven los montos). El front construye el menú y los montos con esto.

Respuestas: 200, 401, 403

### 🔒 `POST /cuenta/2fa`

Iniciar 2Fa

Genera el secreto TOTP pendiente: el factor activo queda intacto
hasta confirmar. SEC-A02 (#327): con 2FA ya activo (reenrolamiento)
exige la clave actual — una sesión capturada no puede reemplazar el
autenticador.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `clave` | string (mín. largo 1) | sí | Clave |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `DELETE /cuenta/2fa`

Desactivar 2Fa

SEC-A02 (#327): desactivar exige la clave actual (reautenticación):
una sesión capturada no puede eliminar el segundo factor.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `clave` | string (mín. largo 1) | sí | Clave |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cuenta/2fa/activar`

Activar 2Fa

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `codigo` | string (mín. largo 6; máx. largo 16) | sí | Codigo |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cuenta/2fa/codigos-respaldo`

Rotar Codigos Respaldo

Regenera 8 códigos de respaldo. Exige clave actual. Se muestran una sola vez.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `clave` | string (mín. largo 1) | sí | Clave |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cuenta/2fa/estado`

Estado 2Fa

Respuestas: 200, 401, 403

### 🔒 `GET /cuenta/2fa/qr`

Qr 2Fa

QR (SVG) del secreto PENDIENTE: escaneable por Google Authenticator.

SEC-A02 (#327): el secreto activo nunca se expone; el QR sirve solo
durante el alta en curso.

Respuestas: 200, 401, 403

### 🔒 `POST /cuenta/clave`

Cambiar Clave Propia

Self-service: cambia la propia clave y revoca el resto de sesiones.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `clave_actual` | string (mín. largo 1; máx. largo 200) | sí | Clave Actual |
| `clave_nueva` | string (mín. largo 12; máx. largo 200) | sí | Clave Nueva |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /roles`

Listar Roles Catalogo

Catálogo transversal de roles habilitados para la empresa (#323).

Respuestas: 200, 401, 403

### 🔒 `GET /sesion`

Ver la sesión vigente

Devuelve los datos de la sesión vigente (usuario y rol); `401` si no hay sesión.

Respuestas: 200, 401, 403, 429

### 🌐 `POST /sesion`

Iniciar sesión

Cuerpo `{usuario, clave, totp?}`. Si la cuenta tiene segundo factor y falta `totp` responde 401 con `codigo_totp_requerido` en `detail`; un código ya usado se rechaza. Tras 5 intentos fallidos en 5 minutos se frena (429). Fija la cookie `sid`.

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario` | string | sí | Usuario |
| `clave` | string | sí | Clave |
| `totp` | null \| string (mín. largo 6; máx. largo 16) | no | Totp |

Respuestas: 200, 409, 422, 429

### 🌐 `DELETE /sesion`

Cerrar sesión

Invalida la sesión en el servidor y borra la cookie `sid`.

Respuestas: 200, 409, 429

### 🔒 `GET /usuarios`

Listar Usuarios

Respuestas: 200, 401, 403

### 🔒 `POST /usuarios`

Alta Usuario

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 1; máx. largo 100) | sí | Nombre |
| `rol` | string (patrón ^(super_admin|dueno|administrador|admin_hotel|admin_plataforma|recepcion|caja|aseo)$) | sí | Rol |
| `clave` | string (mín. largo 6; máx. largo 200) | sí | Clave |
| `email` | null \| string (máx. largo 320; patrón ^[^@\s]+@[^@\s]+\.[^@\s]+$) | no | Email |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /usuarios/cambios-rol`

Listar Cambios De Rol

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `estado` | query | null \| string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /usuarios/cambios-rol/{cambio_id}/aprobacion`

Aprobar Cambio De Rol

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cambio_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `comentario` | null \| string (máx. largo 300) | no | Comentario |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /usuarios/cambios-rol/{cambio_id}/rechazo`

Rechazar Cambio De Rol

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `cambio_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `comentario` | null \| string (máx. largo 300) | no | Comentario |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /usuarios/{usuario_id}/baja`

Baja Usuario

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `usuario_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /usuarios/{usuario_id}/clave`

Cambiar Clave Usuario

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `usuario_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `clave` | string (mín. largo 6; máx. largo 200) | sí | Clave |
| `clave_actual` | null \| string | no | Clave Actual |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /usuarios/{usuario_id}/email`

Vincular Email Usuario

#352: la administración de plataforma vincula o desvincula el correo de
Google con que entra un usuario. Un correo pertenece a un solo usuario.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `usuario_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `email` | null \| string (máx. largo 320; patrón ^[^@\s]+@[^@\s]+\.[^@\s]+$) | no | Email |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /usuarios/{usuario_id}/revocacion`

Revocar Usuario

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `usuario_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /usuarios/{usuario_id}/rol`

Solicitar Cambio De Rol

Pide cambiar el rol de una cuenta. Nunca se aplica solo: lo valida la administración del hotel.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `usuario_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `rol` | string (patrón ^(super_admin|dueno|administrador|admin_hotel|admin_plataforma|recepcion|caja|aseo)$) | sí | Rol |
| `motivo` | null \| string (máx. largo 300) | no | Motivo |

Respuestas: 200, 401, 403, 409, 422


## Sucursales

Datos y configuración por sucursal.

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/carta`

Carta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/carta-publica`

Estado Carta Publica

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/carta/importar`

Importar Carta

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/cuentas-abiertas`

Cuentas Abiertas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/estaciones/resumen`

Resumen Estaciones

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/estaciones/{estacion}/entregar-rezagados`

Entregar Rezagados

Marca entregados los listos con más de 24 h (tope por llamada; conserva auditoría).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `estacion` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/estaciones/{estacion}/historico`

Historico Estacion

Listos antiguos (>30 min) y entregados recientes para la grilla Histórico del KDS.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `estacion` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/estaciones/{estacion}/pendientes`

Pendientes

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `estacion` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/inventario/importar`

Importar

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `insumos` | lista de InsumoIn | no | Insumos |
| `recetas` | lista de RecetaIn | no | Recetas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/mesas`

Mesas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/mesas-qr`

Estado Qr Mesas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/mesas/asegurar`

Asegurar Mesas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `cantidad` | integer (mín. 1.0; máx. 100.0) | sí | Cantidad |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/pedidos-web`

Pedidos Web Pendientes

Pedidos por internet abiertos de ese local (el panel «Pedidos web» de la caja).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/pedidos-web/avisos/{aviso_id}/manual`

Marcar Aviso Como Manual

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `aviso_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/pedidos-web/cuentas/{cuenta_id}/aviso-listo`

Reenviar Aviso Listo

Reenvía / regenera el aviso de pedido listo (enlace WhatsApp listo para abrir).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `cuenta_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/pedidos-web/{codigo}`

Buscar Pedido Web

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `codigo` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/productos/{producto_id}/ficha`

Actualizar Ficha Producto

Gerencia actualiza descripción y nota comercial del producto (borrador hasta publicar).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `producto_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/productos/{producto_id}/precio`

Cambiar Precio

Gerencia cambia el precio de un producto en una sucursal. Caja y cocina lo usan ya; el público, al publicar la carta.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `producto_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/salon`

Ver Salon

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/distribuciones`

Guardar Distribucion

Guarda cómo está el salón ahora. Con un nombre que ya existe, lo reemplaza.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | string (mín. largo 1; máx. largo 60) | sí | Nombre |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `DELETE /cafeteria/sucursales/{sucursal_id}/salon/distribuciones/{distribucion_id}`

Borrar Distribucion

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `distribucion_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/distribuciones/{distribucion_id}/aplicar`

Aplicar Distribucion

Pone cada mesa guardada donde estaba. Una mesa con cuenta abierta no se guarda fuera del salón: se informa y se deja donde está.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `distribucion_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/salon/equipo`

Equipo Salon

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `PUT /cafeteria/sucursales/{sucursal_id}/salon/mesas`

Mover Mesas

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `mesas` | lista de MesaCambio | sí | Mesas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas`

Agregar Mesa

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `nombre` | null \| string (mín. largo 1; máx. largo 40) | no | Nombre |
| `pos_x` | integer (mín. 0.0; máx. 5000.0) | sí | Pos X |
| `pos_y` | integer (mín. 0.0; máx. 5000.0) | sí | Pos Y |
| `ancho_cm` | integer (mín. 30.0; máx. 400.0) | no | Ancho Cm Por defecto `80`. |
| `alto_cm` | integer (mín. 30.0; máx. 400.0) | no | Alto Cm Por defecto `80`. |
| `forma` | string (uno de: `cuadrada`, `redonda`, `rectangular`) | no | Forma Por defecto `"cuadrada"`. |
| `asientos` | integer (mín. 1.0; máx. 30.0) | no | Asientos Por defecto `2`. |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/eliminar`

Eliminar Mesas

Elimina varias mesas sin uso de una vez (todo o nada). Para mesas creadas por error; las que tienen historial se guardan fuera del salón.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `mesa_ids` | lista de string | sí | Mesa Ids |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/fusionar`

Fusionar Mesas

Junta 2 o más mesas en una: ocupa el rectángulo que cubre a todas y suma sus asientos. Las originales quedan guardadas y se pueden separar.
No se juntan mesas con una cuenta abierta (juntar cuentas es otra operación).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `mesa_ids` | lista de string | sí | Mesa Ids |
| `nombre` | null \| string (mín. largo 1; máx. largo 40) | no | Nombre |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/lote`

Agregar Mesas

Varias mesas nuevas de una vez (todo o nada), cada una con su posición.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `mesas` | lista de MesaNueva | sí | Mesas |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/unir-cuentas`

Unir Cuentas Salon

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `mesa_ids` | lista de string | sí | Mesa Ids |
| `mesa_destino_id` | string (mín. largo 1; máx. largo 40) | sí | Mesa Destino Id |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `DELETE /cafeteria/sucursales/{sucursal_id}/salon/mesas/{mesa_id}`

Eliminar Mesa

Elimina una mesa sin uso. Con cuenta abierta, juntada o con historial responde 409 y explica qué hacer.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mesa_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/{mesa_id}/cliente`

Vincular Cliente Mesa

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mesa_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `socio_id` | null \| string (mín. largo 1; máx. largo 64) | no | Socio Id |
| `cliente_id` | null \| string (mín. largo 1; máx. largo 64) | no | Cliente Id |
| `telefono` | null \| string (mín. largo 8; máx. largo 40) | no | Telefono |
| `nombre` | null \| string (mín. largo 2; máx. largo 120) | no | Nombre |
| `run` | null \| string (máx. largo 20) | no | Run |
| `correo` | null \| string (máx. largo 120) | no | Correo |
| `consentimiento_whatsapp` | boolean \| null | no | Consentimiento Whatsapp |
| `inscribir_club` | boolean \| null | no | Inscribir Club |
| `preferencias` | null \| string (máx. largo 240) | no | Preferencias |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/{mesa_id}/comensales`

Fijar Comensales

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mesa_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `comensales` | integer (mín. 1.0; máx. 30.0) | sí | Comensales |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/{mesa_id}/cuenta-pedida`

Marcar Cuenta Pedida

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mesa_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/{mesa_id}/estado`

Fijar Estado Mesa

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mesa_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `estado` | string (uno de: `libre`, `esperando_atencion`, `en_preparacion`, `lista_retiro`, `servida`, `cuenta_pedida`, `por_limpiar`) | sí | Estado |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/{mesa_id}/responsable`

Asignar Responsable

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mesa_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `usuario_id` | null \| string (mín. largo 1; máx. largo 64) | no | Usuario Id |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/{mesa_id}/separar`

Separar Mesa

Deshace una unión: las mesas originales vuelven donde estaban y la mesa unida se guarda (no se borra: puede tener historial).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mesa_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `POST /cafeteria/sucursales/{sucursal_id}/salon/mesas/{mesa_id}/trasladar`

Trasladar Mesa Salon

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `mesa_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `mesa_destino_id` | string (mín. largo 1; máx. largo 40) | sí | Mesa Destino Id |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/salon/parametros`

Obtener Parametros Salon

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422

### 🔒 `PUT /cafeteria/sucursales/{sucursal_id}/salon/parametros`

Actualizar Parametros Salon

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `idempotency-key` | header | null \| string | no |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `horarios` | lista de HorarioDiaIn \| null | no | Horarios |
| `permanencia_ambar_min` | integer (mín. 5.0; máx. 240.0) \| null | no | Permanencia Ambar Min |
| `permanencia_alerta_min` | integer (mín. 10.0; máx. 480.0) \| null | no | Permanencia Alerta Min |
| `espera_sin_pedido_min` | integer (mín. 1.0; máx. 120.0) \| null | no | Espera Sin Pedido Min |
| `cocina_min` | integer (mín. 1.0; máx. 180.0) \| null | no | Cocina Min |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `PUT /cafeteria/sucursales/{sucursal_id}/salon/plano`

Definir Plano

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |

**Cuerpo**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `ancho_cm` | integer (mín. 200.0; máx. 5000.0) | sí | Ancho Cm |
| `alto_cm` | integer (mín. 200.0; máx. 5000.0) | sí | Alto Cm |
| `elementos` | lista de Elemento | no | Elementos |

Respuestas: 200, 401, 403, 409, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/salon/socios`

Buscar Socios Salon

Búsqueda de socios del Club para vincular en la ficha de mesa.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `q` | query | string | no |  |

Respuestas: 200, 401, 403, 422

### 🔒 `GET /cafeteria/sucursales/{sucursal_id}/salon/socios/{socio_id}`

Ficha Socio Salon

Ficha rápida del socio para el salón (saldo vigente, visitas, favoritos).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `sucursal_id` | path | string | sí |  |
| `socio_id` | path | string | sí |  |

Respuestas: 200, 401, 403, 422


## Webhooks de pasarelas

Entrada de eventos de pago firmados (HMAC). Sin cookie.

### 🌐 `GET /api/v1/public/webhooks/pasarelas/{proveedor}`

Estado Webhook

Permite verificar que la URL copiable existe (sin secretos).

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor` | path | string | sí |  |

Respuestas: 200, 422, 429

### ✍️ `POST /api/v1/public/webhooks/pasarelas/{proveedor}`

Webhook de pasarela de pago

Verifica `X-Fadwa-Signature` sobre el cuerpo exacto. Responde 400 proveedor inválido y 403 si la firma falta o es inválida o la pasarela está inactiva; un rechazo no actualiza el último webhook.

| Parámetro | En | Tipo | Obligatorio | Descripción |
|---|---|---|---|---|
| `proveedor` | path | string | sí |  |
| `x-fadwa-signature` | header | null \| string | no |  |
| `x-signature` | header | null \| string | no |  |

Respuestas: 200, 403, 409, 422, 429
