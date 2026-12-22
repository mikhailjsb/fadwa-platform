-- Ámbito de idempotencia por usuario (Issue #225): dos actores de la misma
-- empresa no comparten ni leen respuestas guardadas con la misma clave.
-- Filas previas quedan con usuario_id vacío (legacy); las nuevas siempre
-- escriben el id del actor.

ALTER TABLE claves_idempotencia
    ADD COLUMN IF NOT EXISTS usuario_id TEXT NOT NULL DEFAULT '';

ALTER TABLE claves_idempotencia
    DROP CONSTRAINT IF EXISTS claves_idempotencia_pkey;

ALTER TABLE claves_idempotencia
    ADD PRIMARY KEY (empresa_id, usuario_id, clave);
