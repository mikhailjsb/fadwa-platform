# Especificación · Costos, precios, recetas e inventario

**Versión 0.2** · 2026-12-21 · Estado: **borrador de extensión del SDD v1.1, no aprobado por Gerencia** (CR-0003). Historial: [`README.md`](README.md).

Basada en dos archivos reales (`BASE INVENTARIO.xlsx`, `FINAL costos corregido.xlsx`) y en la carta pública vigente. Los datos reales no se copian a este repo (público).

## Lo que muestran los datos reales (conteos)
- Inventario: 9 sectores, **178 insumos**, ninguno contado; 14 mínimos escritos como texto y 16 vacíos; 3 descontinuados; solo 3 con proveedor.
- Costos: **154 insumos**, 86 sin precio o cantidad de compra; **142 productos / 415 líneas de receta con insumo** (más un producto sin ingredientes), con 165 líneas sin cantidad y 37 con un insumo inexistente; 13 con unidad incompatible; hoja de precios con 29 productos, 6 sin costo de receta.
- «Costos extra» es exactamente 1,7 × el costo de receta en los 23 productos calculados: parece un factor fijo; hay que confirmarlo.
- Carta pública: 137 productos activos en 7 categorías; 79 casan por nombre con una receta.
- La hoja **«Costos y Precios»** ya trae, para 22 de sus 29 productos, costo de receta, costos extra y precio actual: alcanza para **auditar si cada producto gana o pierde** (`servicio/costos/auditoria.py`). Quedan incompletos 7, entre ellos Café americano, Latte, Capuccino, Sándwich y Fadwich, que no tienen costo de receta.
- Reconstruir el costo desde insumos y cantidades (para los 79 productos de la carta con receta) es un segundo objetivo: hoy solo 14 se pueden costear así por falta de precios de compra y cantidades.

## Historias de usuario y criterios de aceptación
Criterios de aceptación del encargo (CA-1 a CA-10) y la historia que los cubre.

| ID | Historia | Criterio (verificable) | CA |
|---|---|---|---|
| HU-01 | Como administración quiero **importar** las dos planillas y ver una vista previa antes de confirmar | La vista previa lista por hoja y fila: registros nuevos, cambios, excluidos y hallazgos; nada se escribe hasta confirmar; los 2 archivos originales se leen sin perder filas (conteos coinciden con la fuente) | 1 |
| HU-12 | Como gerencia quiero **auditar cada producto y cada venta**: ¿genera ganancia o pérdida al precio actual? | Estado GANANCIA/PERDIDA/INCOMPLETO por producto, con y sin costos extra, sobre el neto; para cada pérdida, el precio mínimo sin pérdida y el sugerido. Una venta se audita con el costo congelado de su producto | 5, 7 |
| HU-13 | Como usuario quiero **entrar con Google** además de usuario y clave | Botón visible solo si Google está configurado; cuenta sin vínculo se rechaza con aviso; roles con 2FA piden el código | — |
| HU-02 | Como administración quiero que reimportar el mismo archivo no duplique y poder **revertir** una importación | Mismo SHA-256 ⇒ «ya importado». Revertir restaura los valores anteriores y deja ambas acciones en el historial | 1, 8 |
| HU-03 | Como administración quiero **crear y editar** productos, insumos, recetas, proveedores y precios, uno a uno o por carga masiva | CRUD con validación en cliente y servidor; desactivar no borra; cada cambio guarda valor anterior, nuevo, vigencia y usuario | 2, 8 |
| HU-04 | Como gerencia quiero **cambiar el precio de un insumo** y ver qué productos cambian de costo | Se listan los productos afectados con costo antes/después; los cálculos pasados no cambian | 3 |
| HU-05 | Como gerencia quiero configurar **impuestos, márgenes, recargos y costos adicionales por separado**, con vigencia | Cada parámetro tiene su pantalla, permiso y fecha de vigencia; ninguno está en el código | 4 |
| HU-06 | Como gerencia quiero **simular** un cambio y ver el impacto antes de confirmarlo | Escenario actual vs simulado con Δ$ y Δ%; no escribe nada operativo hasta confirmar con permiso | 5 |
| HU-07 | Como bodega quiero ver **existencias, mínimos, alertas y compra sugerida** ligadas a las recetas | Alerta cuando existencia ≤ mínimo; sin mínimo numérico se pide definirlo; el consumo teórico sale de las recetas | 6 |
| HU-08 | Como gerencia quiero un **panel** con KPI, Pareto/ABC, histogramas, cajas, dispersión y mapa de calor, con filtros | Los gráficos salen de la base; cada uno indica el dato que le falta cuando no hay historial | 7 |
| HU-09 | Como gerencia quiero **consultar el historial** de cualquier cambio | Filtra por entidad, usuario y fecha; muestra anterior → nuevo | 8 |
| HU-10 | Como gerencia quiero **exportar** datos y análisis | CSV/XLSX con celdas neutralizadas contra fórmulas | 9 |
| HU-11 | Como responsable técnico quiero **pruebas automatizadas** de cálculo, seguridad y consistencia | Suite unitaria, de integración (PostgreSQL) y E2E con evidencia en `evidence/runs/` | 10 |

## Tipos de producto del inventario
El inventario se separa en 9 **sectores** (frutas y verduras, dulces y pastelería, lácteos y refrigerados, carnes y proteínas, panes y masas, cafés/té/bebidas, desechables y embalaje, toppings y salsas dulces, despensa y especias-salsas) y cada ítem tiene un **tipo** que decide cómo se costea y repone:
`materia_prima` (entra en recetas), `producto_terminado` (reventa, p. ej. «… (producto terminado) 12 u.»), `preparacion_propia` (masa de waffle, salsas preparadas), `desechable_embalaje`.
El tipo solo se infiere de señales explícitas de la planilla; el resto queda como materia prima «por confirmar». Con los datos actuales: 23 terminados, 17 desechables, 1 preparación propia y 137 por confirmar.

## Acceso
Usuario y clave con 2FA (existente) **y** ingreso con Google (`servicio/google_oidc.py`, sin aprovisionamiento: solo entra un correo ya vinculado a un usuario; administración, gerencia y finanzas siguen exigiendo el código TOTP). Requiere `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` y `GOOGLE_REDIRECT_URI`.

## Restricciones
`AGENTS.md`: no cargar precios de producción; una recomendación no cambia precios; no bloquear pedidos por falta de insumos; estadísticas de venta sin descuentos ni devoluciones.
Alcance excluido: integraciones reales con SII, Getnet, Nubox y Previred (siguen simuladas).

## Preguntas abiertas para Gerencia
1. **IVA.** Precisado por Gerencia: los precios del Excel no suman IVA y el IVA se aplica al pagar. Falta confirmar **si el «Precio actual» de la carta ya incluye el IVA** (la hoja lo divide por 1,19) **o si es neto y el IVA se suma al pagar**. Con la primera lectura 18 de 22 productos pierden; con la segunda, 15. También: ¿el IVA de compra es crédito fiscal recuperable? (se asume que sí: costo = neto).
2. «Costos extra» = 170 % del costo de receta es el criterio de la hoja y se respeta como parámetro. Falta saber qué costos indirectos cubre, porque decide el resultado: sin él, los 22 productos ganan; con él, pierden 18.
3. ¿Qué precio rige donde difieren la carta publicada y el archivo de costos (8 productos)?
4. ¿Margen objetivo 65 % general, o distinto por categoría?
5. Unidad de los productos terminados comprados por caja («12 u.»): ¿costo por unidad o por caja?
