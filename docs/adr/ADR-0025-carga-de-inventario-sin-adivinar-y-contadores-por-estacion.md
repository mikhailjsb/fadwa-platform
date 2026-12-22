# ADR-0025 — Carga de inventario sin adivinar y contadores de pendientes por estación

Estado: implementado y verificado en staging (sin ACCEPTED hasta el acta v1.1)
Fecha: 2026-12-22
Relacionado: RF-010 (recetas versionadas), RF-011 (estaciones), RF-015, ADR-0022, CR-0003 (costos e inventario)
Decide: responsable de desarrollo (a pedido del equipo operativo)

## Contexto
La plataforma tenía la carta cargada pero la bodega vacía, mientras los datos reales vivían en dos planillas (`BASE INVENTARIO.xlsx`, `FINAL costos corregido.xlsx`) con huecos: unidades de compra sin equivalencia, nombres distintos para el mismo insumo, líneas de receta sin cantidad. Además, quien mira cocina, barra o vitrina no veía cuánto había pendiente en las otras estaciones.

## Decisión
1. **Mantenedor de inventario** `POST /cafeteria/sucursales/{id}/inventario/importar` (permisos `configurar_estructura` en el local y `publicar_producto`). Recibe insumos y recetas en el cuerpo; **los datos no se versionan**: salen de un archivo local de la cafetería (`scripts/cargar_inventario_real.py`, simulacro por defecto, `--aplicar` para enviar).
2. **No se adivina.** Se carga solo lo inequívoco y todo lo demás se informa: unidad no válida, insumo repetido, insumo o producto inexistente, producto no vigente en el local. Un insumo existente **no cambia de unidad** (alteraría stock y recetas). Una receta con una sola línea dudosa no se carga a medias, porque subestimaría consumo y costo.
3. **Las recetas respetan RF-010:** una receta distinta crea una **versión nueva del producto** con el mismo precio y estación, vigente donde lo era la anterior; si es igual, no se crea nada (idempotente). Auditoría `importar_inventario` e `importar_receta`.
4. **Existencias:** no se inventan. Quedan en cero hasta un conteo físico («Contar»).
5. **Contadores por estación:** `GET /cafeteria/sucursales/{id}/estaciones/resumen` devuelve, por cocina, barra y vitrina, unidades por preparar, por entregar y pedidos; excluye canceladas y otros locales. El front los muestra en la barra de todas las pantallas del local y en el monitor fijo, con refresco cada 10 s; cada contador lleva a su estación.

## Alternativas descartadas
- **Emparejar nombres por similitud** («Pan molde» ≈ «Pan de molde»): produce costos y consumos falsos sin que nadie lo note. Los duplicados los resuelve una persona (B-20).
- **Cargar las recetas parciales:** el inventario se descontaría de menos y el costo saldría bajo.
- **Contadores por consulta de cada pantalla:** habría repetido la lógica y permitido cifras distintas; un solo endpoint garantiza la misma cuenta en todas.

## Consecuencias
- Staging quedó con 158 insumos y 6 recetas reales; faltan 13 insumos y 132 recetas hasta que Gerencia resuelva B-20.
- Costos de referencia por insumo viajan desde el equipo local a la base privada de staging; márgenes y costos extra siguen fuera (fase 2 de costos).
- Pendiente: pantalla de carga con vista previa dentro de la plataforma (hoy es un script), búsqueda y filtros en la bodega, mínimos de reposición desde la planilla.

## Verificación
`servicio/cafeteria/tests/test_accesos.py::test_importar_inventario_…` (permisos, validación estricta, rechazos informados, versión de receta con mismo precio, idempotencia, unidad inmutable) y `test_operacion.py::test_resumen_de_estaciones_…` (conteo por estación, canceladas, aislamiento entre locales); `frontend/tests/estaciones.test.mjs`. Harness `evidence/runs/20261222T142140Z_982742e8.json`: 580 PASS.
