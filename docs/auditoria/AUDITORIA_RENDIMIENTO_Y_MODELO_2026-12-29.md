# Auditoría de rendimiento, costo y modelo de datos — 2026-12-29

Auditoría crítica de la plataforma completa: cada petición HTTP, cada conexión y consulta a la base, el modelo
relacional, las variables y la lógica. Todo lo de abajo se **midió** (no se supone) con herramientas que quedaron en
el repositorio para repetirlo:

| Herramienta | Qué mide |
|---|---|
| `servicio/medicion_db.py` + `observabilidad.py` | Por petición: consultas SQL y milisegundos en base. Va al log JSON (`consultas`, `db_ms`) y, con `MEDIR_RESPUESTA=1`, a la cabecera `Server-Timing`. Permanente. |
| `scripts/auditoria_rendimiento.py` | Recorre todas las rutas GET con los 7 usuarios de la demo (1 llamada fría + 4 tibias): consultas, ms, bytes. |
| `scripts/perf_mercado.py` (`PERFIL_SQL=1`) | Radar y alertas con una carta realista (150 productos, 40 insumos, 12 competidores): consultas y sentencias más repetidas. |
| `scripts/auditoria_modelo.py` | Catálogo de PostgreSQL: claves, índices, tipos, restricciones, aislamiento. Solo lee. |

**Límites de lo medido**: la base de demo es chica (18 MB, decenas de filas) y local, sin latencia de red. Por eso el
indicador confiable es el **número de consultas por petición** (no depende del volumen de datos ni de la máquina); los
milisegundos son orientativos. Los índices sin uso no se pueden juzgar con una base de demo.

## 1. Resultado en una página

1. **El problema real de eficiencia era el N+1 del radar comercial.** Con 150 productos, el resumen hacía **2.569
   consultas SQL** por petición. En local no se nota (microsegundos cada una); en Railway la base está en otro
   contenedor y cada consulta paga una ida y vuelta de red. **Corregido**: 2.569 → 39.
2. **El resto de la API es liviana**: p50 5 ms, p95 25 ms, máximo 35 ms en 70 rutas GET; mediana de 4 consultas por
   petición (11 rutas pasan de 20; todas del radar o del ciclo de vida del catálogo).
3. **El costo variable es despreciable; el costo es fijo.** Una jornada típica son ~86.000 peticiones y ~430.000
   consultas, es decir ~0,5 % de un vCPU y ~60 MB de tráfico (§4).
4. **El modelo es sólido en lo estructural** (200 tablas, todas con clave primaria, 312 claves foráneas, 499 CHECK,
   0 fechas sin zona horaria, dinero sin `float` ni `money`: 96 columnas `_clp` enteras y 12 `numeric` para costos unitarios fraccionarios) **y débil en tres cosas**: aislamiento por empresa solo por
   convención de la aplicación (0 tablas con seguridad a nivel de fila), 118 claves foráneas sin índice y retención de
   datos inexistente (las sesiones solo crecían).
5. **Un hallazgo de seguridad**: `GET /publico/club/mis-puntos` y `POST /publico/club/consentimiento` no piden
   autenticación y identifican al socio solo con celular, RUN o código (§6, S1).

## 2. Qué se corrigió en este cambio

| # | Cambio | Antes → después |
|---|---|---|
| E1 | `RadarComercial._carta_y_ventas`: recetas, costo de cada insumo, variantes, recetas por tamaño y ventas por tamaño se cargan **una vez** (5 consultas) en vez de por producto | 752 → 8 consultas · 124 → 9 ms |
| E2 | `_precios_para_cruce` recibe los sinónimos ya cargados (se leía la tabla completa por producto) | 150 lecturas → 1 |
| E3 | `AlertaMargen`: recetas desde lo ya cargado | 1.812 → 31 consultas |
| E4 | Sincronización del catálogo (`asegurar_catalogo_base`): inserciones en lote (`executemany`, modo pipeline de psycopg 3: una sola ida y vuelta) | 13.410 → 610 consultas · 3,3 → 1,7 s |
| E5 | Resumen del radar | **2.569 → 39** consultas · 527 → 143 ms |
| E6 | Paridad de precios | 906 → 13 consultas |
| E7 | `ResumenEstaciones` (cada 10 s) y el sondeo del salón ya no consultan con la pestaña oculta | menos tráfico inútil |
| E8 | `seguridad.purgar_sesiones_viejas`: borra sesiones vencidas o revocadas hace más de 30 días, con tope por llamada | tabla acotada |
| E9 | Medición permanente por petición (`consultas`, `db_ms`) | observabilidad |

