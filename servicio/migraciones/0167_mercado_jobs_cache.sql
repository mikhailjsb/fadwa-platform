-- Jobs asíncronos de vigilancia/OSINT + caché HTTP incremental de fuentes.
-- Idempotente. Reversión: servicio/migraciones/reversiones/0167_mercado_jobs_cache.sql

CREATE TABLE IF NOT EXISTS mi_mercado_jobs (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('vigilancia', 'osint')),
    estado TEXT NOT NULL DEFAULT 'en_cola'
        CHECK (estado IN ('en_cola', 'en_curso', 'ok', 'parcial', 'fallida')),
    progreso JSONB NOT NULL DEFAULT '{}'::jsonb,
    resumen JSONB NOT NULL DEFAULT '{}'::jsonb,
    creado_por TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    terminado_en TIMESTAMPTZ,
    PRIMARY KEY (empresa_id, id)
);

CREATE INDEX IF NOT EXISTS mi_mercado_jobs_empresa_creado_idx
    ON mi_mercado_jobs (empresa_id, creado_en DESC);

CREATE INDEX IF NOT EXISTS mi_mercado_jobs_estado_idx
    ON mi_mercado_jobs (empresa_id, estado)
    WHERE estado IN ('en_cola', 'en_curso');

ALTER TABLE mi_fuentes
    ADD COLUMN IF NOT EXISTS cache_etag TEXT,
    ADD COLUMN IF NOT EXISTS cache_last_modified TEXT,
    ADD COLUMN IF NOT EXISTS cache_content_hash TEXT,
    ADD COLUMN IF NOT EXISTS cache_hasta TIMESTAMPTZ;

COMMENT ON COLUMN mi_fuentes.cache_etag IS 'ETag HTTP de la última descarga exitosa';
COMMENT ON COLUMN mi_fuentes.cache_last_modified IS 'Last-Modified HTTP de la última descarga';
COMMENT ON COLUMN mi_fuentes.cache_content_hash IS 'SHA-256 del cuerpo descargado (para omitir re-parseo)';
COMMENT ON COLUMN mi_fuentes.cache_hasta IS 'TTL: no reconsultar la red antes de este instante si hay hash válido';
