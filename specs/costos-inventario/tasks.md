# Tareas

**Versión 0.2** · 2026-12-21 · Estado: **borrador de extensión del SDD v1.1, no aprobado por Gerencia** (CR-0003). Historial: [`README.md`](README.md).

Estado al cierre de 2026-12-21: la fase 1 está completa y versionada en `main` (motor, ETL, auditoría de rentabilidad, SDD, tipos y sectores de inventario). La fase 2 (persistencia, parámetros editables desde el panel, importación confirmable y revertible, escenarios aplicables y panel analítico) **no está iniciada**; depende de las respuestas de Gerencia (B-19). Lo transversal construido el mismo día (accesos, estructura inicial, mantenedor de carta y mesas, ingreso con Google) está en `docs/bitacora/2026-12-21.md`.

Estado: HECHO (con prueba) · PENDIENTE. P0 primero. Dependencias entre paréntesis.

## Fase 1 · Motor y lectura de planillas (esta entrega)
| ID | Tarea | Estado | Evidencia |
|---|---|---|---|
| T-01 | SDD: constitución, especificación, plan, tareas, modelo, reglas, calidad | HECHO | este directorio |
| T-02 | Auditoría del código existente | HECHO | `plan.md` (reutilización) |
| T-03 | Motor de costos/precios: costo, margen≠markup, impuestos recuperables, vigencia, propagación, escenarios | HECHO | `servicio/costos/tests/test_motor.py` |
| T-04 | ETL de lectura: xlsx/csv, hojas por encabezado, normalización, calidad, ejemplos, idempotencia por huella, plantillas, CSV seguro | HECHO | `servicio/costos/tests/test_etl.py` |
| T-05 | Lectura de los dos archivos reales sin pérdida de filas (local) | HECHO | prueba con `FADWA_DATOS_REALES` |
| T-06 | Evaluación real con el motor (local) | HECHO | informe local; 14 de 79 productos costeables |

| T-07 | Auditoría de rentabilidad por producto con el método de la hoja; diagnóstico de sus etiquetas | HECHO | `servicio/costos/tests/test_auditoria.py` |
| T-08 | Tipos de producto y sectores del inventario en el ETL | HECHO | `test_etl.py` |
| T-09 | Ingreso con Google en el front (botón, `/login`, paso TOTP) | HECHO | `frontend/tests/google.test.mjs` + `next build` |

## Fase 2 · Persistencia, importación confirmada y parámetros (P0)
| ID | Tarea | Depende |
|---|---|---|
| T-10 | Migración `etl_importaciones`, `etl_registros`, `cambios_maestros` (reversible) | T-04 |
| T-11 | API: subir → vista previa → confirmar → revertir; descarga de plantillas; permisos y auditoría | T-10 |
| T-12 | Migración `parametros_financieros` y `costos_producto`; API y permisos por parámetro | T-03 |
| T-13 | Extender `insumos` y `precios_compra` (campos de `data-model.md`) y `conversiones_unidad` | T-10 |
| T-14 | Confirmación a `insumos`/`receta_lineas`/`precios_compra`; revertir restaura | T-11, T-13 |
| T-16 | Configurar el cliente OAuth de Google en staging y probar el ingreso real (requiere credenciales de Gerencia) | T-09 |
| T-17 | Auditar **ventas** reales con el costo congelado (HU-12) | T-12 |
| T-15 | Propagación: cambio de precio de insumo → recalcular productos afectados con vigencia | T-12, T-14 |

## Fase 3 · Mantenedores, inventario y escenarios
| ID | Tarea | Depende |
|---|---|---|
| T-20 | CRUD de productos, insumos, recetas, categorías, proveedores, unidades, mermas, mínimos | T-13 |
| T-21 | Conteo inicial desde el inventario (sin contar ≠ 0), mínimos y reposición ligados a recetas | T-14 |
| T-22 | Escenarios con aplicar/descartar y permiso | T-15 |
| T-23 | Consumo teórico vs real y valoración | T-21 |

## Fase 4 · Análisis y panel
| ID | Tarea | Depende |
|---|---|---|
| T-30 | Módulo analítico (EDA, atípicos IQR, correlación, ABC/Pareto, proveedores, sensibilidad) con aviso de datos faltantes | T-15 |
| T-31 | Panel `/gestion/costos` con filtros y gráficos desde la API | T-30 |
| T-32 | Exportación CSV/XLSX segura | T-30 |
| T-33 | E2E por roles y en navegador; evidencia en `evidence/runs/` | T-31 |

## Bloqueos de datos (no de código)
Responder las preguntas abiertas de `spec.md`; completar precios de compra (86 insumos) y cantidades (≈165 líneas de receta); definir mínimos numéricos (30: 14 en texto y 16 vacíos); asignar proveedores (175 sin proveedor); resolver 13 unidades incompatibles y 37 insumos inexistentes; aprobar el mapa producto-variante.
