-- Reversión de 0168_seguridad_publica. Manual, con aprobación y respaldo.

DROP TABLE IF EXISTS limites_tasa_publico;
DROP TABLE IF EXISTS ips_bloqueadas_publico;
DROP INDEX IF EXISTS eventos_seguridad_publica_tipo_creado_idx;
DROP INDEX IF EXISTS eventos_seguridad_publica_ip_creado_idx;
DROP INDEX IF EXISTS eventos_seguridad_publica_creado_idx;
DROP TABLE IF EXISTS eventos_seguridad_publica;

DELETE FROM schema_migrations WHERE version = '0168_seguridad_publica';
