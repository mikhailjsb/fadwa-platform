DROP INDEX IF EXISTS mesas_nombre_local_uq;
DELETE FROM schema_migrations WHERE version = '0177_mesas_nombre_unico';
