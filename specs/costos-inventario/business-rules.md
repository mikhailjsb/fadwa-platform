# Reglas de negocio · costos y precios

**Versión 0.2** · 2026-12-21 · Estado: **borrador de extensión del SDD v1.1, no aprobado por Gerencia** (CR-0003). Historial: [`README.md`](README.md).

Implementadas en `servicio/costos/motor.py` (funciones puras) y probadas en `servicio/costos/tests/test_motor.py`. Notación: `Δ` = diferencia.

## Costos
| ID | Regla | Fórmula / comportamiento |
|---|---|---|
| BR-01 | Costo unitario de un insumo | `precio de adquisición / cantidad adquirida en unidad base`. Cantidad ≤ 0 o precio < 0: error. Faltante: `None` |
| BR-02 | Impuesto en la compra (los precios de compra del Excel son **netos**; el IVA se aplica al pagar) | Si el precio incluye IVA **y es recuperable**: costo efectivo = `precio / (1 + tasa)` (neto). Si **no** es recuperable, forma parte del costo: se conserva el bruto, o se suma al neto. Se guarda cuál aplica |
| BR-03 | Costo de ingrediente | `cantidad usada × costo unitario`. Si falta cualquiera: `None` |
| BR-04 | Costo de receta | Suma de ingredientes. Si alguno es `None`: receta **incompleta**, con la lista de faltantes. Receta sin líneas: no utilizable |
| BR-05 | Costos adicionales | `fijo` (pesos por unidad: embalaje, preparación) o `porcentaje_receta` (fracción del costo de receta). No se admite un adicional como % del precio (haría el cálculo circular) |
| BR-06 | Costo total | `costo de receta + adicionales`. Con receta incompleta es `None`: **no se afirma un costo parcial como total** |
| BR-07 | Unidades | La unidad de la línea debe coincidir con la unidad base del insumo; si no, la línea no se costea hasta definir la conversión (kg→g, l→ml están definidas; envase→unidad requiere el contenido) |

## Precios y rentabilidad
| ID | Regla | Fórmula |
|---|---|---|
| BR-10 | Neto desde final | `final / (1 + tasa)` |
| BR-11 | Final desde neto | `neto × (1 + tasa)` |
| BR-12 | Utilidad bruta unitaria | `precio neto − costo total` |
| BR-13 | **Margen bruto** | `utilidad / precio neto` (siempre < 100 %); si precio = 0: indefinido |
| BR-14 | **Markup** (recargo sobre costo) | `utilidad / costo total` (puede superar 100 %); si costo = 0: indefinido |
| BR-15 | Precio neto sugerido por margen | `costo / (1 − margen objetivo)`; el margen debe estar en `[0, 1)` |
| BR-16 | Precio neto sugerido por markup | `costo × (1 + markup)` |
| BR-17 | Equivalencia | `markup = margen / (1 − margen)`. 65 % de margen ≡ 185,7 % de markup; **65 % de markup ≡ 39,4 % de margen** |
| BR-18 | Diferencia con el sugerido | `precio final vigente − sugerido final`; negativo = por debajo de lo sugerido. Se informa también en % |
| BR-19 | Bajo costo / bajo objetivo | `utilidad < 0` marca *bajo costo*; `margen < objetivo` marca *bajo margen objetivo*. Con costo incompleto ambos son «no determinable» |
| BR-20 | Redondeo | Cálculo con precisión completa; pesos enteros medio-hacia-arriba solo al presentar |

## Parámetros con vigencia
| ID | Regla |
|---|---|
| BR-30 | Cada parámetro (tasa de impuesto, margen objetivo, markup, costos adicionales, descuentos) tiene `valor`, `ámbito` (general, categoría o producto), `vigente_desde`, autor y motivo |
| BR-31 | Para una fecha rige el valor con `vigente_desde` más reciente ≤ fecha. El ámbito más específico gana sobre el general. Sin valor: no se inventa uno (`None`) |
| BR-32 | Un cambio es una fila nueva; las anteriores no se editan ni borran. Un cambio con fecha futura no rige antes |
| BR-33 | Cada parámetro tiene su propio permiso (p. ej. `editar_impuestos`, `editar_margenes`, `editar_costos_adicionales`) |

