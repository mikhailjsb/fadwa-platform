# SDD · Costos, recetas, precios e inventario

**Versión 0.2** (borrador de extensión) · 2026-12-21 · Propuesta CR-0003 en [`../../DECISION_LOG.md`](../../DECISION_LOG.md).

Esta carpeta **extiende** el SDD v1.1 (base aprobada, `docs/sdd/Fadwa_SDD_v1.1_2026-12-02/`, que no se modifica sin la aprobación de Gerencia). No tiene requisitos `RF-xxx` numerados: los números se asignan al aprobarse la extensión, para no chocar con la matriz canónica ni con la adenda v1.2.

| Documento | Contenido |
|---|---|
| [`constitution.md`](constitution.md) | Principios y restricciones (faltante ≠ cero, margen ≠ markup, el pasado no se reescribe, datos reales fuera del repositorio…) |
| [`spec.md`](spec.md) | Qué muestran los datos reales, historias de usuario HU-01 a HU-13, criterios de aceptación, preguntas abiertas para Gerencia |
| [`plan.md`](plan.md) | Arquitectura, decisiones técnicas, seguridad y pruebas |
| [`tasks.md`](tasks.md) | Fases y tareas con su estado |
| [`data-model.md`](data-model.md) | Entidades existentes, a extender y nuevas |
| [`business-rules.md`](business-rules.md) | Reglas BR-01 a BR-65 (costos, precios, parámetros, propagación, inventario, auditoría de rentabilidad) |
| [`data-quality.md`](data-quality.md) | Códigos de calidad del ETL y su tratamiento |
| [`trazabilidad.csv`](trazabilidad.csv) | Historia → implementación → pruebas → estado (propia de esta extensión) |

## Historial de versiones

| Versión | Fecha | Cambios |
|---|---|---|
| 0.1 | 2026-12-21 | Creación: constitución, spec, plan, tareas, modelo de datos, reglas y calidad, a partir de `BASE INVENTARIO.xlsx` y `FINAL costos corregido.xlsx` y de la auditoría del código existente |
| 0.2 | 2026-12-21 (cierre) | Auditoría de rentabilidad (BR-60 a BR-65) con el método de la planilla; tipos de producto y sectores del inventario; aclaración de Gerencia: los precios de compra no suman IVA y el IVA se aplica al pagar (pregunta de si el precio de carta lo incluye, abierta); ingreso con Google (HU-13); trazabilidad propia; fase 1 cerrada y fase 2 sin iniciar |

## Estado

Fase 1 (motor, ETL de lectura, auditoría, SDD) **implementada y probada** (`servicio/costos/`, 97 pruebas). Fase 2 (persistencia, parámetros editables desde el panel, importación confirmable y revertible, escenarios aplicables, panel analítico) **sin iniciar**, a la espera de las respuestas de Gerencia (B-19). Resumen: `trazabilidad.csv`.
