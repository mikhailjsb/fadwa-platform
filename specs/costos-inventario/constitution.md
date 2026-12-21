# Constitución · Costos, precios e inventario

**Versión 0.2** · 2026-12-21 · Estado: **borrador de extensión del SDD v1.1, no aprobado por Gerencia** (CR-0003). Historial: [`README.md`](README.md).

Principios que ninguna historia ni tarea puede violar. Aplican a `servicio/costos/` y a todo lo que lo use.

1. **Un dato faltante no es cero.** Una celda vacía, un precio desconocido o una cantidad sin informar se guardan como ausentes (`NULL`/`None`)
   y se propagan como tales. Un costo calculado con datos faltantes se marca *incompleto* y no se presenta como total. Un `0` escrito es un `0`.
2. **Dinero en `Decimal` y pesos enteros solo al presentar.** Prohibido `float` en cálculos. El redondeo es medio hacia arriba y ocurre al final.
3. **Margen y recargo (markup) son distintos.** Margen = utilidad / precio neto; markup = utilidad / costo. Nunca se usan como sinónimos.
4. **Nada de negocio codificado.** Tasas, márgenes, recargos y costos adicionales son parámetros con vigencia histórica y permiso propio.
5. **El pasado no se reescribe.** Cambiar un precio o parámetro crea una versión nueva con fecha de vigencia; lo ya calculado o vendido conserva su costo.
6. **Una simulación no cambia nada.** Solo una persona autorizada confirma un cambio, y queda registrada (quién, cuándo, valor anterior y nuevo).
7. **Una recomendación no cambia precios** (`AGENTS.md`). El sistema sugiere; la carta la cambia el flujo de RF-010.
8. **Importar es en dos pasos:** vista previa y confirmación. Cada registro importado conserva archivo, huella, hoja, fila, fecha y usuario. Reimportar el mismo archivo no duplica. Toda importación se puede revertir.
9. **La planilla no es confiable.** Se valida tipo, tamaño y estructura; las fórmulas no se evalúan; el texto que empieza con `= + - @` se neutraliza.
10. **Sin datos ficticios en operación.** Los ejemplos de una planilla se excluyen. Las pruebas usan datos sintéticos; los datos reales de costos no se suben al repositorio público ni se cargan en producción sin autorización (`AGENTS.md`: «No cargar precios de producción»).
11. **Sin predicciones inventadas.** Un pronóstico exige historial suficiente; si no lo hay, el sistema dice qué datos faltan.
12. **Reutilizar antes de crear.** Se extiende lo que ya existe (`insumos`, `receta_lineas`, `precios_compra`, inventario por ubicación, simulación de precios, `iva.py`) y no se duplica.
13. **Un RF no pasa a ACCEPTED sin el acta v1.1 de Gerencia.** Implementado no es aceptado; simulación no es integración.