Pruebas que fijan el resultado: `test_radar_consultas_constantes.py` (el costeo hace ≤ 10 consultas con 1 o con 26
productos; si vuelve el N+1, falla), `test_purga_sesiones.py`, y las 123 pruebas existentes del radar siguen en verde
(mismo resultado, mismas reglas de cálculo).

### Efecto estimado en producción
Latencia ≈ tiempo local + consultas × RTT a la base. El RTT dentro de Railway **no se midió** (es una suposición: 0,5 a
2 ms); con 1 ms:

| Operación (150 productos) | Antes | Después |
|---|---|---|
| Resumen del radar | ≈ 3,1 s | ≈ 0,18 s |
| Paridad de precios | ≈ 1,1 s | ≈ 0,07 s |
| Alertas de costo | ≈ 2,1 s | ≈ 0,11 s |
| Primera sincronización del catálogo tras editar la carta | ≈ 16 s | ≈ 2,3 s |

## 3. Peticiones: lo que cuesta cada una

Base de toda petición con sesión: **3 a 5 consultas** (sesión + usuario, membresías, y el segundo factor para roles
administrativos), es decir ~3 ms. Rutas típicas (con demo, tibias):

| Ruta | Consultas | ms |
|---|---|---|
| `GET /sesion` | 3 | 2,8 |
| `GET /cafeteria/yo` | 5 | 2,8 |
| `…/mesas`, `…/cuentas-abiertas`, `…/pedidos-web` | 4 | 3–5 |
| `…/carta` | 6 | 5,6 |
| `…/salon` | 8 | 6,7 |
| `…/estaciones/resumen` | 6 | 4,5 |
| `…/estaciones/{e}/pendientes` y `/historico` | 4 + 4 | 8 + 8 |
| `/cafeteria/avisos` | 5 | 3,3 |
| Radar (resumen, matriz, predicción…) | 39 a 173 (con datos de demo) | 15–35 |

Rutas más pesadas en bytes (sin comprimir en la API): `radar/abastecimiento/lista-compra` 97 KB,
`radar/prediccion` 54 KB, `radar/abastecimiento` 51 KB. El front (Next.js) comprime hacia el navegador; la API no.

## 4. Carga y costo

Sondeos del front (`setInterval`), que son casi todo el tráfico de una cafetería:

| Pantalla | Cada | Peticiones por ciclo |
|---|---|---|
| Caja (`cargarSucursal`) | 10 s | **5** (mesas, carta, cuentas abiertas, pedidos web, salón) + 1 del contador de estaciones |
| Cocina | 5 s | 2 (pendientes + histórico) |
| Salón | 10 s | 1 (+ 1 del contador) |
| Avisos | 60 s | 1 |

Escenario: 2 cajas, 1 cocina, 1 salón, 1 gerencia, 12 h abiertos → ≈ 2 peticiones/s → **≈ 86.000 peticiones/día**,
~5 consultas cada una ≈ **430.000 consultas/día** (indexadas, simples); ~7 KB cada 10 s por caja ≈ **60 MB/día**.
CPU de aplicación: 86.000 × ~5 ms ≈ 430 s/día ≈ **0,5 % de un vCPU**.

**Costo**: el uso variable no mueve la aguja. El gasto es fijo por servicio (front, API, PostgreSQL) y depende del plan de
Railway, que cambia; no se cotiza aquí para no inventar cifras — usar la calculadora de Railway con: 1 API (0,5 vCPU / 512 MB
sobran), 1 front, PostgreSQL < 1 GB. Lo que sí cuesta caro es la **latencia percibida**, y eso era el N+1 (§2).

