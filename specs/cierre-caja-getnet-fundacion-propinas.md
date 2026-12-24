# Cierre de caja estructurado: efectivo, Getnet, transferencias, Fundación y propinas

Estado: borrador para decisión de Gerencia · Origen: lluvia de ideas del dueño y fotos del cierre del 23-12-2026
(`docs/foto-voucher-getnet y manual.jpeg`). Criterio rector: **los procesos manuales deben ser cada vez menos**; la plataforma genera los
montos y valida, la persona solo cuenta el efectivo y confirma.

## 1. Cómo se hace hoy (manual)

La cajera cierra la terminal Getnet (voucher «CIERRE TERMINAL», razón social HERENCIA SPA) y llena a mano una planilla:

| Planilla | Ejemplo 23-12 | Qué es (según el dueño) |
|---|---|---|
| Inicio caja | $208.812 | conteo del efectivo del cajón al cierre del turno |
| Efectivo | $94.630 | venta en efectivo del día |
| Getnet | $307.604 | «Total ventas» del voucher |
| Transferencia | — | ventas por transferencia |
| Fundación | — | ventas de productos de la Fundación (se recaudan aquí) |
| TOTAL | $611.046 | suma de las anteriores |
| Depósito | $170.000 | retiro de efectivo (lo hace Enrique) |
| Propinas | $9.194 | «Total propinas» del voucher (solo Getnet) |

«Venta según caja» = TOTAL − Inicio caja = $402.234 = efectivo + Getnet + transferencia + Fundación (las ventas por medio).
Tras el cierre, la propina del mes se reparte entre las personas que atienden según los turnos que hicieron. La Fundación se rinde a fin de mes.

**Lectura a confirmar:** si «Inicio caja» es el conteo del cajón al cierre, entonces el cajón tenía $208.812, se depositaron $170.000 y quedan
$38.812 para el día siguiente; y el fondo con que se abrió habría sido $208.812 − $94.630 = $114.182 (verificable contra el cierre del día anterior).

## 2. Decisiones confirmadas por el dueño

1. «Total propinas» y «Total vueltos» son líneas aparte del voucher y son solo de Getnet.
2. «Efectivo» es exactamente la venta en efectivo; «Inicio caja» de la planilla es el conteo del cajón al cierre.
3. Las propinas se reparten **por turno**, entre las personas que trabajaron en ese turno.
4. La Fundación es una corporación con **productos propios** que se venden en la cafetería: hay que distinguirlos en los registros y en la
   contabilidad declarada y revisada (no son ingreso de Fadwa).
5. Getnet permite imprimir el voucher resumen y uno con más detalle (por transacción).

## 3. Estructura de montos del cierre (lo que la plataforma debe mostrar)

Cada ítem sale de datos que el sistema ya genera (columna «Hoy») o de lo que falta.

**A. Efectivo**
| Ítem | Fórmula / fuente | Hoy |
|---|---|---|
| Fondo con que se abrió | entrega del turno anterior | `fondo_inicial_clp`, `entrega_siguiente_clp` |
| + Ventas en efectivo | cobros en efectivo − reversas | `totales.por_medio_clp.efectivo` |
| + Ingresos − egresos | movimientos del turno | `ingresos_clp`, `egresos_clp` |
| = Efectivo esperado | | `efectivo_esperado_clp` |
| Efectivo contado | arqueo por denominación | `efectivo_contado_clp`, `arqueo` |
| Diferencia | contado − esperado | `diferencia_clp` (exige justificación) |
| Retiro / depósito | monto, quién recibe, comprobante | `retiro_al_cierre` (monto, receptor, respaldo) |
| Queda para mañana | contado − retiro | `entrega_siguiente_clp` |

**B. Tarjeta (Getnet)**
| Ítem | Hoy |
|---|---|
| Ventas con tarjeta según el sistema | `por_medio_clp.tarjeta` (sin separar débito/crédito/prepago) |
| Voucher: crédito, débito, prepago (cantidad y monto) | **falta** |
| Voucher: total ventas, anulaciones, propinas, vueltos | **falta** |
| Comparación sistema vs voucher (monto y cantidad) en la ventana del voucher | parcial: `declarado.tarjeta` y conciliación por transacción simulada |

