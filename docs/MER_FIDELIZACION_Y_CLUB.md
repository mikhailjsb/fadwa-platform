# Modelo entidad-relación: fidelización, Club Fadwa y convivencia con legados

Documento de referencia para ingeniería y operaciones. Describe el **esquema objetivo** tras la migración `0152_clientes_y_fidelizacion_integral`, el contraste con los orígenes de datos y las reglas de convivencia segura en Railway (base compartida).

**Fuentes normativas en el repositorio:**

| Artefacto | Ruta |
|---|---|
| Migración forward | `servicio/migraciones/0152_clientes_y_fidelizacion_integral.sql` |
| Reversión | `servicio/migraciones/reversiones/0152_clientes_y_fidelizacion_integral.sql` |
| Reglas versionadas | `servicio/migraciones/0100_fidelizacion_reglas.sql`, `servicio/fidelizacion.py` |
| Ledger de puntos | `servicio/migraciones/0136_fidelizacion_ledger.sql`, `servicio/cafeteria/fidelizacion_ledger.py` |
| Vínculo en cuenta / salón | `servicio/migraciones/0150_salon_operacion_en_vivo.sql` |
| RUN (módulo 11) | `servicio/cafeteria/run_cl.py` |

---

## 1. Contraste de cuatro orígenes

### 1.1 `fadwa-fidelizacion-main` (PHP / MySQL local)

Aplicación autónoma que Mikhail mantuvo como prototipo operativo del programa de puntos antes de la unificación en la plataforma.

| Aspecto | Característica |
|---|---|
| Motor | MySQL en entorno local / XAMPP típico |
| Multi-empresa | No: un solo negocio implícito |
| Identidad del socio | RUN/RUT chileno con **dígito verificador módulo 11**, teléfono celular, correo; almacenamiento RUN canónico `12345678-9` (sin puntos, `K` mayúscula) — alineado con `run_cl.py` |
| Puntos | Saldo global por socio; **lotes con vencimiento a 12 meses** y consumo **FIFO** (primero los lotes que vencen antes) |
| Canje | Equivalencia de negocio **1 punto = $5 CLP** de descuento, con **mínimo 200 puntos** por operación de canje |
| WhatsApp | Consentimiento explícito del socio (no opt-in por defecto) |
| Catálogo | Recompensas fijas en código o tablas propias, no versionadas por empresa |

La migración `0152` declara explícitamente que **absorbe** este modelo: RUN, lotes FIFO 12 m, canje $5/pt mín. 200, WhatsApp.

### 1.2 Club legado `cafeteriafadwadev/cafe` (`sistema_puntos`)

Servicio histórico del Club Fadwa (repo `cafe`, carpeta `sistema_puntos`), desplegado aparte en Railway como servicio `club` (hoy **sin desplegar** en staging; ver `docs/runbooks/staging-railway.md`).

| Aspecto | Característica |
|---|---|
| Motor | MySQL o PostgreSQL según despliegue; esquema **sin** `empresa_id` |
| Tablas típicas (nombres cortos) | `clientes`, `recompensas`, `cupones`, `compras`, `canjes`, `historial_niveles`, `programa_reglas`, `movimientos_puntos`, `codigos_descuento` |
| Reglas de negocio | Niveles Bronce/Plata/Oro, multiplicadores, cupones y catálogo — hoy parametrizables en plataforma vía `fidelizacion_reglas.reglas` (JSON) |
| Integración prevista | Consumir reglas por API (`/fidelizacion/...`); ledger unificado en plataforma (`docs/runbooks/integracion-ecosistema.md`) |

En una base PostgreSQL **compartida** con la plataforma, esas tablas **colisionan por nombre** con objetos que la plataforma podría crear. La política de `0152` es **renombrar a `legado_club_*`**, nunca borrar.

### 1.3 `fadwa-platform` hasta la migración `0151` (inclusive)

Estado del esquema en PostgreSQL **multi-tenant** (`empresa_id` en casi todas las tablas de negocio), sin `0152`.

| Componente | Migraciones | Rol |
|---|---|---|
| Definición del programa | `0100_fidelizacion_reglas` | Borrador único + versión **publicada** inmutable por empresa; JSON con niveles, `clp_por_punto`, catálogo, cupones, `meses_expiracion_puntos` (12 por defecto en `REGLAS_INICIALES`) |
| Ledger | `0136_fidelizacion_ledger` | `fidelizacion_socios`, `fidelizacion_movimientos` (solo inserción), `fidelizacion_migraciones` (ensayo de importación) |
| Operación en salón | `0150_salon_operacion_en_vivo` | `cuentas.socio_fidelizacion_id` → FK compuesta a `fidelizacion_socios`; eventos en `mesa_sesion_eventos` |
| Otros | `0151_kardex_causa_produccion` | Inventario/kardex; **no** altera fidelización |

