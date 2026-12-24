-- Reversión de 0163_geo_sucursal_competencia.sql
DROP INDEX IF EXISTS sucursales_geo_idx;

ALTER TABLE mi_panel_chillan_semillas
    DROP COLUMN IF EXISTS latitud,
    DROP COLUMN IF EXISTS longitud;

ALTER TABLE sucursales
    DROP COLUMN IF EXISTS longitud,
    DROP COLUMN IF EXISTS latitud,
    DROP COLUMN IF EXISTS direccion;

DELETE FROM schema_migrations WHERE version = '0163_geo_sucursal_competencia';
