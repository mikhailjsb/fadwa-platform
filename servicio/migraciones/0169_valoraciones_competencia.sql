-- Valoración pública agregada de competidores (puntaje y cantidad de reseñas), sin texto ni autores.
-- Idempotente. Reversión: servicio/migraciones/reversiones/0169_valoraciones_competencia.sql

ALTER TABLE mi_competidores
    ADD COLUMN IF NOT EXISTS google_place_id TEXT,
    ADD COLUMN IF NOT EXISTS google_place_nombre TEXT;

CREATE TABLE IF NOT EXISTS mi_valoraciones (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    competidor_id TEXT,                       -- NULL = el propio local (Fadwa)
    proveedor TEXT NOT NULL DEFAULT 'google_places' CHECK (proveedor IN ('google_places')),
    place_id TEXT NOT NULL,
    puntaje NUMERIC(2,1) CHECK (puntaje IS NULL OR (puntaje >= 1 AND puntaje <= 5)),
    total_resenas INTEGER NOT NULL DEFAULT 0 CHECK (total_resenas >= 0),
    dia DATE NOT NULL,
    capturado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, competidor_id) REFERENCES mi_competidores(empresa_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS mi_valoraciones_dia_idx
    ON mi_valoraciones (empresa_id, COALESCE(competidor_id, '_propio'), proveedor, dia);
CREATE INDEX IF NOT EXISTS mi_valoraciones_reciente_idx ON mi_valoraciones (empresa_id, dia DESC);
