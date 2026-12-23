-- =============================================================================
-- Auditoría MER fidelización / Club — SOLO LECTURA (Railway staging u otro Postgres)
-- =============================================================================
-- Uso: ejecutar con un rol de solo lectura (SELECT) contra la base compartida.
-- Prohibido en este archivo: INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE.
-- Recomendado: psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f docs/auditoria_mer_railway_ro.sql
--
-- Referencia: docs/MER_FIDELIZACION_Y_CLUB.md
-- Migración objetivo: 0152_clientes_y_fidelizacion_integral
-- =============================================================================

\set ON_ERROR_STOP on
SET default_transaction_read_only = on;
SET lock_timeout = '5s';
SET statement_timeout = '120s';

SELECT '=== meta ===' AS seccion;
SELECT current_database() AS base_datos,
       current_user AS usuario,
       version() AS postgres_version,
       now() AS auditado_en;

-- -----------------------------------------------------------------------------
-- 1) Inventario de tablas en public
-- -----------------------------------------------------------------------------
SELECT '=== 1_tablas_public ===' AS seccion;

SELECT c.relname AS tabla,
       c.reltuples::bigint AS filas_estimadas_pg,
       pg_size_pretty(pg_total_relation_size(c.oid)) AS tamano_total
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relkind = 'r'
ORDER BY c.relname;

SELECT count(*) AS total_tablas_public
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r';

-- -----------------------------------------------------------------------------
-- 2) Colisión de nombres: tablas peligrosas sin prefijo (deberían NO existir o ser legado renombrado)
-- -----------------------------------------------------------------------------
SELECT '=== 2_colision_nombres_peligrosos ===' AS seccion;

WITH peligrosos AS (
    SELECT unnest(ARRAY[
        'clientes', 'recompensas', 'cupones', 'compras', 'canjes',
        'historial_niveles', 'programa_reglas', 'movimientos_puntos', 'codigos_descuento'
    ]) AS nombre
),
presentes AS (
    SELECT p.nombre,
           to_regclass('public.' || p.nombre) IS NOT NULL AS existe_sin_prefijo,
           to_regclass('public.legado_club_' || p.nombre) IS NOT NULL AS existe_legado_club
    FROM peligrosos p
)
SELECT nombre,
       existe_sin_prefijo,
       existe_legado_club,
       CASE
           WHEN existe_sin_prefijo THEN 'RIESGO: tabla sin prefijo aún presente — verificar empresa_id y ejecutar 0152 si aplica'
           WHEN existe_legado_club THEN 'OK: residuo en legado_club_*'
           ELSE 'OK: ausente'
       END AS evaluacion
FROM presentes
ORDER BY nombre;

-- Tablas legado_club_* (archivo)
SELECT c.relname AS tabla_legado_club,
       c.reltuples::bigint AS filas_estimadas_pg
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relkind = 'r'
  AND c.relname LIKE 'legado_club_%'
ORDER BY c.relname;

-- Borrador platform preservado
SELECT CASE
           WHEN to_regclass('public.legado_club_clientes_platform') IS NOT NULL
           THEN 'presente'
           ELSE 'ausente'
       END AS legado_club_clientes_platform;

-- -----------------------------------------------------------------------------
-- 3) Tablas fidelizacion_* (definitivas)
-- -----------------------------------------------------------------------------
SELECT '=== 3_tablas_fidelizacion ===' AS seccion;

SELECT c.relname AS tabla_fidelizacion,
       c.reltuples::bigint AS filas_estimadas_pg
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relkind = 'r'
  AND c.relname LIKE 'fidelizacion_%'
ORDER BY c.relname;

-- Migración 0152 aplicada en schema_migrations
SELECT CASE
           WHEN EXISTS (
               SELECT 1 FROM schema_migrations
               WHERE version = '0152_clientes_y_fidelizacion_integral'
           ) THEN '0152_registrada'
           ELSE '0152_NO_registrada'
       END AS estado_migracion_0152;

SELECT version, aplicada_en
FROM schema_migrations
WHERE version LIKE '%fidelizacion%' OR version IN (
    '0100_fidelizacion_reglas',
    '0136_fidelizacion_ledger',
    '0150_salon_operacion_en_vivo',
    '0152_clientes_y_fidelizacion_integral'
)
ORDER BY aplicada_en;

-- -----------------------------------------------------------------------------
-- 4) Columnas de fidelizacion_socios (modelo canónico)
-- -----------------------------------------------------------------------------
SELECT '=== 4_columnas_fidelizacion_socios ===' AS seccion;

