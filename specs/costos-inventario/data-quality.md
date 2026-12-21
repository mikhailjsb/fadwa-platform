# Calidad de datos

**Versión 0.2** · 2026-12-21 · Estado: **borrador de extensión del SDD v1.1, no aprobado por Gerencia** (CR-0003). Historial: [`README.md`](README.md).

Códigos que produce `servicio/costos/etl.py` y su tratamiento. Severidad: **error** bloquea esa fila en la confirmación; **advertencia** se confirma
con revisión humana; **info** solo se registra.

| Código | Sev. | Qué detecta | Tratamiento |
|---|---|---|---|
| `sin_datos_de_compra` | adv. | Insumo sin precio o sin cantidad de compra | Costo desconocido (`NULL`), nunca 0. Las recetas que lo usan quedan incompletas |
| `costo_cero_aparente` / `costo_difiere_de_la_planilla` | adv. | La planilla muestra 0 sin datos, o su costo no coincide con precio/cantidad | Se recalcula; se informa la diferencia |
| `valor_cero_sospechoso`, `cantidad_cero` | adv. | Un 0 escrito en cantidad o costo | Se conserva el 0 y se pide confirmar que es real |
| `valor_no_numerico` y `*_no_numerico` | adv. | Texto donde va un número («2 cajas», «invierno», «800 g») | No se convierte; se guarda el texto original aparte |
| `error_de_calculo` | error | Celda con `#VALUE!`, `#DIV/0!`, `#REF!` | Dato ausente; se corrige en la fuente |
| `valor_negativo` | error | Precio o cantidad negativos | La fila no se confirma |
| `unidad_desconocida`, `sin_unidad` | error/adv. | Unidad fuera del catálogo (p. ej. «cebc») o vacía | Se propone la unidad; queda pendiente |
| `unidad_es_envase` | adv. | «caja», «bolsa», «paquete» como unidad | Falta el contenido por envase (`unidades_paquete.py` propone) |
| `unidad_incompatible` | error | La receta usa «g» y el insumo se compra en «un» | La línea no se costea hasta definir una conversión |
| `insumo_de_receta_inexistente` | error | La receta nombra un insumo que no está en la hoja de insumos | Se crea el insumo o se corrige el nombre |
| `duplicado` | adv. | Mismo insumo o producto dos veces (comparando sin mayúsculas ni acentos) | Se elige o fusiona manualmente |
| `producto_sin_ingredientes` | adv. | Producto con receta vacía | No se costea |
| `sin_cantidad` | adv. | Línea de receta sin cantidad | No se costea |
| `fila_sin_nombre` | error | Fila con datos y nombre vacío (p. ej. fórmula sin valor guardado) | Excluida y avisada; no se pierde en silencio |
| `formula_neutralizada` | adv. | Texto que empieza como fórmula | Se guarda con `'` delante |
| `descontinuado`, `sin_contar` | info | Marcas de la planilla de inventario | `sin_contar` ≠ existencia 0 |
| `inventario_sin_costo`, `precio_sin_receta` | info/adv. | Cruces entre hojas | Informativo |
| `tipo_por_confirmar` / `sector_desconocido` | info/adv. | Tipo de producto asumido (materia prima) o sector fuera de los 9 conocidos | Se confirma en la vista previa |
| `costos_extra_factor_constante` | adv. (global) | «Costos extra» es el mismo múltiplo del costo de receta en todos los productos | Es el criterio de la hoja (170 % de la receta): se respeta como parámetro y se registra qué costos indirectos cubre |

## Reglas de archivo
Extensión `.xlsx` o `.csv`; máx. 10 MB; zip íntegro, descomprimido ≤ 100 MB y razón ≤ 200; sin rutas `..`; sin macros (`vbaProject.bin`);
máx. 20.000 filas por hoja. Las hojas se reconocen por su encabezado, no por su nombre.

## Ejemplos y excluidos
Filas con «(ejemplo)» en el nombre se excluyen (`excluido=ejemplo`) y se cuentan en el resumen.

## Idempotencia
Dos niveles: huella SHA-256 del archivo (mismo contenido = ya importado) y clave natural por registro (nombre normalizado sin acentos, mayúsculas,
paréntesis ni cantidades de envase). La vista previa clasifica cada registro como *nuevo*, *sin cambio* o *actualiza*.
