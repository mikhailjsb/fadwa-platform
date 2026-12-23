-- Reversión de 0150_salon_operacion_en_vivo. Manual, con aprobación y respaldo.

DROP TABLE IF EXISTS mesa_sesion_eventos;

ALTER TABLE mesas DROP COLUMN IF EXISTS por_limpiar;

ALTER TABLE cuentas DROP CONSTRAINT IF EXISTS cuentas_socio_fidelizacion_fk;
DROP INDEX IF EXISTS cuentas_atendido_por_idx;
DROP INDEX IF EXISTS cuentas_socio_idx;

ALTER TABLE cuentas
    DROP COLUMN IF EXISTS atendido_por,
    DROP COLUMN IF EXISTS comensales,
    DROP COLUMN IF EXISTS socio_fidelizacion_id,
    DROP COLUMN IF EXISTS preferencias_cliente,
    DROP COLUMN IF EXISTS estado_operativo;

DELETE FROM schema_migrations WHERE version = '0150_salon_operacion_en_vivo';