**Limitaciones antes de `0152`:**

- El socio se identificaba sobre todo por `identificador` (email o teléfono en minúsculas), sin columnas dedicadas `telefono_e164`, `run_normalizado`, `codigo_socio`.
- No existían tablas de **lotes FIFO**, trazabilidad de identidad ni mapa de orígenes legados.
- Crédito empresarial (`clientes_credito`) y pedidos web (`pedidos_web_contacto`) no tenían `socio_id` directo al Club.
- Borradores de ramas paralelas pudieron crear tabla `clientes` con `empresa_id` y columna `cliente_unificado_id` en `cuentas`; `0152` **elimina** ese modelo dual en favor del socio canónico.

### 1.4 Railway `fadwa-cafe` / staging — PostgreSQL compartido

| Aspecto | Detalle |
|---|---|
| Proyecto | `fadwa-cafe`, ambiente `staging` (`docs/runbooks/staging-railway.md`) |
| Servicios | `platform` (API + migraciones), `front`, `web`, instancia **Postgres gestionada** |
| Versión objetivo de motor | **PostgreSQL 18** en el entorno compartido de staging (la documentación histórica del runbook puede citar 16; el contrato operativo actual asume **18** para nuevas verificaciones) |
| Riesgo | La misma base `public` puede contener **residuos del Club legado** (tablas sin `empresa_id`) **y** el esquema `fidelizacion_*` de la plataforma |
| Migración al arrancar | `python -m servicio.migrar` en pre-deploy de `platform`; versión registrada en `schema_migrations` |

La migración `0152` está pensada para ejecutarse **idempotente** en ese entorno: renombra legados, extiende socios, crea lotes y vínculos, hace backfill y preserva datos.

---

## 2. Decisión de arquitectura de datos

### 2.1 Socio canónico

**Entidad única de persona en el Club:** `fidelizacion_socios (empresa_id, id)`.

- Toda acumulación, canje, reversa y lote cuelga de `socio_id`.
- La caja y el salón **vinculan la cuenta operativa** con `cuentas.socio_fidelizacion_id`, no con tablas `clientes` ni `cliente_unificado_id`.
- Tras `0152`, `fidelizacion_socios.cliente_id` **se elimina** (solo existía en borradores previos).

### 2.2 RUN y módulo 11

- Almacenamiento: `run_normalizado` con `CHECK` `^[0-9]{6,8}-[0-9K]$`.
- Validación en aplicación: `servicio/cafeteria/run_cl.py` (módulo 11, igual que `fadwa-fidelizacion-main`).
- Índice único parcial: `(empresa_id, run_normalizado) WHERE run_normalizado IS NOT NULL`.

### 2.3 Teléfono Chile móvil

- Formato obligatorio en columnas dedicadas: **`+569` + 8 dígitos** → regex `^\+569[0-9]{8}$` en `fidelizacion_socios.telefono_e164` y en `pedidos_web_contacto.telefono_e164`.
- Índice único parcial: `(empresa_id, telefono_e164) WHERE telefono_e164 IS NOT NULL`.

### 2.4 Consentimiento WhatsApp

- `consentimiento_whatsapp BOOLEAN NOT NULL DEFAULT false`.
- `consentimiento_whatsapp_en TIMESTAMPTZ` opcional (momento del opt-in).
- **Default false:** no se asume consentimiento por alta de socio o por pedido web.

### 2.5 Lotes FIFO y vencimiento

- Cada acumulación que genere puntos con vencimiento crea fila en `fidelizacion_lotes_puntos` con `vence_en` (política de negocio: **12 meses** desde la acreditación, alineada con `meses_expiracion_puntos` en reglas).
- Índice operativo: `(empresa_id, socio_id, vence_en ASC) WHERE puntos_disponibles > 0` para recorrer FIFO.
- Canje consume lotes registrando `fidelizacion_consumo_lotes` (puente lote ↔ `fidelizacion_movimientos`).
- **Vencimiento (0153):** `vence_en` = acreditación + **12 meses de calendario** (`make_interval(months => 12)`, igual que `DATE_ADD` del PHP; no 360 días). Al vencer, los puntos restantes del lote se descuentan con un movimiento `vencimiento` (referencia `vence:<lote>`, idempotente) y el lote queda en 0. Se aplica al canjear y con el barrido `POST /cafeteria/fidelizacion/vencimientos/procesar`. Un canje **nunca** crea un lote puente con puntos vencidos; el lote puente existe solo para saldo migrado sin lotes.
- **Campañas por WhatsApp:** `GET /campanas/elegibles?canal=whatsapp` exige `consentimiento_whatsapp` además de no estar en opt-out.
- **Alerta a 30 días:** regla de producto/operaciones (avisos antes de `vence_en`); el esquema expone `vence_en` y saldo por lote para consultas y jobs.

