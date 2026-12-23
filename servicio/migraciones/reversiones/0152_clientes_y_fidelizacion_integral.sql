-- Reversión de 0152_clientes_y_fidelizacion_integral. Manual, con aprobación y respaldo.
-- No borra tablas legado_club_* (residuos preservados a propósito).

DROP TABLE IF EXISTS fidelizacion_consumo_lotes;
DROP TABLE IF EXISTS fidelizacion_lotes_puntos;
DROP TABLE IF EXISTS fidelizacion_identidad_eventos;
DROP TABLE IF EXISTS fidelizacion_origenes_legados;

ALTER TABLE pedidos_web_contacto DROP CONSTRAINT IF EXISTS pedidos_web_contacto_socio_fk;
DROP INDEX IF EXISTS pedidos_web_contacto_socio_idx;
ALTER TABLE pedidos_web_contacto DROP COLUMN IF EXISTS socio_id;

ALTER TABLE clientes_credito DROP CONSTRAINT IF EXISTS clientes_credito_socio_fk;
ALTER TABLE clientes_credito DROP COLUMN IF EXISTS socio_id;

ALTER TABLE cuentas DROP COLUMN IF EXISTS descuento_fidelizacion_clp;

DROP INDEX IF EXISTS fidelizacion_socios_nombre_idx;
DROP INDEX IF EXISTS fidelizacion_socios_codigo_unico;
DROP INDEX IF EXISTS fidelizacion_socios_email_unico;
DROP INDEX IF EXISTS fidelizacion_socios_run_unico;
DROP INDEX IF EXISTS fidelizacion_socios_telefono_unico;

ALTER TABLE fidelizacion_socios DROP CONSTRAINT IF EXISTS fidelizacion_socios_run_fmt;
ALTER TABLE fidelizacion_socios DROP CONSTRAINT IF EXISTS fidelizacion_socios_telefono_fmt;

ALTER TABLE fidelizacion_socios
    DROP COLUMN IF EXISTS telefono_e164,
    DROP COLUMN IF EXISTS run_normalizado,
    DROP COLUMN IF EXISTS email,
    DROP COLUMN IF EXISTS codigo_socio,
    DROP COLUMN IF EXISTS consentimiento_whatsapp,
    DROP COLUMN IF EXISTS consentimiento_whatsapp_en,
    DROP COLUMN IF EXISTS notas_preferencias;

-- Restaura NOT NULL en mesa_id solo si no quedan eventos sin mesa.
DELETE FROM mesa_sesion_eventos WHERE mesa_id IS NULL;
ALTER TABLE mesa_sesion_eventos
    ALTER COLUMN mesa_id SET NOT NULL;

-- No se revierten renombres legado_club_* (preservación de datos).

DELETE FROM schema_migrations WHERE version = '0152_clientes_y_fidelizacion_integral';
