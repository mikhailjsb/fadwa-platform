-- Reversión de 0152_clientes_y_fidelizacion_integral. Manual, con aprobación y respaldo.
-- No borra filas de negocio ajenas: solo deshace columnas/tablas introducidas aquí.

-- Restaura NOT NULL en mesa_id solo si no quedan eventos sin mesa.
DELETE FROM mesa_sesion_eventos WHERE mesa_id IS NULL;
ALTER TABLE mesa_sesion_eventos
    ALTER COLUMN mesa_id SET NOT NULL;

ALTER TABLE clientes_credito DROP CONSTRAINT IF EXISTS clientes_credito_unificado_fk;
ALTER TABLE clientes_credito DROP COLUMN IF EXISTS cliente_unificado_id;

ALTER TABLE cuentas DROP CONSTRAINT IF EXISTS cuentas_cliente_unificado_fk;
DROP INDEX IF EXISTS cuentas_cliente_unificado_idx;
ALTER TABLE cuentas
    DROP COLUMN IF EXISTS cliente_unificado_id,
    DROP COLUMN IF EXISTS descuento_fidelizacion_clp;

ALTER TABLE fidelizacion_socios DROP CONSTRAINT IF EXISTS fidelizacion_socios_cliente_fk;
DROP INDEX IF EXISTS fidelizacion_socios_cliente_idx;
ALTER TABLE fidelizacion_socios DROP COLUMN IF EXISTS cliente_id;

DROP INDEX IF EXISTS clientes_rut_idx;
DROP INDEX IF EXISTS clientes_correo_idx;
DROP INDEX IF EXISTS clientes_nombre_idx;
DROP INDEX IF EXISTS clientes_telefono_unico;
DROP TABLE IF EXISTS clientes;

DELETE FROM schema_migrations WHERE version = '0152_clientes_y_fidelizacion_integral';
