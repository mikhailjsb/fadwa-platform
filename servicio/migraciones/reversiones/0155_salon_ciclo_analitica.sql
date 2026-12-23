-- Reversión de 0155_salon_ciclo_analitica. Manual, con aprobación y respaldo.

DROP VIEW IF EXISTS v_ds_eventos_mesa;
DROP VIEW IF EXISTS v_ds_linea_venta;
DROP VIEW IF EXISTS v_ds_visita_salon;

DROP TABLE IF EXISTS salon_parametros;

DROP INDEX IF EXISTS cuentas_una_abierta_por_mesa;
DROP INDEX IF EXISTS cuentas_canal_servicio_idx;
DROP INDEX IF EXISTS cuentas_zona_snapshot_idx;

ALTER TABLE cuentas DROP CONSTRAINT IF EXISTS cuentas_mesa_origen_fk;
ALTER TABLE cuentas DROP CONSTRAINT IF EXISTS cuentas_cuenta_unida_fk;
ALTER TABLE cuentas DROP CONSTRAINT IF EXISTS cuentas_estado_operativo_check;
ALTER TABLE cuentas ADD CONSTRAINT cuentas_estado_operativo_check
    CHECK (estado_operativo IS NULL OR estado_operativo IN (
        'esperando_atencion', 'en_preparacion', 'lista_retiro', 'servida'
    ));

ALTER TABLE cuentas
    DROP COLUMN IF EXISTS cuenta_pedida_en,
    DROP COLUMN IF EXISTS canal_servicio,
    DROP COLUMN IF EXISTS motivo_visita,
    DROP COLUMN IF EXISTS zona_snapshot,
    DROP COLUMN IF EXISTS asientos_snapshot,
    DROP COLUMN IF EXISTS mesa_origen_id,
    DROP COLUMN IF EXISTS cuenta_unida_en_id;

ALTER TABLE mesa_sesion_eventos DROP CONSTRAINT IF EXISTS mesa_sesion_eventos_tipo_check;
ALTER TABLE mesa_sesion_eventos ADD CONSTRAINT mesa_sesion_eventos_tipo_check
    CHECK (tipo IN (
        'apertura', 'cierre', 'estado', 'asignacion', 'comensales', 'cliente', 'limpieza'
    ));

DELETE FROM schema_migrations WHERE version = '0155_salon_ciclo_analitica';