### 2.6 Canje en caja

| Regla | Implementación |
|---|---|
| Catálogo | Ítems en `fidelizacion_reglas.reglas.catalogo` (códigos, puntos por beneficio) |
| Valor monetario del canje | `puntos × clp_por_punto` de la versión publicada; en el legado PHP el negocio usaba **$5/pt** y mínimo **200 pts** — en plataforma `clp_por_punto` y entradas del catálogo materializan esa política al publicar reglas |
| Mínimo 200 puntos | Se exige en catálogo / validación de canje según beneficio y reglas publicadas (catálogo Club: el ítem más bajo en `REGLAS_INICIALES` son 150 pts; Gerencia ajusta el borrador antes de publicar para respetar mínimo 200 en canjes libres si aplica) |
| En cuenta | `Nucleo.canjear_fidelizacion_cuenta`: movimiento tipo `canje` + `cuentas.descuento_fidelizacion_clp` y baja de `total_clp` |
| Acumulación al cobrar | En `_resolver_pago`, cuando la cuenta **liquida** y hay `socio_fidelizacion_id`, `FidelizacionLedger.acumular_por_liquidacion` con `referencia_venta = cuenta.id` (idempotente) |

### 2.7 Reversa compensatoria inmutable

- `fidelizacion_movimientos` admite tipos `acumulacion`, `canje`, `reversa`, `migracion`; trigger **solo inserción** (no UPDATE/DELETE).
- `UNIQUE (empresa_id, tipo, referencia_venta)` evita doble efecto por venta.
- Al revertir un pago (`revertir_pago`), `revertir_por_referencia` inserta una **`reversa`** con el delta inverso del **neto** acumulación + canje de esa cuenta, y restaura el descuento de canje en la cuenta si aplica.

### 2.8 Código de socio

- `codigo_socio` para QR / tarjeta; único por empresa cuando no es nulo.
- Backfill `0152`: `CF-` + hash corto si faltaba.

---

## 3. Garantías de no colisión y no destructividad

### 3.1 Principio

**CERO** uso operativo de tablas legadas sin prefijo `fidelizacion_` para el Club en la plataforma. Nombres peligrosos: `clientes`, `recompensas`, `cupones`, `compras`, `canjes` (y afines del listado en `0152`).

### 3.2 Renombre defensivo (`legado_club_*`)

Al inicio de `0152`, para cada nombre en:

`clientes`, `recompensas`, `cupones`, `compras`, `canjes`, `historial_niveles`, `programa_reglas`, `movimientos_puntos`, `codigos_descuento`

si la tabla existe en `public`, **no** existe ya `legado_club_<nombre>`, y la tabla **no** tiene columna `empresa_id` → `ALTER TABLE … RENAME TO legado_club_<nombre>`.

**Nunca `DROP`** de esos residuos.

Caso especial: borrador `clientes` **con** `empresa_id` se migra fila a fila a `fidelizacion_socios` + `fidelizacion_origenes_legados` y luego `RENAME` a `legado_club_clientes_platform`.

### 3.3 Cambios permitidos en plataforma

| Operación | Permitido |
|---|---|
| `CREATE TABLE` nuevas | Solo prefijo `fidelizacion_` (o tablas ya namespaced con `empresa_id`) |
| `ALTER TABLE … ADD COLUMN` | Sí, nullable o `DEFAULT` |
| `DROP` datos legados | **No** |
| `DROP COLUMN cliente_unificado_id` | Sí en `0152` (limpieza de borrador) |

---

## 4. MER / MR definitivo — tablas `fidelizacion_*`

Clave primaria compuesta estándar: `(empresa_id, id)` salvo `fidelizacion_reglas.id` (UUID/texto global).

### 4.1 `fidelizacion_reglas` (0100)

| Columna | Tipo | Notas |
|---|---|---|
| `id` | TEXT PK | |
| `empresa_id` | TEXT NOT NULL | |
| `version` | INTEGER | UNIQUE con empresa |
| `estado` | TEXT | `borrador` \| `publicada` \| `archivada` |
| `reglas` | JSONB | Programa completo (niveles, catálogo, cupones, `meses_expiracion_puntos`, …) |
| `huella` | TEXT | Integridad de publicación |
| Auditoría | TEXT / TIMESTAMPTZ | `creado_por`, `publicado_en`, … |

