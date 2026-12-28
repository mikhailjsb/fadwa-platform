ALTER TABLE mi_observaciones
    DROP COLUMN IF EXISTS vistas, DROP COLUMN IF EXISTS compartidos, DROP COLUMN IF EXISTS guardados,
    DROP COLUMN IF EXISTS duracion_s, DROP COLUMN IF EXISTS es_reel, DROP COLUMN IF EXISTS es_colaboracion;
