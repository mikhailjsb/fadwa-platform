# Modelo de datos: MER y MR (generado del esquema real)

Generado el 2026-12-22 por `scripts/generar_modelo_relacional.py` aplicando las migraciones a una base limpia. **No es documentación escrita a mano**: refleja lo que PostgreSQL tiene.

- **154 tablas**, **224 claves foráneas**, 70 migraciones aplicadas (última `0146_mesas_fusion`).
- Tablas sin clave primaria: **0**.
- Tablas con `empresa_id`: 136; sin una FK que lo respalde: **18** (10 de negocio).
- Tablas más referenciadas: `sucursales` (34), `empresas` (27), `insumos` (16), `proveedores` (9), `lotes` (7), `cuentas` (6).

## 1. Arquitectura e integración

```mermaid
flowchart LR
  Cliente([Cliente]) --> Web[Landing web<br/>fadwa-landing]
  Web -->|Bearer, solo lectura de carta y pedidos| API
  Equipo([Equipo: caja, cocina, bodega, gestión]) --> Front[Front Next.js<br/>frontend/]
  Front -->|/api proxy, cookie de sesión| API[API FastAPI<br/>servicio/]
  API --> DB[(PostgreSQL)]
  Equipo -. Entrar con Google .-> Google[Google OAuth]
  Google -. callback /api/auth/google/callback .-> API
  Excel[Planillas xlsx/csv] --> ETL[servicio/costos/etl.py<br/>solo lectura, vista previa]
  ETL -. fase 2: confirmar .-> API
  Club[Club de puntos<br/>cafe/sistema_puntos] -->|reglas con ETag| API
```

| Servicio | Repo | Rol | Datos |
|---|---|---|---|
| Landing (`web`) | fadwa-landing | Borde público: carta, pedido, favicon, cabeceras | No guarda nada; lee la carta (legada o de la plataforma) |
| Front (`front`) | fadwa-platform `frontend/` | Pantallas operativas | Nada; todo por `/api` |
| API (`platform`) | fadwa-platform `servicio/` | Reglas de negocio, permisos, auditoría | PostgreSQL propio |
| PostgreSQL | Railway | Fuente de verdad | 154 tablas |

## 2. Modelo entidad-relación (núcleo)

Solo las entidades centrales y sus relaciones reales (claves foráneas entre ellas; las compuestas por empresa se muestran una vez).

