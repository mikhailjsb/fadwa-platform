-- Reversión de 0172_totp_codigos_respaldo
DROP TABLE IF EXISTS totp_codigos_respaldo;
DELETE FROM schema_migrations WHERE version = '0172_totp_codigos_respaldo';
