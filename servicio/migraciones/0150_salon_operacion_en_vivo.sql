-- Operación en vivo del salón (#223): responsable, comensales, Club, estado fino e historial.
-- Idempotente y no destructiva: ADD COLUMN IF NOT EXISTS / CREATE IF NOT EXISTS.
-- Reversión: servicio/migraciones/reversiones/0150_salon_operacion_en_vivo.sql

-- Sesión de mesa (cuenta abierta): quién atiende, comensales y vínculo Club Fadwa.
ALTER TABLE cuentas
    ADD COLUMN IF NOT EXISTS atendido_por TEXT REFERENCES usuarios(id),
    ADD COLUMN IF NOT EXISTS comensales INTEGER CHECK (comensales IS NULL OR (comensales >= 1 AND comensales <= 30)),
    ADD COLUMN IF NOT EXISTS socio_fidelizacion_id TEXT,
    ADD COLUMN IF NOT EXISTS preferencias_cliente TEXT,
    ADD COLUMN IF NOT EXISTS estado_operativo TEXT
        CHECK (estado_operativo IS NULL OR estado_operativo IN (
            'esperando_atencion', 'en_preparacion', 'lista_retiro', 'servida'
        ));

-- FK Club (nullable); no falla si la columna ya existía sin FK.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'cuentas_socio_fidelizacion_fk'
    ) THEN
        ALTER TABLE cuentas
            ADD CONSTRAINT cuentas_socio_fidelizacion_fk
            FOREIGN KEY (empresa_id, socio_fidelizacion_id)
            REFERENCES fidelizacion_socios(empresa_id, id);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS cuentas_atendido_por_idx
    ON cuentas (empresa_id, sucursal_id, atendido_por)
    WHERE atendido_por IS NOT NULL AND estado = 'abierta';

CREATE INDEX IF NOT EXISTS cuentas_socio_idx
    ON cuentas (empresa_id, socio_fidelizacion_id)
    WHERE socio_fidelizacion_id IS NOT NULL;

-- Mesa por limpiar tras liquidar (el estado fino «por_limpiar» vive aquí, sin cuenta abierta).
ALTER TABLE mesas
    ADD COLUMN IF NOT EXISTS por_limpiar BOOLEAN NOT NULL DEFAULT false;

-- Historial de cambios (estado, asignación, comensales, cliente) para métricas históricas.
CREATE TABLE IF NOT EXISTS mesa_sesion_eventos (
    id BIGSERIAL PRIMARY KEY,
    empresa_id TEXT NOT NULL,
    sucursal_id TEXT NOT NULL,
    mesa_id TEXT NOT NULL,
    cuenta_id TEXT,
    tipo TEXT NOT NULL CHECK (tipo IN (
        'apertura', 'cierre', 'estado', 'asignacion', 'comensales', 'cliente', 'limpieza'
    )),
    valor TEXT,
    valor_previo TEXT,
    actor TEXT,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (empresa_id, sucursal_id, mesa_id) REFERENCES mesas(empresa_id, sucursal_id, id)
);

CREATE INDEX IF NOT EXISTS mesa_sesion_eventos_mesa_idx
    ON mesa_sesion_eventos (empresa_id, sucursal_id, mesa_id, creado_en DESC);

CREATE INDEX IF NOT EXISTS mesa_sesion_eventos_cuenta_idx
    ON mesa_sesion_eventos (empresa_id, cuenta_id, creado_en)
    WHERE cuenta_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS mesa_sesion_eventos_tipo_idx
    ON mesa_sesion_eventos (empresa_id, sucursal_id, tipo, creado_en);