```mermaid
erDiagram
  empresas {
    text id PK
  }
  unidades_negocio {
    text empresa_id PK
    text id PK
    text nombre
  }
  sucursales {
    text empresa_id PK
    text id PK
    text unidad_id FK
    text nombre
  }
  usuarios {
    text id PK
    text nombre
    text rol
  }
  sesiones {
    text id PK
    text usuario_id FK
  }
  membresias {
    bigint id PK
    text usuario_id FK
    text empresa_id FK
    text sucursal_id FK
    text rol
  }
  mesas {
    text empresa_id PK
    text sucursal_id PK
    text id PK
    text nombre
  }
  productos_venta {
    text empresa_id PK
    text id PK
    text nombre
    text categoria_comercial_id FK
  }
  producto_versiones {
    text empresa_id PK
    text producto_id PK
    integer version PK
  }
  receta_lineas {
    text empresa_id PK
    text producto_id PK
    integer version PK
    text insumo_id PK
  }
  insumos {
    text empresa_id PK
    text id PK
    text nombre
  }
  proveedores {
    text empresa_id PK
    text id PK
  }
  precios_compra {
    bigint id PK
    text empresa_id FK
    text insumo_id FK
    text proveedor_id FK
  }
  lotes {
    text empresa_id PK
    text id PK
    text sucursal_id FK
    text insumo_id FK
    text recepcion_id FK
  }
  movimientos_kardex {
    bigint id PK
    text empresa_id FK
    text sucursal_id FK
    text insumo_id FK
    text salida_id FK
    text lote_id FK
    text recepcion_id FK
    text ajuste_id FK
    text ubicacion_id FK
    text traslado_id FK
    text baja_id FK
    text correccion_id FK
  }
  ubicaciones {
    text empresa_id PK
    text sucursal_id PK
    text id PK
    text nombre
  }
  cuentas {
    text empresa_id PK
    text sucursal_id FK
    text id PK
    text mesa_id FK
    text cliente_id FK
    text estado
  }
  unidades_consumo {
    text empresa_id PK
    text sucursal_id FK
    text id PK
    text cuenta_id FK
    text linea_id FK
    text estado
  }
  comandas {
    text empresa_id PK
    text id PK
    text sucursal_id FK
    text cuenta_id FK
  }
  pagos {
    text empresa_id PK
    text id PK
    text sucursal_id FK
    text cuenta_id FK
    text estado
  }
  outbox_eventos {
    bigint id PK
    text estado
  }
  cuentas ||--o{ comandas : "empresa_id+sucursal_id+cuenta_id"
  sucursales ||--o{ cuentas : "empresa_id+sucursal_id"
  mesas ||--o{ cuentas : "empresa_id+sucursal_id+mesa_id"
  empresas ||--o{ insumos : "empresa_id"
  insumos ||--o{ lotes : "empresa_id+insumo_id"
  sucursales ||--o{ lotes : "empresa_id+sucursal_id"
  empresas ||--o{ membresias : "empresa_id"
  sucursales ||--o{ membresias : "empresa_id+sucursal_id"
  usuarios ||--o{ membresias : "usuario_id"
  sucursales ||--o{ mesas : "empresa_id+sucursal_id"
  insumos ||--o{ movimientos_kardex : "empresa_id+insumo_id"
  lotes ||--o{ movimientos_kardex : "empresa_id+lote_id"
  sucursales ||--o{ movimientos_kardex : "empresa_id+sucursal_id"
  ubicaciones ||--o{ movimientos_kardex : "empresa_id+sucursal_id+ubicacion_id"
  cuentas ||--o{ pagos : "empresa_id+sucursal_id+cuenta_id"
  insumos ||--o{ precios_compra : "empresa_id+insumo_id"
  proveedores ||--o{ precios_compra : "empresa_id+proveedor_id"
  productos_venta ||--o{ producto_versiones : "empresa_id+producto_id"
  empresas ||--o{ productos_venta : "empresa_id"
  empresas ||--o{ proveedores : "empresa_id"
  insumos ||--o{ receta_lineas : "empresa_id+insumo_id"
  producto_versiones ||--o{ receta_lineas : "empresa_id+producto_id+version"
  usuarios ||--o{ sesiones : "usuario_id"
  unidades_negocio ||--o{ sucursales : "empresa_id+unidad_id"
  sucursales ||--o{ ubicaciones : "empresa_id+sucursal_id"
  empresas ||--o{ unidades_negocio : "empresa_id"
```

## 3. Modelo relacional (catálogo completo)