SELECT column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'fidelizacion_socios'
ORDER BY ordinal_position;

-- Columnas que NO deberían existir tras 0152
SELECT column_name AS columna_obsoleta
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'fidelizacion_socios'
  AND column_name = 'cliente_id';

-- -----------------------------------------------------------------------------
-- 5) Índices únicos parciales e índices clave en socios
-- -----------------------------------------------------------------------------
SELECT '=== 5_indices_fidelizacion_socios ===' AS seccion;

SELECT indexname,
       indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'fidelizacion_socios'
ORDER BY indexname;

SELECT indexname,
       indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'fidelizacion_lotes_puntos'
ORDER BY indexname;

-- -----------------------------------------------------------------------------
-- 6) FKs hacia y desde el universo fidelizacion_*
-- -----------------------------------------------------------------------------
SELECT '=== 6_fks_fidelizacion ===' AS seccion;

-- FKs donde la tabla referenciada es fidelizacion_socios u otra fidelizacion_*
SELECT con.conname AS constraint_name,
       src.relname AS tabla_origen,
       array_agg(sa.attname ORDER BY u.ord) AS columnas_origen,
       tgt.relname AS tabla_destino,
       array_agg(ta.attname ORDER BY u.ord) AS columnas_destino
FROM pg_constraint con
JOIN pg_class src ON src.oid = con.conrelid
JOIN pg_class tgt ON tgt.oid = con.confrelid
JOIN pg_namespace n ON n.oid = src.relnamespace
JOIN LATERAL unnest(con.conkey) WITH ORDINALITY AS u(attnum, ord) ON true
JOIN pg_attribute sa ON sa.attrelid = src.oid AND sa.attnum = u.attnum
JOIN LATERAL unnest(con.confkey) WITH ORDINALITY AS v(attnum, ord) ON v.ord = u.ord
JOIN pg_attribute ta ON ta.attrelid = tgt.oid AND ta.attnum = v.attnum
WHERE con.contype = 'f'
  AND n.nspname = 'public'
  AND (
      tgt.relname LIKE 'fidelizacion_%'
      OR src.relname LIKE 'fidelizacion_%'
  )
GROUP BY con.conname, src.relname, tgt.relname
ORDER BY tgt.relname, src.relname, con.conname;

-- Vínculos operativos esperados (cuentas, crédito, web)
SELECT '=== 6b_fks_operativas_socio ===' AS seccion;

SELECT con.conname,
       c.relname AS tabla,
       pg_get_constraintdef(con.oid) AS definicion
FROM pg_constraint con
JOIN pg_class c ON c.oid = con.conrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND con.contype = 'f'
  AND con.conname IN (
      'cuentas_socio_fidelizacion_fk',
      'clientes_credito_socio_fk',
      'pedidos_web_contacto_socio_fk'
  )
ORDER BY con.conname;

-- -----------------------------------------------------------------------------
-- 7) cliente_unificado_id — NO debería existir tras 0152
-- -----------------------------------------------------------------------------
SELECT '=== 7_cliente_unificado_id_debe_ausente ===' AS seccion;

SELECT table_name,
       column_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND column_name = 'cliente_unificado_id'
ORDER BY table_name;

-- descuento_fidelizacion_clp en cuentas (sí esperado con 0152)
SELECT column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'cuentas'
  AND column_name IN ('socio_fidelizacion_id', 'descuento_fidelizacion_clp', 'cliente_unificado_id')
ORDER BY column_name;

-- -----------------------------------------------------------------------------
-- 8) Conteos exactos de filas (tablas clave)
-- -----------------------------------------------------------------------------
SELECT '=== 8_conteos_filas ===' AS seccion;

-- fidelizacion_* (dinámico: solo tablas existentes)
DO $$
DECLARE
    r RECORD;
    cnt bigint;
BEGIN
    CREATE TEMP TABLE IF NOT EXISTS _audit_conteos (tabla text, filas bigint) ON COMMIT DROP;
    TRUNCATE _audit_conteos;
    FOR r IN
        SELECT c.relname AS tname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relkind = 'r'
          AND (c.relname LIKE 'fidelizacion_%' OR c.relname LIKE 'legado_club_%')
        ORDER BY c.relname
    LOOP
        EXECUTE format('SELECT count(*)::bigint FROM public.%I', r.tname) INTO cnt;
        INSERT INTO _audit_conteos VALUES (r.tname, cnt);
    END LOOP;
END $$;

