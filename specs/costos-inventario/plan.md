# Plan técnico

**Versión 0.2** · 2026-12-21 · Estado: **borrador de extensión del SDD v1.1, no aprobado por Gerencia** (CR-0003). Historial: [`README.md`](README.md).

## Arquitectura (sobre lo que ya existe)
```
Excel/CSV ──► servicio/costos/etl.py (valida, lee, normaliza, vista previa; sin base)
                 │ confirmación (permiso + auditoría)
                 ▼
          PostgreSQL: etl_importaciones / etl_registros ──► insumos, precios_compra, receta_lineas, parametros_financieros
                 │
servicio/costos/motor.py (funciones puras, Decimal) ◄── lee insumos, recetas, parámetros vigentes
                 │
   costos_producto (fotos versionadas)   escenarios_costos (sin efecto)   analitica (EDA/ABC/Pareto)
                 ▼
   API FastAPI /cafeteria/costos/*  (idempotencia + RBAC)  ──►  frontend/app/gestion/costos (Next.js)
```
Reutiliza: `servicio/cafeteria/abastecimiento.py` (recepciones, precios de compra, lotes), `ubicaciones.py` (bodega/cocina), `lista_compras.py`,
`simulacion_precios.py` (RF-081), `inteligencia_interna.py` (ventas), `iva.py`, `importar_carta_menu.py`, `core/permisos.py`, `seguridad.auditar`, harness de pruebas.

## Decisiones
| ID | Decisión | Motivo |
|---|---|---|
| D-C1 | Motor como funciones puras sin base | Se prueba sin PostgreSQL, es reproducible y no oculta reglas en SQL |
| D-C2 | ETL separa *analizar* de *confirmar* | La vista previa no tiene efectos; confirmar es transaccional e idempotente |
| D-C3 | `Decimal` y pesos al final | Evita errores de coma flotante y centavos perdidos |
| D-C4 | Parámetros e historia de solo inserción | El pasado no se reescribe; auditoría completa |
| D-C5 | Fotos de costo versionadas | Un cambio de precio de insumo no altera costos ya registrados |
| D-C6 | `openpyxl==3.1.5` con `data_only`, lectura de solo valores | No se evalúan fórmulas; `defusedxml` ya está en el servicio |
| D-C7 | Gráficos desde la API con datos de la base | Sin datos incrustados; cada gráfico declara el dato que falta |
| D-C8 | Datos reales solo en local | El repo es público y `AGENTS.md` prohíbe cargar precios de producción |

## Seguridad
RBAC con permisos nuevos (`importar_costos`, `confirmar_importacion`, `revertir_importacion`, `editar_precios_compra`, `editar_impuestos`, `editar_margenes`,
`editar_costos_adicionales`, `aplicar_escenario`, `ver_costos`). Autenticación existente (2FA obligatorio para administración, gerencia y finanzas).
Costos visibles solo para administración, gerencia y finanzas (como hoy en lotes). Validación de archivos y celdas (ver `data-quality.md`). Transacciones y FK compuestas.
Respaldo: el existente (`respaldo.py`, runbook de restauración). Ambientes: dev local, staging y producción separados; staging con datos sintéticos.

## Pruebas
Unitarias (motor, ETL; sin base) · integración sobre PostgreSQL (importación, confirmación, reversión, propagación) · E2E por roles y en navegador.
Evidencia: harness con commit, fecha y resultado en `evidence/runs/`.
