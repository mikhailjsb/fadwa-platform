# Documentación de Fadwa Platform

Índice ordenado de toda la documentación técnica, operativa y de control del repositorio. Para una visión general con diagramas de arquitectura y flujos, parte por el [README principal](../README.md).

## 1. Operación y uso
| Documento | Qué contiene |
|---|---|
| [manual/Manual-de-usuario-Fadwa.pdf](manual/Manual-de-usuario-Fadwa.pdf) | **Manual de usuario** completo para cliente, cocina, caja, bodega y gerencia ([fuente HTML](manual/Manual-de-usuario-Fadwa.html)) |
| [manual/GUIA_DE_USO_v0.9.md](manual/GUIA_DE_USO_v0.9.md) | **Guía de uso actual (0.9)**: ingreso, caja, pedidos de internet, salón, inventario y errores frecuentes; reemplaza lo desactualizado del PDF |
| [api/REFERENCIA.md](api/REFERENCIA.md) · [api/openapi.json](api/openapi.json) · [api/VARIABLES.md](api/VARIABLES.md) | **Contrato de la API** (OpenAPI 3.1), referencia de cada operación y variables de entorno; generados desde el código |
| [manual/COMO_OPERA.md](manual/COMO_OPERA.md) | **Cómo opera la plataforma**: piezas, ciclo de una petición, acceso y roles, flujos de negocio, integraciones y superficie pública |
| [auditoria/CONCILIO_REVISION_2026-12-29.md](auditoria/CONCILIO_REVISION_2026-12-29.md) | **Concilio de revisión crítica** (7 roles): hallazgos de caja, stock, contabilidad, seguridad, QA y front, qué se corrigió y qué queda |
| [auditoria/AUDITORIA_RENDIMIENTO_Y_MODELO_2026-12-29.md](auditoria/AUDITORIA_RENDIMIENTO_Y_MODELO_2026-12-29.md) | Auditoría de rendimiento, costo y modelo de datos, con lo medido y el plan |
| [guia-prueba-manual.html](guia-prueba-manual.html) | Guía corta para validar un pedido completo en 10 pasos |
| [runbooks/demo-local.md](runbooks/demo-local.md) | Cómo levantar la demo local, accesos, roles, QR y pruebas E2E |
| [runbooks/integracion-ecosistema.md](runbooks/integracion-ecosistema.md) | Integración de `fadwa-platform`, `fadwa-landing`, `frontend/` y `sistema_puntos` |
| [runbooks/respaldo-restauracion.md](runbooks/respaldo-restauracion.md) | Procedimiento verificado `pg_dump` → `psql` (RF-062, CP-06.05) |
| [runbooks/operabilidad-integraciones.md](runbooks/operabilidad-integraciones.md) | Gestión de fallos de bandeja de salida y reintentos auditados (RF-063) |
| [runbooks/staging-railway.md](runbooks/staging-railway.md) | **Staging en Railway**: servicios, despliegue desde `main`, variables, cuentas, reset del 2FA y verificación |
| [despliegue-railway.md](despliegue-railway.md) | Variables de entorno, migraciones y verificación de despliegue en Railway |

## 2. Arquitectura, seguridad y diseño
| Documento | Qué contiene |
|---|---|
| [architecture/README.md](architecture/README.md) | Arquitectura modular por capas, mapa de dominio y reglas invariantes |
| [architecture/diagramas.md](architecture/diagramas.md) | Diagramas actualizados: despliegue, ingreso y Google, alta del 2FA, accesos, carta, costos, cabeceras y verificación |
| [architecture/modelo-relacional.md](architecture/modelo-relacional.md) | MER y MR generados del esquema real (152 tablas, 222 FK) y verificación de integridad |
| [../specs/costos-inventario/](../specs/costos-inventario/) | SDD de costos, recetas, precios e inventario: constitución, spec, plan, tareas, modelo, reglas y calidad de datos |
| [security/README.md](security/README.md) | Modelo de seguridad, 2FA, QR opaco, rate limit directo IP y alertas |
| [adr/README.md](adr/README.md) | Decisiones de arquitectura (ADR-0019 a ADR-0024: API pública, QR y PIN, ingreso con Google y 2FA, accesos, cabeceras) |
| [diseno/RF-001-perimetro.md](diseno/RF-001-perimetro.md), [diseno/RF-002-aislamiento.md](diseno/RF-002-aislamiento.md), [diseno/RF-001-004-nucleo.md](diseno/RF-001-004-nucleo.md) | Diseño de perímetro, aislamiento multiempresa y núcleo transaccional |
| [diseno/RF-070-fixtures.md](diseno/RF-070-fixtures.md), [diseno/RF-085-gobernanza.md](diseno/RF-085-gobernanza.md) | Fixtures sintéticos de compras/XML y gobernanza de inteligencia/IA |

## 3. Control del proyecto y auditoría
| Documento | Qué contiene |
|---|---|
| [control/BLOCKERS.md](control/BLOCKERS.md) | Bloqueos activos (VT-01..VT-07, permisos, decisiones de Gerencia) |
| [control/RISK_REGISTER.md](control/RISK_REGISTER.md) | Registro de riesgos y mitigaciones vigentes |
| [control/TEST_PLAN.md](control/TEST_PLAN.md) | Plan y cobertura de pruebas (598 backend, 112 frontend, 78 landing, E2E en Firefox) |
| [control/LEARNING_LOG.md](control/LEARNING_LOG.md) | Aprendizajes operativos y técnicos del equipo |
| [control/REUSE_MATRIX.csv](control/REUSE_MATRIX.csv) | Matriz de reutilización desde el núcleo base |
| [auditoria/PROMPT_EXPERTO_VERIFICACION_SDD.md](auditoria/PROMPT_EXPERTO_VERIFICACION_SDD.md) | Checklist experto de verificación SDD ↔ código ↔ evidencia |
| [bitacora/](bitacora/) y [fase-0/README.md](fase-0/README.md) | Bitácora diaria y diagnóstico histórico de fase 0 |

> En la raíz del repositorio viven solo los archivos canónicos de primer nivel: [`README.md`](../README.md), [`CHANGELOG.md`](../CHANGELOG.md), [`SECURITY.md`](../SECURITY.md), [`AGENTS.md`](../AGENTS.md), [`REQUIREMENTS_TRACEABILITY_MATRIX.csv`](../REQUIREMENTS_TRACEABILITY_MATRIX.csv), [`IMPLEMENTATION_STATUS.md`](../IMPLEMENTATION_STATUS.md), [`DECISION_LOG.md`](../DECISION_LOG.md) y [`EVIDENCE_INDEX.md`](../EVIDENCE_INDEX.md).