| Tabla | Clave primaria | Columnas | Referencia a (FK) |
|---|---|---|---|
| `abonos_credito` | empresa_id, id | 8 | `facturas_mensuales` |
| `ajustes_inventario` | empresa_id, id | 9 | `conteos_inventario` |
| `ajustes_plataforma` | clave | 4 | — |
| `archivos_documentos` | id | 8 | — |
| `auditoria` | id | 7 | — |
| `auditoria_operaciones` | id | 10 | — |
| `bajas_inventario` | empresa_id, id | 10 | `insumos`, `ubicaciones` |
| `bodega_movimientos` | id | 11 | `insumos`, `recepciones`, `sucursales` |
| `cafeteria_equivalencias_proveedor` | empresa_id, id | 8 | `insumos`, `proveedores` |
| `cafeteria_reposicion` | empresa_id, sucursal_id, insumo_id | 11 | `insumos`, `proveedores`, `sucursales` |
| `caja_dias` | empresa_id, sucursal_id, fecha, version | 9 | `sucursales` |
| `caja_movimientos` | empresa_id, id | 16 | `caja_turnos`, `pagos`, `reversas_pago`, `sucursales` |
| `caja_turnos` | empresa_id, id | 22 | `caja_turnos`, `sucursales` |
| `cambios_rol` | id | 13 | `usuarios` |
| `carta_categorias` | empresa_id, id | 8 | `empresas` |
| `carta_sucursal` | empresa_id, sucursal_id, producto_id | 5 | `producto_versiones`, `sucursales` |
| `cartola_movimientos` | id | 10 | `cartolas_bancarias` |
| `cartolas_bancarias` | id | 13 | — |
| `catalogo_ciclo_vida_eventos` | id | 11 | `catalogo_ciclo_vida_propuestas`, `empresas` |
| `catalogo_ciclo_vida_propuestas` | empresa_id, id | 20 | `empresas` |
| `catalogo_revision_items` | empresa_id, sucursal_id, revision, producto_id | 5 | `catalogo_revisiones`, `producto_versiones` |
| `catalogo_revision_variantes` | empresa_id, sucursal_id, revision, producto_id, variante_id | 8 | `catalogo_revision_items` |
| `catalogo_revisiones` | empresa_id, sucursal_id, revision | 6 | `sucursales` |
| `cierres_mensuales` | empresa_id, anio, mes | 12 | — |
| `claves_idempotencia` | empresa_id, clave | 6 | — |
| `clientes_credito` | empresa_id, id | 6 | `empresas` |
| `comanda_eventos` | id | 9 | `comandas`, `unidades_consumo` |
| `comandas` | empresa_id, id | 8 | `cuentas` |
| `comisiones_medios` | empresa_id, medio | 10 | — |
| `conciliaciones_bancarias` | id | 11 | `cartola_movimientos` |
| `conteos_inventario` | empresa_id, id | 10 | `insumos`, `sucursales`, `ubicaciones` |
| `core_bodegas` | id | 6 | — |
| `core_stock_bodega` | producto_id, bodega_codigo | 4 | `core_bodegas`, `productos` |
| `correcciones_importe` | empresa_id, id | 8 | `facturas_compra` |
| `correcciones_recepcion` | empresa_id, id | 11 | `recepcion_lineas`, `sucursales` |
| `cotizaciones_proveedor` | empresa_id, id | 12 | `insumos`, `proveedores` |
| `cuentas` | empresa_id, id | 14 | `clientes_credito`, `mesas`, `sucursales` |
| `cuentas_por_pagar` | id | 13 | `documentos_proveedor` |
| `custodia_aplicaciones` | empresa_id, deposito_id, movimiento_id | 4 | `custodia_depositos`, `custodia_recepciones` |
| `custodia_conciliaciones` | empresa_id, id | 11 | `custodia_depositos`, `empresas` |
| `custodia_depositos` | empresa_id, id | 9 | — |
| `custodia_recepciones` | empresa_id, movimiento_id | 8 | `caja_movimientos` |
| `cxp_movimientos` | id | 11 | `cuentas_por_pagar`, `documentos_proveedor` |
| `descongelaciones` | empresa_id, id | 15 | `lotes`, `sucursales` |
| `diferencias_abastecimiento` | empresa_id, id | 16 | `facturas_compra`, `ordenes_compra` |
| `distribuciones_salon` | empresa_id, sucursal_id, id | 7 | `sucursales` |
| `documento_venta_eventos` | id | 7 | `documentos_venta` |
| `documentos_proveedor` | id | 32 | `archivos_documentos`, `documentos_proveedor`, `importaciones_productos` |
| `documentos_venta` | empresa_id, id | 16 | `cuentas`, `pagos` |
| `empresa_modulos` | empresa_id, modulo | 4 | — |
| `empresa_servicios` | empresa_id, servicio | 2 | `empresas` |
| `empresas` | id | 4 | — |
| `encargo_revisiones` | empresa_id, id | 13 | `sucursales` |
| `equivalencias_proveedor` | id | 10 | `productos` |
| `evaluaciones_modelo` | empresa_id, id | 12 | `versiones_modelo` |
| `experiencias` | empresa_id, id | 15 | `experiencias`, `sucursales` |
| `experimento_eventos` | id | 7 | `experimentos` |
| `experimento_planes` | empresa_id, experimento_id, version | 15 | `experimentos` |
| `experimento_resultados` | empresa_id, experimento_id | 9 | `experimentos` |
| `experimentos` | empresa_id, id | 8 | `sucursales` |
| `exportacion_items` | empresa_id, lote_id, linea | 14 | `exportaciones_contables` |
| `exportaciones_contables` | empresa_id, id | 17 | `empresas` |
| `factura_lineas` | empresa_id, factura_id, linea | 11 | `facturas_compra`, `insumos` |
| `factura_mensual_guias` | empresa_id, factura_id, guia_id | 4 | `facturas_mensuales`, `guias` |
| `facturas_compra` | empresa_id, id | 14 | `ordenes_compra`, `proveedores` |
| `facturas_mensuales` | empresa_id, id | 16 | `clientes_credito`, `sucursales` |
| `fallos_integracion` | id | 14 | `outbox_eventos` |
| `fidelizacion_migraciones` | empresa_id, id | 12 | `empresas` |
| `fidelizacion_movimientos` | empresa_id, id | 11 | `empresas`, `fidelizacion_socios` |
| `fidelizacion_reglas` | id | 13 | — |
| `fidelizacion_socios` | empresa_id, id | 9 | `empresas` |
| `financiamiento_decisiones` | empresa_id, financiamiento_id | 8 | `financiamiento_ofertas`, `financiamientos` |
| `financiamiento_ofertas` | empresa_id, id | 11 | `financiamientos` |
| `financiamientos` | empresa_id, id | 8 | `empresas` |
| `getnet_decisiones` | id | 9 | `getnet_transacciones` |
| `getnet_lotes` | empresa_id, id | 12 | `sucursales` |
| `getnet_transacciones` | empresa_id, referencia, tipo | 13 | `getnet_lotes`, `sucursales` |
| `guia_unidades` | empresa_id, unidad_id | 3 | `guias`, `unidades_consumo` |
| `guias` | empresa_id, id | 10 | `clientes_credito`, `cuentas` |
| `importaciones_productos` | id | 13 | — |
| `insumos` | empresa_id, id | 9 | `empresas` |
| `lineas_cuenta` | empresa_id, id | 12 | `cuentas`, `producto_versiones` |
| `listas_compra_semanales` | empresa_id, sucursal_id, semana | 6 | `sucursales` |
| `lote_condiciones` | id | 6 | `lotes` |
| `lote_eventos` | id | 7 | `lotes` |
| `lotes` | empresa_id, id | 14 | `insumos`, `recepciones`, `sucursales` |
| `membresias` | id | 5 | `empresas`, `sucursales`, `usuarios` |
| `mesas` | empresa_id, sucursal_id, id | 14 | `sucursales` |
| `mesas_qr` | empresa_id, sucursal_id, mesa_id | 12 | `mesas` |
| `mi_competidores` | empresa_id, id | 11 | `empresas` |
| `mi_evento_propuestas` | empresa_id, id | 18 | `empresas`, `mi_eventos_locales`, `sucursales` |
| `mi_eventos_locales` | empresa_id, id | 15 | `empresas`, `sucursales` |
| `mi_fuente_eventos` | id | 8 | `empresas`, `mi_fuentes` |
| `mi_fuentes` | empresa_id, id | 19 | `empresas`, `mi_competidores` |
| `mi_observaciones` | empresa_id, id | 13 | `empresas`, `mi_fuentes`, `mi_recolecciones` |
| `mi_recolecciones` | empresa_id, id | 15 | `empresas`, `mi_fuentes` |
| `mi_senales` | empresa_id, id | 24 | `empresas`, `mi_competidores`, `mi_fuentes`, `mi_observaciones` |
| `movimientos_kardex` | id | 18 | `ajustes_inventario`, `bajas_inventario`, `correcciones_recepcion`, `insumos`, `lotes`, `recepciones`, `salidas_inventario`, `sucursales`, `traslados_inventario`, `ubicaciones` |
| `movimientos_stock` | id | 10 | `importaciones_productos`, `productos` |
| `notas_credito_compra` | empresa_id, id | 14 | `facturas_compra`, `proveedores`, `reclamos_compra` |
| `notificacion_lecturas` | empresa_id, notificacion_id, usuario_id | 4 | `notificaciones` |
| `notificacion_push` | empresa_id, notificacion_id | 5 | `notificaciones` |
| `notificaciones` | empresa_id, id | 10 | — |
| `orden_lineas` | empresa_id, orden_id, linea | 7 | `insumos`, `ordenes_compra` |
| `ordenes_compra` | empresa_id, id | 14 | `proveedores`, `solicitudes_compra`, `sucursales` |
| `outbox_consumos` | consumidor, evento_id | 3 | `outbox_eventos` |
| `outbox_eventos` | id | 10 | — |
| `pagos` | empresa_id, id | 13 | `cuentas` |
| `pagos_proveedor` | empresa_id, id | 10 | `proveedores` |
| `pagos_proveedor_anulaciones` | empresa_id, pago_id | 5 | `pagos_proveedor` |
| `pagos_proveedor_aplicaciones` | id | 7 | `facturas_compra`, `pagos_proveedor` |
| `pedidos_compras_recibidos` | empresa_id, solicitud_id | 5 | `recepciones`, `solicitudes_compra` |
| `pedidos_publicos` | empresa_id, token | 7 | `cuentas` |
| `personal_turnos` | empresa_id, id | 9 | `sucursales` |
| `planillas_previred_simuladas` | empresa_id, id | 8 | `empresas` |
| `planos_salon` | empresa_id, sucursal_id | 7 | `sucursales` |
| `precios_compra` | id | 8 | `insumos`, `proveedores` |
| `precios_mercado` | empresa_id, id | 14 | `insumos` |
| `producto_variantes` | empresa_id, producto_id, id | 7 | `productos_venta` |
| `producto_versiones` | empresa_id, producto_id, version | 7 | `productos_venta` |
| `productos` | id | 12 | — |
| `productos_venta` | empresa_id, id | 10 | `carta_categorias`, `empresas` |
| `promocion_eventos` | id | 7 | `promociones` |
| `promocion_items` | empresa_id, promocion_id, producto_id | 6 | `producto_versiones`, `promociones` |
| `promocion_lotes` | empresa_id, promocion_id, insumo_id, lote_id | 7 | `lotes`, `promociones` |
| `promocion_politicas` | id | 6 | `empresas` |
| `promociones` | empresa_id, id | 27 | `sucursales` |
| `promociones_modelo` | empresa_id, id | 8 | `evaluaciones_modelo`, `versiones_modelo` |
| `proveedores` | empresa_id, id | 8 | `empresas` |
| `push_suscripciones` | endpoint | 6 | — |
| `recepcion_lineas` | empresa_id, recepcion_id, linea | 13 | `insumos`, `lotes`, `recepciones` |
| `recepciones` | empresa_id, id | 9 | `ordenes_compra`, `proveedores`, `sucursales` |
| `receta_lineas` | empresa_id, producto_id, version, insumo_id | 5 | `insumos`, `producto_versiones` |
| `reclamos_compra` | empresa_id, id | 12 | `diferencias_abastecimiento`, `facturas_compra` |
| `registros_temperatura` | empresa_id, id | 15 | `registros_temperatura`, `sucursales` |
| `remuneraciones_simuladas` | empresa_id, id | 12 | `empresas` |
| `reversas_pago` | empresa_id, id | 7 | `pagos` |
| `roles_catalogo` | codigo | 8 | — |
| `salidas_inventario` | empresa_id, id | 8 | `unidades_consumo` |
| `schema_migrations` | version | 2 | — |
| `sesiones` | id | 6 | `usuarios` |
| `simulacion_precio_decisiones` | empresa_id, simulacion_id | 6 | `simulaciones_precio` |
| `simulaciones_precio` | empresa_id, id | 20 | `productos_venta`, `sucursales` |
| `sociedades` | id | 6 | — |
| `solicitud_lineas` | empresa_id, solicitud_id, linea | 6 | `insumos`, `solicitudes_compra` |
| `solicitudes_compra` | empresa_id, id | 14 | `ordenes_compra`, `sucursales` |
| `sucursales` | empresa_id, id | 7 | `unidades_negocio` |
| `traslados_inventario` | empresa_id, id | 12 | `insumos`, `traslados_inventario`, `ubicaciones` |
| `ubicaciones` | empresa_id, sucursal_id, id | 7 | `sucursales` |
| `unidades` | id | 7 | `sociedades` |
| `unidades_consumo` | empresa_id, id | 9 | `lineas_cuenta` |
| `unidades_negocio` | empresa_id, id | 3 | `empresas` |
| `usuarios` | id | 12 | — |
| `versiones_modelo` | empresa_id, id | 9 | — |