**C. Transferencias** sistema vs declarado: ya existe (`declarado.transferencia`).

**D. Fundación (ítem aparte)**
| Ítem | Hoy |
|---|---|
| Titular del producto (Fadwa / Fundación) | **falta** |
| Ventas de productos de la Fundación por medio de pago | **falta** |
| Venta propia de Fadwa = total vendido − Fundación | **falta** |
| Saldo por rendir a la Fundación (acumulado del mes) | **falta** |

**E. Propinas**
| Ítem | Hoy |
|---|---|
| Propinas con tarjeta (voucher Getnet) | **falta** |
| Propinas en efectivo (si existen) | **falta, a definir** |
| Quiénes trabajaron el turno | **falta** (el turno guarda solo quien lo abrió) |
| Reparto mensual por persona según turnos | **falta** |

## 4. Validaciones automáticas (sin intervención de la cajera)

1. El voucher cuadra consigo mismo: crédito + débito + prepago = total ventas (en la foto del 23-12 las partes, como se leen, suman $307.584 contra un total de $307.604).
2. Ventana: el voucher cubre «cierre anterior → cierre actual» (22-12 21:00 → 23-12 20:30), no el día calendario; el sistema compara las ventas con tarjeta del POS en esa misma ventana por hora.
3. Cantidad y monto del POS con tarjeta contra el voucher (49 operaciones).
4. Efectivo: contado contra esperado; el retiro no supera lo contado; el depósito queda con receptor y comprobante.
5. Apertura = entrega del cierre anterior (si no, avisa).
6. Fundación y propinas son **pasivos**: no entran en ingresos, márgenes, Radar ni ventas propias.
7. Toda diferencia sobre la tolerancia queda para revisión de Administración con su motivo (ya existe).

## 5. Incrementos propuestos

| # | Incremento | Depende de |
|---|---|---|
| 1 | **Cierre estructurado**: informe y pantalla con los bloques A, B y C, separando débito/crédito/prepago; reemplaza la planilla en papel | nada |
| 2 | **Fundación**: titular por producto, etiqueta congelada en cada línea de venta, totales aparte en corte X/Z y cierre, liquidación mensual, exclusión de Radar y márgenes | decisión de IVA/documento tributario de la Fundación |
| 3 | **Voucher Getnet**: modelo y validaciones (§4) con carga por formulario; luego lectura del archivo o foto del voucher resumen y del detallado | muestra real del voucher detallado |
| 4 | **Propinas**: captura (Getnet, efectivo), personas por turno, reparto mensual y reporte para remuneraciones | regla de reparto confirmada y registro de quiénes trabajan cada turno |
| 5 | **Autonomía**: lectura automática, alertas y cierre sin papel | 1 a 4 |

## 6. Preguntas abiertas

1. ¿Se confirma la lectura de «Inicio caja» como conteo al cierre (§1)?
2. Reparto de propinas por turno: ¿en partes iguales entre quienes trabajaron ese turno, o según horas?
3. ¿Hay propinas en efectivo, o solo las de Getnet?
4. Fundación: ¿emite su propia boleta o factura, o Fadwa vende por cuenta de ella? ¿Con IVA?
5. ¿Cuántas personas atienden por turno y quién registra quiénes estuvieron?
6. Muestra del voucher detallado de Getnet (sin números de tarjeta) o del archivo digital, para construir la lectura.

## 7. Criterios de aceptación (incremento 1)

- Con un turno de prueba, el cierre muestra por separado fondo, ventas por medio, efectivo esperado, contado, diferencia, retiro y lo que queda para mañana.
- Débito, crédito y prepago se informan por separado y suman el total de tarjeta.
- Un voucher cuyas partes no suman su total se rechaza con la explicación.
- La suma de ventas por medio coincide con «Venta según caja» del procedimiento manual.
- Sin la planilla en papel, la persona de Administración puede reconstruir el cierre completo desde la pantalla y el informe.