Margen de mejora sin cambiar la arquitectura: la caja pide la **carta completa cada 10 s** aunque casi nunca cambia.
Con `ETag`/`If-None-Match` (304 sin cuerpo) o pidiéndola solo al volver a enfocar la pestaña, bajaría ~1/5 del tráfico de
caja. No se aplicó: toca el contrato de la caja offline (decisión de producto).

## 5. Modelo de datos (200 tablas, 431 índices, 312 FK, 499 CHECK, 18 MB)

| # | Hallazgo | Severidad | Detalle |
|---|---|---|---|
| M1 | **0 de 200 tablas con seguridad a nivel de fila** | Media | El aislamiento entre empresas depende de que **cada** consulta filtre por `empresa_id`. Hoy hay una sola empresa y pruebas de aislamiento (`aislamiento.py`, `test_aislamiento_roles.py`), pero un `SELECT` olvidado fugaría datos. Antes de multiempresa real: RLS o una capa que inyecte el filtro. |
| M2 | **118 claves foráneas sin índice** en la tabla hija | Media | Ej.: `comanda_eventos(empresa_id, comanda_id)`, `caja_movimientos(empresa_id, sucursal_id, turno_id)`, `bajas_inventario(empresa_id, insumo_id)`, `comandas(empresa_id, sucursal_id, cuenta_id)`, `conteos_inventario`, `cotizaciones_proveedor`. Afecta a los `JOIN` por esa llave y a borrar/actualizar el padre. Hoy con decenas de filas no se nota; con meses de operación sí. SQL para generarlos abajo. |
| M3 | 8 tablas con `empresa_id` pero sin índice que lo tenga como primera columna | Media | `auditoria_operaciones`, `comanda_eventos`, `conciliaciones_bancarias`, `documento_venta_eventos`, `integraciones_webhooks_log`, `lote_eventos`, `membresias`, `sesiones`. Son tablas de eventos que crecen sin parar. |
| M4 | 2 índices duplicados | Baja | `cierres_mensuales` (`pkey` = `idx_cierres_mensuales_empresa`); `simulaciones_precio` (clave única = `simulaciones_precio_producto`). Se pueden borrar los redundantes. |
| M5 | 15 columnas tipo estado sin `CHECK` | Media | Entre ellas **`usuarios.rol`**: la base acepta cualquier texto como rol. También `outbox_eventos.tipo`, `documento_venta_eventos.estado`, `mi_senales.canal`, `cxp_movimientos.medio`. |
| M6 | 21 tablas sin `empresa_id` | Info | Núcleo compartido heredado (`productos`, `movimientos_stock`, `core_bodegas`, `core_stock_bodega`, `unidades`…), catálogos globales (`roles_catalogo`, `ajustes_plataforma`) y tablas de abuso público. Revisar que ninguna tenga datos de una sola empresa. |
| M7 | 4 tablas sin ninguna referencia en el código | Baja | `bodega_movimientos`, `cierres_mensuales`, `empresa_servicios`, `fidelizacion_origenes_legados`. Candidatas a retirar tras confirmarlo; **no se borró nada**. |
| M8 | **Retención**: sin purga | Media | `sesiones` (corregido, E8), `claves_idempotencia`, `outbox_eventos`, `eventos_seguridad_publica`, `limites_tasa_publico`, `integraciones_webhooks_log`. La `auditoria` debe ser append-only; el resto necesita una política de días. |
| — | Falso positivo | — | `simulaciones_precio.costo_origen` es texto porque es una etiqueta de origen, no un monto. Dinero: enteros y `numeric`, nunca `float`. |

**SQL para M2 (no aplicado; requiere migración y tu orden)**: generar los índices que faltan con
```sql
SELECT format('CREATE INDEX CONCURRENTLY IF NOT EXISTS %I ON %s (%s);',
              'idx_' || left(c.conrelid::regclass::text, 40) || '_' || substr(md5(c.conname), 1, 6),
              c.conrelid::regclass, (SELECT string_agg(a.attname, ', ' ORDER BY k.ord) FROM unnest(c.conkey) WITH ORDINALITY k(attnum, ord)
                                      JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.attnum))
FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
WHERE c.contype = 'f' AND n.nspname = 'public'
  AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = c.conrelid AND (i.indkey::int2[])[0:cardinality(c.conkey) - 1] = c.conkey);
```
Empezar por las tablas de eventos y movimientos (M2+M3), que son las que crecen. Cada índice nuevo cuesta escritura
y espacio: no crear los 118 a ciegas; priorizar por crecimiento.

