# Modelo de datos

**Versión 0.2** · 2026-12-21 · Estado: **borrador de extensión del SDD v1.1, no aprobado por Gerencia** (CR-0003). Historial: [`README.md`](README.md).

Estado: **E** existe y se reutiliza, **X** existe y se extiende, **N** nuevo. Todas las tablas llevan `empresa_id`; migraciones reversibles; tablas de historia de solo inserción.

## Entidades
| Entidad | Tabla | Estado | Notas |
|---|---|---|---|
| Insumo | `insumos` (empresa_id, id, nombre, unidad ∈ g/ml/u/porcion, costo_referencia_clp, se_guarda_en_bodega) | X | Agregar: `sector` (9 códigos), `tipo_item` (`materia_prima`/`producto_terminado`/`preparacion_propia`/`desechable_embalaje`), `tipo_confirmado`, `categoria_id`, `activo`, `contenido_envase` y `unidad_envase`, `merma_pct`, `minimo`, `objetivo` |
| Precio de compra | `precios_compra` (insumo, proveedor, costo_unitario_clp, origen, referencia, vigente_desde) | X | Agregar: `precio_documento`, `cantidad_base`, `incluye_iva`, `iva_recuperable`. Es la historia de precios por proveedor |
| Proveedor | `proveedores` | E | Agregar `condiciones` si se necesita |
| Unidad y conversión | CHECK en `insumos.unidad` | X→N | `conversiones_unidad` (de, a, factor, insumo opcional) para kg→g, l→ml y envase→unidad por insumo |
| Producto de carta | `productos_venta`, `producto_versiones`, `producto_variantes`, `carta_categorias` | E | La carta pública se importa con `importar_carta_menu.py` |
| Receta | `receta_lineas` (producto, versión, insumo, cantidad) | E | La versión congela la receta; falta `unidad` explícita y `nota` |
| Parámetro financiero | `parametros_financieros` | N | clave, ámbito, valor `NUMERIC`, `vigente_desde`, `creado_por`, `motivo`; solo inserción |
| Costo calculado (foto) | `costos_producto` | N | producto, versión de receta, fecha de vigencia, costo, `completo`, `faltantes JSONB`, `parametros_version`; solo inserción. Es lo que evita reescribir el pasado |
| Escenario | `escenarios_costos` | N | definición JSONB, resultado, estado (`borrador`/`aplicado`/`descartado`), autor, quién aplicó |
| Importación | `etl_importaciones` | N | empresa, `huella_sha256` (única por empresa y estado≠revertida), nombre, estado (`vista_previa`/`confirmada`/`revertida`), actor, fechas, resumen JSONB |
| Registro importado | `etl_registros` | N | importación, hoja, fila, tipo, clave natural, datos JSONB, hallazgos JSONB, acción (`nuevo`/`actualiza`/`sin_cambio`/`excluido`), referencia al valor anterior para revertir |
| Historial de cambios | `cambios_maestros` | N | entidad, id, campo, valor anterior, valor nuevo, vigente_desde, actor, importación opcional |
| Inventario | `movimientos_kardex`, `lotes`, ubicaciones (`ubicaciones.py`), conteos, `listas_compra_semanales` | E | Reutilizados tal cual |
| Merma | bajas y ajustes (`abastecimiento.py`) | E | Agregar tipos `merma` por causa si faltan |
| Simulación de precio | `simulaciones_precio` (RF-081) | E | Es por producto y local; los escenarios de costos la complementan |
| Auditoría | `seguridad.auditar` | E | Todo cambio de maestro y de parámetro audita |

## Diccionario de importación (campos que lee el ETL)
| Hoja (por encabezado) | Campos | Destino |
|---|---|---|
| Insumos con costos | Insumo, Cantidad comprada mensual (presentación), Unidad base, Cantidad comprada en unidad base, Precio compra, Costo por unidad base (se recalcula) | `insumos` + `precios_compra` |
| Recetas | Producto, Insumo, Cantidad usada, Unidad | `receta_lineas` |
| Costos y precios | Producto, Costo receta, Costos extra, Costo total, % ganancia, Precio actual | Solo contraste; el precio vigente sale de la carta |
| Inventario por sector | Insumo, Unidad, Hay hoy, Mínimo, Estado, Cantidad a pedir, Uso semanal, Proveedor | `insumos` (mínimo, objetivo, categoría = sector), proveedor, conteo inicial |

Integridad: FK compuestas por empresa; `CHECK` de no negatividad; claves de idempotencia en importaciones; ningún borrado físico de historia.