SELECT * FROM _audit_conteos ORDER BY tabla;

-- Conteos adicionales operativos
SELECT 'cuentas_con_socio' AS metrica,
       count(*) AS filas
FROM cuentas
WHERE socio_fidelizacion_id IS NOT NULL;

SELECT 'clientes_credito_con_socio' AS metrica,
       count(*) AS filas
FROM clientes_credito
WHERE socio_id IS NOT NULL;

SELECT 'pedidos_web_contacto_con_socio' AS metrica,
       count(*) AS filas
FROM pedidos_web_contacto
WHERE socio_id IS NOT NULL;

-- -----------------------------------------------------------------------------
-- 9) Calidad de datos en socios (muestras agregadas, sin PII detallada)
-- -----------------------------------------------------------------------------
SELECT '=== 9_calidad_fidelizacion_socios ===' AS seccion;

SELECT count(*) AS total_socios,
       count(*) FILTER (WHERE telefono_e164 IS NOT NULL) AS con_telefono_e164,
       count(*) FILTER (WHERE run_normalizado IS NOT NULL) AS con_run,
       count(*) FILTER (WHERE email IS NOT NULL) AS con_email,
       count(*) FILTER (WHERE codigo_socio IS NOT NULL) AS con_codigo_socio,
       count(*) FILTER (WHERE consentimiento_whatsapp) AS consentimiento_whatsapp_true,
       count(*) FILTER (WHERE telefono_e164 IS NOT NULL AND telefono_e164 !~ '^\+569[0-9]{8}$') AS telefono_formato_invalido,
       count(*) FILTER (WHERE run_normalizado IS NOT NULL AND run_normalizado !~ '^[0-9]{6,8}-[0-9K]$') AS run_formato_invalido
FROM fidelizacion_socios;

-- Duplicados teóricos (deberían estar bloqueados por índices únicos parciales)
SELECT 'telefono_duplicado_misma_empresa' AS chequeo,
       empresa_id,
       telefono_e164,
       count(*) AS repeticiones
FROM fidelizacion_socios
WHERE telefono_e164 IS NOT NULL
GROUP BY empresa_id, telefono_e164
HAVING count(*) > 1
LIMIT 20;

SELECT 'run_duplicado_misma_empresa' AS chequeo,
       empresa_id,
       run_normalizado,
       count(*) AS repeticiones
FROM fidelizacion_socios
WHERE run_normalizado IS NOT NULL
GROUP BY empresa_id, run_normalizado
HAVING count(*) > 1
LIMIT 20;

-- -----------------------------------------------------------------------------
-- 10) Lotes FIFO y movimientos (coherencia superficial)
-- -----------------------------------------------------------------------------
SELECT '=== 10_lotes_y_movimientos ===' AS seccion;

SELECT count(*) AS lotes_total,
       count(*) FILTER (WHERE puntos_disponibles > 0) AS lotes_con_saldo,
       count(*) FILTER (WHERE vence_en < now()) AS lotes_vencidos_con_fecha_pasada,
       count(*) FILTER (WHERE vence_en < now() AND puntos_disponibles > 0) AS lotes_vencidos_con_puntos_restantes
FROM fidelizacion_lotes_puntos;

SELECT tipo,
       count(*) AS movimientos,
       sum(puntos) AS suma_puntos
FROM fidelizacion_movimientos
GROUP BY tipo
ORDER BY tipo;

-- Lotes por vencer en 30 días (alerta operativa)
SELECT count(*) AS lotes_con_puntos_por_vencer_30d
FROM fidelizacion_lotes_puntos
WHERE puntos_disponibles > 0
  AND vence_en > now()
  AND vence_en <= now() + interval '30 days';

-- -----------------------------------------------------------------------------
-- 11) Orígenes legados importados
-- -----------------------------------------------------------------------------
SELECT '=== 11_origenes_legados ===' AS seccion;

SELECT origen,
       count(*) AS filas
FROM fidelizacion_origenes_legados
GROUP BY origen
ORDER BY origen;

-- -----------------------------------------------------------------------------
-- 12) Constraints CHECK de formato en socios
-- -----------------------------------------------------------------------------
SELECT '=== 12_checks_socios ===' AS seccion;

SELECT con.conname,
       pg_get_constraintdef(con.oid) AS definicion
FROM pg_constraint con
JOIN pg_class c ON c.oid = con.conrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relname = 'fidelizacion_socios'
  AND con.contype = 'c'
ORDER BY con.conname;

SELECT '=== fin_auditoria ===' AS seccion;