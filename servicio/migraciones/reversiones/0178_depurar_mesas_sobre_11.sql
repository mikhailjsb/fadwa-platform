-- Esta migración elimina datos (mesas sin uso numeradas sobre la 11) y no se puede deshacer: la reversión solo quita su registro.
-- Para recuperar mesas se agregan de nuevo desde el salón.
DELETE FROM schema_migrations WHERE version = '0178_depurar_mesas_sobre_11';