## 4. Verificación de integridad

### Tablas con `empresa_id` sin clave foránea (18)

El caso de `usuarios` explica el fallo de staging del 2026-12-21: existían cuentas de `EMP-FADWA-001`, pero la fila en `empresas` no, y las tablas del núcleo (`membresias`, `sucursales`…) exigen esa fila.

| Tabla | Clasificación |
|---|---|
| `auditoria_operaciones` | registro histórico o de infraestructura (se tolera) |
| `cambios_rol` | registro histórico o de infraestructura (se tolera) |
| `cartola_movimientos` | **de negocio: debería referenciar `empresas`** |
| `cartolas_bancarias` | **de negocio: debería referenciar `empresas`** |
| `cierres_mensuales` | **de negocio: debería referenciar `empresas`** |
| `claves_idempotencia` | registro histórico o de infraestructura (se tolera) |
| `comisiones_medios` | **de negocio: debería referenciar `empresas`** |
| `conciliaciones_bancarias` | **de negocio: debería referenciar `empresas`** |
| `custodia_depositos` | **de negocio: debería referenciar `empresas`** |
| `empresa_modulos` | **de negocio: debería referenciar `empresas`** |
| `fallos_integracion` | registro histórico o de infraestructura (se tolera) |
| `fidelizacion_reglas` | **de negocio: debería referenciar `empresas`** |
| `notificaciones` | registro histórico o de infraestructura (se tolera) |
| `outbox_eventos` | registro histórico o de infraestructura (se tolera) |
| `push_suscripciones` | registro histórico o de infraestructura (se tolera) |
| `sesiones` | registro histórico o de infraestructura (se tolera) |
| `usuarios` | **heredada de Herencia: debería referenciar `empresas`** (requiere que la empresa exista antes) |
| `versiones_modelo` | **de negocio: debería referenciar `empresas`** |

### Entidades propuestas en `specs/costos-inventario/data-model.md` y su estado real

| Entidad propuesta | ¿Existe en el esquema? |
|---|---|
| `parametros_financieros` | **no** (fase 2) |
| `costos_producto` | **no** (fase 2) |
| `escenarios_costos` | **no** (fase 2) |
| `etl_importaciones` | **no** (fase 2) |
| `etl_registros` | **no** (fase 2) |
| `cambios_maestros` | **no** (fase 2) |
| `conversiones_unidad` | **no** (fase 2) |

### Lectura

1. El esquema es coherente: cada tabla tiene clave primaria y el núcleo de la cafetería usa claves compuestas `(empresa_id, id)` que impiden mezclar empresas.
2. La brecha es el *aprovisionamiento*: nada creaba la empresa, la unidad ni el local. Corregido en `servicio/estructura.py` (arranque idempotente).
3. Pendiente (fase 2, requiere migración reversible): FK de `usuarios` y de las tablas de negocio listadas hacia `empresas`, una vez que toda base tenga su fila de empresa.
4. Las siete entidades de costos de la especificación aún no existen: hoy el motor y el ETL son funciones puras sin persistencia.
