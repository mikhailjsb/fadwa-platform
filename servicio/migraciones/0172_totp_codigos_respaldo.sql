-- Códigos de respaldo de un solo uso para Google Authenticator (TOTP).
-- Solo se guarda el hash; el texto en claro se muestra una vez al activar/rotar.
-- Idempotente. Reversión: servicio/migraciones/reversiones/0172_totp_codigos_respaldo.sql

CREATE TABLE IF NOT EXISTS totp_codigos_respaldo (
    id TEXT PRIMARY KEY,
    usuario_id TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    codigo_hash TEXT NOT NULL,
    usado_en TIMESTAMPTZ NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS totp_codigos_respaldo_usuario_idx
    ON totp_codigos_respaldo (usuario_id);

CREATE INDEX IF NOT EXISTS totp_codigos_respaldo_usuario_pendientes_idx
    ON totp_codigos_respaldo (usuario_id)
    WHERE usado_en IS NULL;