## 6. Lógica y comportamiento

| # | Hallazgo | Severidad |
|---|---|---|
| S1 | **Seguridad**: `/publico/club/mis-puntos` y `/publico/club/consentimiento` sin autenticación; el socio se identifica con celular, RUN o código y solo hay límite por IP. Quien conozca un celular lee nombre, saldo, cartola y teléfono enmascarado, y puede **cambiar el consentimiento de WhatsApp** de otra persona. Además la respuesta 200/404 revela quién es socio. Decisión de producto pendiente: verificar con un código por mensaje. | **Alta** |
| L1 | **Corte X/Z** (`caja.corte`): `debito` siempre `0` y toda la tarjeta se informa como `credito_tarjeta` (el código lo admite: «débito/crédito no se distinguen aún»). El voucher de Getnet sí trae la separación; el corte debería usarla. El día de hoy el corte de `/efectivo` no puede responder «¿cuánto fue débito y cuánto crédito?». | Media |
| L2 | **Corte X/Z**: `fiado` suma pagos con medio `credito`, pero los medios de caja son efectivo, tarjeta y transferencia: la rama parece inalcanzable. Confirmar si el crédito empresarial debe aparecer en el corte. | Baja |
| L3 | `/efectivo` solo mostraba los turnos de **hoy** → no se podía cortar un día anterior ni se avisaba de errores. **Corregido** (selector de día hasta 92 días, estados vacío y de error; E2E `e2e_efectivo.py`). | Media (corregida) |
| L4 | Autenticación = 3 a 5 consultas por petición. Una caché de sesión de pocos segundos la bajaría a ~1, pero retrasaría la revocación de una sesión (SEC-A01 exige que una baja mate sesiones vivas). Solo con decisión de seguridad. | Info |
| L5 | `OpenAPI` apagado en staging/producción (`cookie_segura`): sin documentación consultable. **Resuelto**: `docs/api/openapi.json` versionado y `GET /contrato/openapi.json` con sesión de plataforma. | Media (resuelta) |
| L6 | `GET /cafeteria/mercado/radar/abastecimiento/lista-compra` responde 97 KB sin paginar ni comprimir. | Baja |
| L7 | 118 variables de entorno leídas por el servicio; solo ~30 están en `.env.example`. Ahora `docs/api/VARIABLES.md` las lista todas, generado desde el código. | Info |

## 7. Plan priorizado

1. **Ya hecho** (este cambio): E1–E9, selector de día en `/efectivo`, contrato OpenAPI, variables, manual.
2. **Con tu decisión**: S1 (verificación del club), L1 (débito/crédito en el corte), política de retención (M8), ETag de la carta (§4).
3. **Con tu orden de migración** (el repositorio no despliega solo, pero las migraciones se aplican al arrancar): índices de M2/M3,
   `CHECK` en `usuarios.rol` y demás (M5), limpieza de duplicados (M4) y de tablas sin uso (M7).
4. **Antes de multiempresa**: RLS (M1) y revisión de las 21 tablas sin `empresa_id` (M6).
5. **Operación**: dejar `MEDIR_RESPUESTA=1` en staging para ver `Server-Timing` en el navegador, y agregar al panel de logs
   una alarma para `consultas > 100` por petición (el síntoma del N+1).

## 8. Cómo repetir esta auditoría

```bash
# API de demo con medición
DEMO_PG=postgresql://postgres@localhost:55432/postgres MEDIR_RESPUESTA=1 DEMO_PORT=8123 DEMO_BASE=fadwa_audit python scripts/demo_local.py &
python scripts/auditoria_rendimiento.py http://127.0.0.1:8123           # cada GET, 7 usuarios
python scripts/auditoria_modelo.py postgresql://postgres@localhost:55432/fadwa_audit
PERFIL_SQL=1 DATABASE_URL_TEST=postgresql://postgres@localhost:55432/postgres python scripts/perf_mercado.py --productos 150
```