Índices parciales: una fila `publicada` y una `borrador` por empresa. Trigger de inmutabilidad en versiones publicadas/archivadas.

### 4.2 `fidelizacion_socios` (0136 + 0152)

| Columna | Origen | Notas |
|---|---|---|
| `empresa_id`, `id` | 0136 | PK |
| `identificador` | 0136 | UNIQUE por empresa; históricamente email/tel en minúsculas |
| `nombre` | 0136 | |
| `nivel` | 0136 | Default `bronce` |
| `saldo_puntos` | 0136 | `CHECK >= 0` |
| `opt_out_campanas` | 0136 | Exclusión de campañas |
| `telefono_e164` | 0152 | `+569…` |
| `run_normalizado` | 0152 | RUN módulo 11 |
| `email` | 0152 | |
| `codigo_socio` | 0152 | QR Club |
| `consentimiento_whatsapp` | 0152 | Default **false** |
| `consentimiento_whatsapp_en` | 0152 | |
| `notas_preferencias` | 0152 | |
| `creado_en`, `actualizado_en` | 0136 | |

Índices únicos parciales (0152): teléfono, RUN, `lower(email)`, `codigo_socio`; índice búsqueda `lower(nombre)`.

### 4.3 `fidelizacion_movimientos` (0136)

| Columna | Notas |
|---|---|
| `tipo` | `acumulacion` \| `canje` \| `reversa` \| `migracion` \| `vencimiento` (0153) |
| `puntos` | Positivo acumulación; negativo canje; reversa compensa |
| `referencia_venta` | Típicamente `cuentas.id`; idempotencia |
| `version_reglas` | Versión usada al acumular |
| `motivo`, `actor`, `clave` | Trazabilidad / idempotencia API |
| Trigger | Solo `INSERT` |

FK: `(empresa_id, socio_id)` → `fidelizacion_socios`.

### 4.4 `fidelizacion_migraciones` (0136)

Ensayo y activación de importación desde sistemas externos (`origen`, conteos esperados vs migrados, `discrepancia_puntos`, estados `ensayo_ok` \| `bloqueada_discrepancia` \| `activada`).

### 4.5 `fidelizacion_lotes_puntos` (0152)

| Columna | Notas |
|---|---|
| `socio_id` | FK compuesta a socios |
| `puntos_iniciales`, `puntos_disponibles` | `disponibles <= iniciales` |
| `vence_en` | Vencimiento lote (12 meses) |
| `referencia_venta`, `movimiento_id` | Enlace a venta y movimiento de acumulación |

### 4.6 `fidelizacion_consumo_lotes` (0152)

Detalle FIFO: cada canje desglosa puntos tomados de `lote_id` hacia `movimiento_id` de tipo `canje`.

### 4.7 `fidelizacion_identidad_eventos` (0152)

Auditoría de altas, fusiones, desvínculos, consentimiento WhatsApp, vínculo a cuenta, código socio. Tipos controlados por `CHECK`. `datos JSONB`.

### 4.8 `fidelizacion_origenes_legados` (0152)

Mapa de trazabilidad importación:

| `origen` | Significado |
|---|---|
| `fadwa_fidelizacion_main` | Export MySQL PHP |
| `club_cafe` | `sistema_puntos` legado |
| `platform_clientes_tmp` | Borrador tabla `clientes` con `empresa_id` |
| `manual` | Alta operador |

`UNIQUE (empresa_id, origen, clave_externa)` → un solo socio canónico por clave de origen.

---

## 5. Vínculos desde el resto del modelo operativo

```mermaid
erDiagram
  empresas ||--o{ fidelizacion_socios : "empresa_id"
  fidelizacion_socios ||--o{ fidelizacion_movimientos : "empresa_id, socio_id"
  fidelizacion_socios ||--o{ fidelizacion_lotes_puntos : "empresa_id, socio_id"
  fidelizacion_lotes_puntos ||--o{ fidelizacion_consumo_lotes : "empresa_id, lote_id"
  fidelizacion_movimientos ||--o{ fidelizacion_consumo_lotes : "empresa_id, movimiento_id"
  fidelizacion_socios ||--o{ fidelizacion_identidad_eventos : "empresa_id, socio_id"
  fidelizacion_socios ||--o{ fidelizacion_origenes_legados : "empresa_id, socio_id"
  fidelizacion_socios ||--o{ cuentas : "empresa_id, socio_fidelizacion_id"
  fidelizacion_socios ||--o{ clientes_credito : "empresa_id, socio_id"
  fidelizacion_socios ||--o{ pedidos_web_contacto : "empresa_id, socio_id"
```

