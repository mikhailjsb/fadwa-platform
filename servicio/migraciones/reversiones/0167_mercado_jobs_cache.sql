-- Reversión de 0167_mercado_jobs_cache. Manual, con aprobación y respaldo.

DROP INDEX IF EXISTS mi_mercado_jobs_estado_idx;
DROP INDEX IF EXISTS mi_mercado_jobs_empresa_creado_idx;
DROP TABLE IF EXISTS mi_mercado_jobs;

ALTER TABLE mi_fuentes
    DROP COLUMN IF EXISTS cache_hasta,
    DROP COLUMN IF EXISTS cache_content_hash,
    DROP COLUMN IF EXISTS cache_last_modified,
    DROP COLUMN IF EXISTS cache_etag;

DELETE FROM schema_migrations WHERE version = '0167_mercado_jobs_cache';