## Propagación y simulación
| ID | Regla |
|---|---|
| BR-40 | Al cambiar el precio de un insumo se identifican las recetas y productos que lo usan y se recalcula su costo **con vigencia desde la fecha del cambio**. Lo calculado antes conserva su valor |
| BR-41 | Un escenario (precio de insumo, margen, impuesto, costos operacionales, descuento, cambio de proveedor, precio final) produce *antes / después* con `Δ` en pesos y en %; no escribe nada operativo |
| BR-42 | Aplicar un escenario es un paso aparte, con permiso y auditoría. Aplicar un precio nuevo de carta sigue el flujo de RF-010 |
| BR-43 | Variación de demanda en un escenario exige elasticidad declarada o historial suficiente; sin ello se muestra solo sensibilidad (coherente con `simulacion_precios.py`, RF-081) |

## Inventario
| ID | Regla |
|---|---|
| BR-50 | Existencia = suma del kardex (entradas − salidas), por ubicación (bodega y cocina, ADR-0015). `sin contar` ≠ 0 |
| BR-51 | Consumo teórico = `cantidad de receta × unidades vendidas`; se compara con el consumo real (conteos, mermas) para detectar diferencias |
| BR-52 | Reposición: sugerido = `max(0, nivel objetivo − (existencia + ya pedido))`; con mínimo definido alerta cuando `existencia ≤ mínimo`. Sin mínimo numérico no hay alerta (se pide definirlo). Nunca bloquea una venta (RF-073 retirado, D-04) |
| BR-53 | Valoración = existencia × costo vigente neto; con costo desconocido el valor es desconocido, no 0 |
| BR-54 | Una factura no acredita recepción (RF-032): solo la recepción conforme sube stock |

## Análisis (solo con datos reales)
Estadística descriptiva (media, mediana, cuartiles), atípicos por regla IQR 1,5×, correlación de Pearson/Spearman, ABC por Pareto (80/15/5) sobre ventas o
consumo valorizado, comparación de proveedores por precio normalizado a unidad base y sin IVA, sensibilidad ±x % sobre costos. Los análisis que necesitan
ventas, series de precios o consumo histórico indican qué datos faltan cuando no existen; no se proyectan utilidades como resultados.

## Auditoría de rentabilidad (`servicio/costos/auditoria.py`)
| ID | Regla |
|---|---|
| BR-60 | Método de la hoja «Costos y Precios»: costo total = costo de receta + costos extra (170 % del costo de receta, parámetro) |
| BR-61 | Si el precio de carta **incluye IVA**: neto = precio / 1,19. Si es **neto**: el IVA se suma al pagar (precio con IVA = neto × 1,19). Es un parámetro (`precio_incluye_iva`) hasta que Gerencia lo confirme |
| BR-62 | Utilidad = neto − costo total. Estado: GANANCIA (> 0), EQUILIBRIO (= 0), PERDIDA (< 0), INCOMPLETO (falta costo o precio). Incompleto nunca cuenta como ganancia ni como pérdida |
| BR-63 | Se informa también la utilidad **sin costos extra** para distinguir «pierde aun con costo directo» de «pierde solo por los costos indirectos» |
| BR-64 | Margen = utilidad / neto; markup = utilidad / costo total. Precio mínimo sin pérdida = costo total × (1 + IVA); sugerido = costo total × (1 + markup objetivo) × (1 + IVA) |
| BR-65 | Una **venta** se audita con el costo congelado del producto vigente al venderla (foto de costo, BR-40); un cambio posterior de costo no altera ventas pasadas |

### Inconsistencias de la hoja que la auditoría corrige (todas verificadas en las 21 filas con datos)
1. «Margen real» se calcula como ganancia / costo total: es **markup**, no margen.
2. «% Ganancia/Precio venta» divide la ganancia neta por el precio **con IVA**: mezcla neto con bruto y subestima el margen (se mide sobre el neto).
3. «Precio sugerido» usa `costo × (1 + 15 %)` en la mayoría de filas, pero `costo / (1 − 15 %)` en las filas 4 a 9 (los 6 productos aún sin costo de receta): dos fórmulas distintas en la misma columna.
4. La celda «Margen objetivo» (65 %) no la usa ninguna fila; el estado «OK / Subir precio» compara contra el 15 % de markup.
La ganancia por unidad de la hoja coincide con la recalculada en las 21 filas: la aritmética es consistente; lo que confunde son las etiquetas.
