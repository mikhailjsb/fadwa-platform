# Plan de pruebas

Ejecución canónica con evidencia versionada: `python scripts/harness.py` (requiere `DATABASE_URL_TEST` apuntando a PostgreSQL 16; cada prueba crea y borra su propia base `*_test`).

| Nivel | Qué cubre | Dónde | Resultado vigente (`v0.9.0`) |
|---|---|---|---|
| **Unitarias de dominio puro** | Reglas sin BD, validadores de contratos, gobernanza OSINT/IA, ventana de tasa y monitor de abuso | `tests/`, `servicio/public/tests/test_limite_publico.py` | PASS |
| **Integración PostgreSQL 16** | 44 migraciones del núcleo (`0101`–`0143`; 67 en total) + pruebas de reversión, transacciones, restricciones únicas, idempotencia, concurrencia (`FOR UPDATE`), aislamiento multiempresa/sucursal, outbox, caja, custodia, inventario FEFO, descongelación, ciclo de vida, inteligencia SDD-12/14, fidelización, financiamiento, respaldo `pg_dump`→`psql` e integraciones simuladas | `servicio/tests/`, `servicio/cafeteria/tests/`, `servicio/public/tests/` | **579 PASS, 0 FAIL, 0 SKIPPED** (`evidence/runs/20261221T160724Z_ea63ebaa.json`) |
| **Contratos públicos (`0.6.0`)** | OpenAPI sin costo/stock/receta/PII, ETag/304, QR opaco, `?branch=`, variantes y `429 limite_tasa` | `tests/test_contract_shape.py`, `servicio/public/tests/` | PASS |
| **Frontend operativo (Next.js 16)** | Validaciones puras (caja, turno offline, bodega, carta, efectivo, gestión, roles) + compilación de producción `npx next build` | `frontend/tests/*.test.mjs` | **102 PASS** + `next build` OK |
| **Landing pública (`fadwa-landing`)** | Proyección pública sin fugas, matriz contra fixtures HTTP reales (`0.5.0`), rate limit de borde, UI de pedido y variantes (`variantId`) | `repos/fadwa-landing/tests/` | **78 OK, 1 SKIPPED** (`main` de `fadwa-landing`, v0.7.0) |
| **E2E real (platform + landing)** | Flujo público de carta/pedido/cocina/caja/caída 503 y matriz completa de 9 roles + TOTP + QR + otra sucursal/empresa | `scripts/e2e_public.py`, `scripts/e2e_roles.py`, `scripts/e2e_carta.py` | **14/14** público · **104/104** roles · **12/12** carta |
| **CI automático (GitHub Actions)** | `ci/harness` (PostgreSQL 16 + Python 3.12) y `ci/frontend` (`npm test` + `npx next build`) en cada push/PR | `.github/workflows/ci.yml` | Verde (`run 50352744984`) |
| **Seguridad del borde (landing)** | Cabeceras en toda respuesta, favicon, archivos permitidos, sin script/estilo en línea, carta vacía = 502 | `fadwa-landing/tests/test_seguridad.py` | **18 PASS** |
| **Accesos, estructura inicial, carta y mesas** | Súper administrador con todos los roles, asignación y jerarquía, estructura idempotente, importar carta y crear mesas | `servicio/cafeteria/tests/test_accesos.py`, `test_api.py` | **9 PASS** (incluye importar inventario) |
| **Costos y precios (fase 1)** | Motor `Decimal`, ETL (seguridad del archivo, faltante ≠ cero), auditoría de rentabilidad; prueba contra los archivos reales solo con `FADWA_DATOS_REALES` | `servicio/costos/tests/` | **97 PASS** |
| **E2E en Firefox contra staging** | Landing, carta, cabeceras, ingreso, Google hasta su pantalla, cuenta, accesos, cafetería, mantenedor | `scripts/e2e_firefox_staging.py` | **54 PASS, 0 FAIL** |
| **Ingreso por rol y primer ingreso en Firefox** | caja, cocina y bodega con usuario y clave; alta del 2FA de un administrador | `scripts/e2e_roles_firefox.py` | **10 PASS** |
| **Diseño visual medido** | Margen, centrado, desborde y alineación en 8 pantallas × 1920 y 390 px | `scripts/capturas_pantallas.py` | **16 de 16** |
| **MER y MR** | Esquema real: 154 tablas, 224 FK, tablas sin FK de empresa | `scripts/generar_modelo_relacional.py` | `docs/architecture/modelo-relacional.md` |

Cada prueba declara sus requisitos con `@pytest.mark.rf("RF-0xx", "CP-xx.xx")`. Un fallo se investiga y corrige; no se desactivan pruebas ni se relajan criterios.
| **Inventario y contadores por estación** | Importar insumos y recetas sin adivinar (permisos, validación estricta, rechazos, versión de receta, idempotencia, unidad inmutable); resumen por estación sin canceladas ni otros locales | `test_accesos.py`, `test_operacion.py`, `frontend/tests/estaciones.test.mjs` | **PASS** (harness `evidence/runs/20261222T142140Z_982742e8.json`: 580 PASS) |
| **Revisión de interfaz en Firefox (8 pantallas)** | Inventario de botones, enlaces y campos; clic en lo que no modifica datos; errores de red y consola; desborde, `h1` y controles pequeños. Cuenta de QA (el ingreso con Google lo prueba la persona) | `scripts/revision_ui_firefox.py` | Informe local `datos/revision-ui/` · hallazgos en `docs/bitacora/2026-12-22.md` |
| **Plano del salón** | Permisos, límites del local, todo o nada, cuenta abierta, distribuciones, agregar varias, juntar y separar; migraciones `0145` y `0146` se revierten; geometría, choques y numeración | `test_accesos.py`, `test_pedidos_publicos.py`, `frontend/tests/salon.test.mjs` | **PASS** (harness `evidence/runs/20261222T151556Z_c94a89b0.json`: 585 PASS) · Firefox 7 de 7 |
| **Pedidos de internet en la caja** | Listado de abiertos sin token, aislamiento entre locales, contador `web` | `test_pedidos_publicos.py`, `frontend/tests/estaciones.test.mjs` | **PASS** |
