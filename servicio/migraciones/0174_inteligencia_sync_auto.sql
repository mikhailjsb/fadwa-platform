-- Sincronización autónoma de inteligencia comercial (precios, señales, abastecimiento).
-- Idempotente. Reversión: servicio/migraciones/reversiones/0174_inteligencia_sync_auto.sql

CREATE TABLE IF NOT EXISTS inteligencia_sync_auto (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    iniciada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    terminada_en TIMESTAMPTZ,
    estado TEXT NOT NULL DEFAULT 'en_curso'
        CHECK (estado IN ('en_curso', 'ok', 'parcial', 'fallida')),
    disparada_por TEXT NOT NULL DEFAULT 'scheduler',
    resumen JSONB NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (empresa_id, id)
);

CREATE INDEX IF NOT EXISTS inteligencia_sync_auto_reciente
    ON inteligencia_sync_auto (empresa_id, iniciada_en DESC);
