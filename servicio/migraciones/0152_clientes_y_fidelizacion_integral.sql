-- Identificación unificada de clientes + vínculos no destructivos a Club Fadwa,
-- crédito empresas y cuentas. Idempotente y no destructiva.
-- Reversión: servicio/migraciones/reversiones/0152_clientes_y_fidelizacion_integral.sql

-- Eventos de cliente también en cuentas sin mesa (mostrador / web).
ALTER TABLE mesa_sesion_eventos
    ALTER COLUMN mesa_id DROP NOT NULL;

CREATE TABLE IF NOT EXISTS clientes (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    nombre TEXT NOT NULL,
    telefono_e164 TEXT,
    correo TEXT,
    rut TEXT,
    notas_preferencias TEXT,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    CONSTRAINT clientes_telefono_e164_fmt CHECK (
        telefono_e164 IS NULL OR telefono_e164 ~ '^\+569[0-9]{8}$'
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS clientes_telefono_unico
    ON clientes (empresa_id, telefono_e164)
    WHERE telefono_e164 IS NOT NULL;

CREATE INDEX IF NOT EXISTS clientes_nombre_idx
    ON clientes (empresa_id, lower(nombre));

CREATE INDEX IF NOT EXISTS clientes_correo_idx
    ON clientes (empresa_id, lower(correo))
    WHERE correo IS NOT NULL;

CREATE INDEX IF NOT EXISTS clientes_rut_idx
    ON clientes (empresa_id, lower(rut))
    WHERE rut IS NOT NULL;

-- Club Fadwa → ficha unificada (nullable, retrocompatible).
ALTER TABLE fidelizacion_socios
    ADD COLUMN IF NOT EXISTS cliente_id TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fidelizacion_socios_cliente_fk'
    ) THEN
        ALTER TABLE fidelizacion_socios
            ADD CONSTRAINT fidelizacion_socios_cliente_fk
            FOREIGN KEY (empresa_id, cliente_id)
            REFERENCES clientes(empresa_id, id);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS fidelizacion_socios_cliente_idx
    ON fidelizacion_socios (empresa_id, cliente_id)
    WHERE cliente_id IS NOT NULL;

-- Cuenta operativa → ficha unificada (convive con socio_fidelizacion_id y cliente_id crédito).
ALTER TABLE cuentas
    ADD COLUMN IF NOT EXISTS cliente_unificado_id TEXT,
    ADD COLUMN IF NOT EXISTS descuento_fidelizacion_clp INTEGER NOT NULL DEFAULT 0
        CHECK (descuento_fidelizacion_clp >= 0);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'cuentas_cliente_unificado_fk'
    ) THEN
        ALTER TABLE cuentas
            ADD CONSTRAINT cuentas_cliente_unificado_fk
            FOREIGN KEY (empresa_id, cliente_unificado_id)
            REFERENCES clientes(empresa_id, id);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS cuentas_cliente_unificado_idx
    ON cuentas (empresa_id, cliente_unificado_id)
    WHERE cliente_unificado_id IS NOT NULL;

-- Crédito empresas → ficha unificada opcional (por RUT coincidente).
ALTER TABLE clientes_credito
    ADD COLUMN IF NOT EXISTS cliente_unificado_id TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'clientes_credito_unificado_fk'
    ) THEN
        ALTER TABLE clientes_credito
            ADD CONSTRAINT clientes_credito_unificado_fk
            FOREIGN KEY (empresa_id, cliente_unificado_id)
            REFERENCES clientes(empresa_id, id);
    END IF;
END $$;

-- Backfill: socios cuyo identificador es celular chileno válido → ficha clientes.
-- Idempotente: no duplica por teléfono ni reescribe cliente_id ya asignado.
DO $$
DECLARE
    r RECORD;
    nuevo_id TEXT;
    digitos TEXT;
    e164 TEXT;
BEGIN
    FOR r IN
        SELECT empresa_id, id, identificador, nombre
        FROM fidelizacion_socios
        WHERE cliente_id IS NULL
    LOOP
        digitos := regexp_replace(lower(coalesce(r.identificador, '')), '\D', '', 'g');
        e164 := NULL;
        IF digitos ~ '^569[0-9]{8}$' THEN
            e164 := '+' || digitos;
        ELSIF digitos ~ '^9[0-9]{8}$' THEN
            e164 := '+56' || digitos;
        ELSIF digitos ~ '^56[0-9]{9}$' AND substring(digitos from 3 for 1) = '9' THEN
            e164 := '+' || digitos;
        END IF;
        IF e164 IS NULL OR e164 !~ '^\+569[0-9]{8}$' THEN
            CONTINUE;
        END IF;

        SELECT id INTO nuevo_id
        FROM clientes
        WHERE empresa_id = r.empresa_id AND telefono_e164 = e164
        LIMIT 1;

        IF nuevo_id IS NULL THEN
            nuevo_id := 'CLI-' || substr(replace(gen_random_uuid()::text, '-', ''), 1, 16);
            BEGIN
                INSERT INTO clientes (empresa_id, id, nombre, telefono_e164)
                VALUES (r.empresa_id, nuevo_id, COALESCE(NULLIF(trim(r.nombre), ''), 'Cliente Club'), e164);
            EXCEPTION WHEN unique_violation THEN
                SELECT id INTO nuevo_id
                FROM clientes
                WHERE empresa_id = r.empresa_id AND telefono_e164 = e164
                LIMIT 1;
            END;
        END IF;

        IF nuevo_id IS NOT NULL THEN
            UPDATE fidelizacion_socios
            SET cliente_id = nuevo_id, actualizado_en = clock_timestamp()
            WHERE empresa_id = r.empresa_id AND id = r.id AND cliente_id IS NULL;
        END IF;
    END LOOP;
END $$;

-- Backfill: cuentas con socio Club → cliente_unificado_id del socio.
UPDATE cuentas c
SET cliente_unificado_id = s.cliente_id
FROM fidelizacion_socios s
WHERE c.empresa_id = s.empresa_id
  AND c.socio_fidelizacion_id = s.id
  AND c.cliente_unificado_id IS NULL
  AND s.cliente_id IS NOT NULL;

-- Backfill: crédito empresas con RUT coincidente → ficha unificada.
UPDATE clientes_credito cc
SET cliente_unificado_id = cl.id
FROM clientes cl
WHERE cc.empresa_id = cl.empresa_id
  AND cc.cliente_unificado_id IS NULL
  AND cl.rut IS NOT NULL
  AND lower(cl.rut) = lower(cc.rut);
