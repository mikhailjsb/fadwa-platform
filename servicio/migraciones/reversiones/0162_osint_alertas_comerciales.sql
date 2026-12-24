-- Reversión de 0162_osint_alertas_comerciales.sql
DROP TABLE IF EXISTS mi_osint_alertas;
DROP TABLE IF EXISTS mi_osint_senales;
DELETE FROM schema_migrations WHERE version = '0162_osint_alertas_comerciales';