### 5.1 `cuentas`

| Columna | Migración | FK |
|---|---|---|
| `socio_fidelizacion_id` | 0150 | `(empresa_id, socio_fidelizacion_id)` → `fidelizacion_socios(empresa_id, id)` |
| `descuento_fidelizacion_clp` | 0152 | Entero ≥ 0; total descontado por canjes en la cuenta abierta |

**No debe existir** `cliente_unificado_id` tras `0152`.

### 5.2 `clientes_credito`

| Columna | Migración | FK |
|---|---|---|
| `socio_id` | 0152 nullable | `(empresa_id, socio_id)` → `fidelizacion_socios` |

Permite asociar cuenta corriente empresarial (RUT) con persona Club sin confundir `clientes_credito.id` con socio.

### 5.3 `pedidos_web_contacto`

| Columna | Migración | FK |
|---|---|---|
| `socio_id` | 0152 nullable | `(empresa_id, socio_id)` → `fidelizacion_socios` |

Contacto web ya exige `telefono_e164` `+569…`; `socio_id` enlaza el pedido al ledger cuando se identifica al comensal.

### 5.4 `mesa_sesion_eventos` (0152)

`mesa_id` pasa a **nullable** para registrar eventos de cliente en cuentas de mostrador/web sin mesa física.

---

## 6. Tablas `legado_club_*` (solo archivo, no operación)

Tras `0152`, pueden coexistir en `public`:

| Nombre típico | Contenido |
|---|---|
| `legado_club_clientes` | Socios del PHP/MySQL Club sin tenant |
| `legado_club_compras`, `legado_club_canjes`, … | Historial legado |
| `legado_club_clientes_platform` | Snapshot del borrador `clientes` multi-empresa |

La aplicación **no** lee ni escribe estas tablas en rutas de producción de la plataforma.

---

## 7. Migración `0152` — resumen ejecutable

1. **§0** — Renombre defensivo `legado_club_*`.
2. **§1** — Extender `fidelizacion_socios`; quitar `cliente_id`; constraints e índices de identidad.
3. **§2** — `cuentas.descuento_fidelizacion_clp`; limpiar `cliente_unificado_id`; `clientes_credito.socio_id`; `pedidos_web_contacto.socio_id` + FKs.
4. **§3** — Crear `fidelizacion_lotes_puntos`, `fidelizacion_consumo_lotes`.
5. **§4** — Crear `fidelizacion_identidad_eventos`, `fidelizacion_origenes_legados`.
6. **§5** — Backfill teléfono/email/código desde `identificador`; migrar `clientes` con `empresa_id` → socios + orígenes; renombrar a `legado_club_clientes_platform`.

Propiedades: **idempotente** (`IF NOT EXISTS`, `ADD COLUMN IF NOT EXISTS`), **no destructiva** de legados.

---

## 8. Reversión `0152`

Archivo: `servicio/migraciones/reversiones/0152_clientes_y_fidelizacion_integral.sql`.

| Acción | Detalle |
|---|---|
| `DROP TABLE` | `fidelizacion_consumo_lotes`, `fidelizacion_lotes_puntos`, `fidelizacion_identidad_eventos`, `fidelizacion_origenes_legados` |
| FK / columnas | Quita `socio_id` de web y crédito; `descuento_fidelizacion_clp` de cuentas |
| `fidelizacion_socios` | Drop columnas 0152 e índices asociados |
| `mesa_sesion_eventos` | `DELETE` filas con `mesa_id` NULL; `mesa_id` NOT NULL otra vez |
| `legado_club_*` | **No** se revierten renombres |
| `schema_migrations` | `DELETE` versión `0152_clientes_y_fidelizacion_integral` |

Requiere respaldo y ventana manual; tras reversión el ledger básico (0136) y `socio_fidelizacion_id` (0150) siguen vigentes.

---

## 9. Verificación en Railway

Usar el script de solo lectura:

`docs/auditoria_mer_railway_ro.sql`

Comprobar: ausencia de tablas peligrosas sin prefijo, presencia de `fidelizacion_*`, FKs hacia socios, **no** existencia de `cuentas.cliente_unificado_id`, conteos en legado vs canónico.

---

## 10. Glosario rápido

| Término | Significado |
|---|---|
| Socio canónico | Fila en `fidelizacion_socios` referenciada por FKs operativas |
| Referencia de venta | En caja, casi siempre `cuentas.id` |
| Ledger | `fidelizacion_movimientos` + saldo en socio (+ lotes en modelo extendido) |
| Reglas publicadas | Única fila `estado = 'publicada'` por empresa en `fidelizacion_reglas` |