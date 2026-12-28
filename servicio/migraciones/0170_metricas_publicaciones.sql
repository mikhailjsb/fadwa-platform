-- Métricas públicas agregadas de publicaciones (reels y posts) de fuentes oficiales: sin identidades.
-- Idempotente. Reversión: servicio/migraciones/reversiones/0170_metricas_publicaciones.sql
ALTER TABLE mi_observaciones
    ADD COLUMN IF NOT EXISTS vistas INTEGER CHECK (vistas IS NULL OR vistas >= 0),
    ADD COLUMN IF NOT EXISTS compartidos INTEGER CHECK (compartidos IS NULL OR compartidos >= 0),
    ADD COLUMN IF NOT EXISTS guardados INTEGER CHECK (guardados IS NULL OR guardados >= 0),
    ADD COLUMN IF NOT EXISTS duracion_s INTEGER CHECK (duracion_s IS NULL OR duracion_s >= 0),
    ADD COLUMN IF NOT EXISTS es_reel BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS es_colaboracion BOOLEAN NOT NULL DEFAULT false;
