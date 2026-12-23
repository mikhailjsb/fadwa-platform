-- Identidad Club Fadwa + lotes FIFO + vínculos no destructivos.
-- CANÓNICO: fidelizacion_socios (nunca tablas sin prefijo: clientes/recompensas/cupones/compras/canjes).
-- Idempotente y no destructiva. Cero DROP de datos legados.
-- Reversión: servicio/migraciones/reversiones/0152_clientes_y_fidelizacion_integral.sql
--
-- Absorbe: fadwa-fidelizacion-main (RUN, lotes FIFO 12m, canje $5/pt mín. 200, WhatsApp)
--          Club legado cafe/sistema_puntos (niveles, catálogo en fidelizacion_reglas)
-- Garantía Railway: si existen tablas del Club en la misma DB, se renombran a legado_club_*.

-- ---------------------------------------------------------------------------
-- 0) Renombre defensivo de residuos del Club legado (nunca DROP).
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    t TEXT;
BEGIN
    -- Tablas del Club (sin empresa_id / SERIAL) que colisionan por nombre.
    FOREACH t IN ARRAY ARRAY['clientes', 'recompensas', 'cupones', 'compras', 'canjes',
                             'historial_niveles', 'programa_reglas', 'movimientos_puntos',
                             'codigos_descuento']
    LOOP
        IF to_regclass('public.' || t) IS NOT NULL
           AND to_regclass('public.legado_club_' || t) IS NULL THEN
            -- Solo renombra si NO es un objeto ya namespaced de platform.
            -- Criterio: ausencia de columna empresa_id → esquema Club / MySQL-port.
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = t AND column_name = 'empresa_id'
            ) THEN
                EXECUTE format('ALTER TABLE public.%I RENAME TO %I', t, 'legado_club_' || t);
            END IF;
        END IF;
    END LOOP;

    -- Si quedó una tabla `clientes` CON empresa_id (borrador previo de esta rama),
    -- se preserva como legado_club_clientes_platform (nunca DROP) tras migrar datos abajo.
    IF to_regclass('public.clientes') IS NOT NULL
       AND to_regclass('public.legado_club_clientes_platform') IS NULL
       AND EXISTS (
           SELECT 1 FROM information_schema.columns
           WHERE table_schema = 'public' AND table_name = 'clientes' AND column_name = 'empresa_id'
       ) THEN
        -- Se renombra al final del backfill (sección 5).
        NULL;
    END IF;
END $$;

-- Eventos de cliente también en cuentas sin mesa (mostrador / web).
ALTER TABLE mesa_sesion_eventos
    ALTER COLUMN mesa_id DROP NOT NULL;

-- ---------------------------------------------------------------------------
-- 1) Extender fidelizacion_socios como entidad canónica de cliente/socio.
-- ---------------------------------------------------------------------------
ALTER TABLE fidelizacion_socios
    ADD COLUMN IF NOT EXISTS telefono_e164 TEXT,
    ADD COLUMN IF NOT EXISTS run_normalizado TEXT,
    ADD COLUMN IF NOT EXISTS email TEXT,
    ADD COLUMN IF NOT EXISTS codigo_socio TEXT,
    ADD COLUMN IF NOT EXISTS consentimiento_whatsapp BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS consentimiento_whatsapp_en TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS notas_preferencias TEXT;

-- Solo ADD / CHECK: no DROP COLUMN (main nunca tuvo cliente_id en socios).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fidelizacion_socios_cliente_fk') THEN
        ALTER TABLE fidelizacion_socios DROP CONSTRAINT fidelizacion_socios_cliente_fk;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fidelizacion_socios_telefono_fmt'
    ) THEN
        ALTER TABLE fidelizacion_socios
            ADD CONSTRAINT fidelizacion_socios_telefono_fmt CHECK (
                telefono_e164 IS NULL OR telefono_e164 ~ '^\+569[0-9]{8}$'
            );
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fidelizacion_socios_run_fmt'
    ) THEN
        ALTER TABLE fidelizacion_socios
            ADD CONSTRAINT fidelizacion_socios_run_fmt CHECK (
                run_normalizado IS NULL OR run_normalizado ~ '^[0-9]{6,8}-[0-9K]$'
            );
    END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS fidelizacion_socios_telefono_unico
    ON fidelizacion_socios (empresa_id, telefono_e164)
    WHERE telefono_e164 IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS fidelizacion_socios_run_unico
    ON fidelizacion_socios (empresa_id, run_normalizado)
    WHERE run_normalizado IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS fidelizacion_socios_email_unico
    ON fidelizacion_socios (empresa_id, lower(email))
    WHERE email IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS fidelizacion_socios_codigo_unico
    ON fidelizacion_socios (empresa_id, codigo_socio)
    WHERE codigo_socio IS NOT NULL;

CREATE INDEX IF NOT EXISTS fidelizacion_socios_nombre_idx
    ON fidelizacion_socios (empresa_id, lower(nombre));

-- ---------------------------------------------------------------------------
-- 2) Vínculos no destructivos hacia el socio canónico.
-- ---------------------------------------------------------------------------
ALTER TABLE cuentas
    ADD COLUMN IF NOT EXISTS descuento_fidelizacion_clp INTEGER NOT NULL DEFAULT 0
        CHECK (descuento_fidelizacion_clp >= 0);

-- Solo vínculos nuevos: no DROP de columnas que main nunca tuvo.
ALTER TABLE clientes_credito
    ADD COLUMN IF NOT EXISTS socio_id TEXT;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'clientes_credito_unificado_fk'
    ) THEN
        ALTER TABLE clientes_credito DROP CONSTRAINT clientes_credito_unificado_fk;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'clientes_credito_socio_fk'
    ) THEN
        ALTER TABLE clientes_credito
            ADD CONSTRAINT clientes_credito_socio_fk
            FOREIGN KEY (empresa_id, socio_id)
            REFERENCES fidelizacion_socios(empresa_id, id);
    END IF;
END $$;

ALTER TABLE pedidos_web_contacto
    ADD COLUMN IF NOT EXISTS socio_id TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'pedidos_web_contacto_socio_fk'
    ) THEN
        ALTER TABLE pedidos_web_contacto
            ADD CONSTRAINT pedidos_web_contacto_socio_fk
            FOREIGN KEY (empresa_id, socio_id)
            REFERENCES fidelizacion_socios(empresa_id, id);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS pedidos_web_contacto_socio_idx
    ON pedidos_web_contacto (empresa_id, socio_id)
    WHERE socio_id IS NOT NULL;

-- Reversas compensatorias: si canje+acumulación netean 0 bajo la misma referencia,
-- se insertan dos movimientos reversa no nulos (CHECK puntos <> 0).
DROP INDEX IF EXISTS fid_mov_ref_unica;
CREATE UNIQUE INDEX fid_mov_ref_unica ON fidelizacion_movimientos (empresa_id, tipo, referencia_venta)
    WHERE referencia_venta IS NOT NULL AND tipo <> 'reversa';

-- ---------------------------------------------------------------------------
-- 3) Lotes FIFO de puntos (vencimiento 12 meses) + consumo por canje.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fidelizacion_lotes_puntos (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    socio_id TEXT NOT NULL,
    puntos_iniciales INTEGER NOT NULL CHECK (puntos_iniciales > 0),
    puntos_disponibles INTEGER NOT NULL CHECK (puntos_disponibles >= 0),
    vence_en TIMESTAMPTZ NOT NULL,
    referencia_venta TEXT,
    movimiento_id TEXT,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, socio_id) REFERENCES fidelizacion_socios(empresa_id, id),
    CHECK (puntos_disponibles <= puntos_iniciales)
);

CREATE INDEX IF NOT EXISTS fidelizacion_lotes_fifo_idx
    ON fidelizacion_lotes_puntos (empresa_id, socio_id, vence_en ASC)
    WHERE puntos_disponibles > 0;

CREATE INDEX IF NOT EXISTS fidelizacion_lotes_ref_idx
    ON fidelizacion_lotes_puntos (empresa_id, referencia_venta)
    WHERE referencia_venta IS NOT NULL;

CREATE TABLE IF NOT EXISTS fidelizacion_consumo_lotes (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    lote_id TEXT NOT NULL,
    movimiento_id TEXT NOT NULL,
    puntos INTEGER NOT NULL CHECK (puntos > 0),
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, lote_id) REFERENCES fidelizacion_lotes_puntos(empresa_id, id),
    FOREIGN KEY (empresa_id, movimiento_id) REFERENCES fidelizacion_movimientos(empresa_id, id)
);

CREATE INDEX IF NOT EXISTS fidelizacion_consumo_mov_idx
    ON fidelizacion_consumo_lotes (empresa_id, movimiento_id);

CREATE INDEX IF NOT EXISTS fidelizacion_consumo_lote_idx
    ON fidelizacion_consumo_lotes (empresa_id, lote_id);

-- ---------------------------------------------------------------------------
-- 4) Auditoría de identidad (fusión de duplicados) y orígenes legados.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fidelizacion_identidad_eventos (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN (
        'alta', 'actualizacion', 'fusion', 'desvinculo', 'consentimiento_whatsapp',
        'vinculo_cuenta', 'codigo_socio'
    )),
    socio_id TEXT NOT NULL,
    socio_destino_id TEXT,
    actor TEXT,
    datos JSONB NOT NULL DEFAULT '{}'::jsonb,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, socio_id) REFERENCES fidelizacion_socios(empresa_id, id)
);

CREATE INDEX IF NOT EXISTS fidelizacion_identidad_socio_idx
    ON fidelizacion_identidad_eventos (empresa_id, socio_id, creado_en DESC);

CREATE TABLE IF NOT EXISTS fidelizacion_origenes_legados (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    origen TEXT NOT NULL CHECK (origen IN (
        'fadwa_fidelizacion_main', 'club_cafe', 'platform_clientes_tmp', 'manual'
    )),
    clave_externa TEXT NOT NULL,
    socio_id TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    importado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    UNIQUE (empresa_id, origen, clave_externa),
    FOREIGN KEY (empresa_id, socio_id) REFERENCES fidelizacion_socios(empresa_id, id)
);

-- ---------------------------------------------------------------------------
-- 5) Backfill desde socios existentes + limpieza del borrador `clientes`.
-- ---------------------------------------------------------------------------
-- Código socio (siempre único por md5 de empresa+id).
UPDATE fidelizacion_socios s
SET codigo_socio = COALESCE(s.codigo_socio, 'CF-' || upper(substr(md5(s.empresa_id || ':' || s.id), 1, 10))),
    actualizado_en = clock_timestamp()
WHERE s.codigo_socio IS NULL;

-- Teléfono/email desde identificador: solo al más antiguo por empresa y solo si no choca.
UPDATE fidelizacion_socios s
SET telefono_e164 = CASE
        WHEN regexp_replace(lower(coalesce(s.identificador, '')), '\D', '', 'g') ~ '^569[0-9]{8}$'
            THEN '+' || regexp_replace(lower(s.identificador), '\D', '', 'g')
        WHEN regexp_replace(lower(coalesce(s.identificador, '')), '\D', '', 'g') ~ '^9[0-9]{8}$'
            THEN '+56' || regexp_replace(lower(s.identificador), '\D', '', 'g')
        ELSE s.telefono_e164
    END,
    actualizado_en = clock_timestamp()
WHERE s.telefono_e164 IS NULL
  AND (
      regexp_replace(lower(coalesce(s.identificador, '')), '\D', '', 'g') ~ '^569[0-9]{8}$'
      OR regexp_replace(lower(coalesce(s.identificador, '')), '\D', '', 'g') ~ '^9[0-9]{8}$'
  )
  AND NOT EXISTS (
      SELECT 1 FROM fidelizacion_socios o
      WHERE o.empresa_id = s.empresa_id
        AND o.id <> s.id
        AND o.telefono_e164 = CASE
            WHEN regexp_replace(lower(coalesce(s.identificador, '')), '\D', '', 'g') ~ '^569[0-9]{8}$'
                THEN '+' || regexp_replace(lower(s.identificador), '\D', '', 'g')
            ELSE '+56' || regexp_replace(lower(s.identificador), '\D', '', 'g')
        END
  )
  AND s.id = (
      SELECT x.id FROM fidelizacion_socios x
      WHERE x.empresa_id = s.empresa_id
        AND CASE
            WHEN regexp_replace(lower(coalesce(x.identificador, '')), '\D', '', 'g') ~ '^569[0-9]{8}$'
                THEN '+' || regexp_replace(lower(x.identificador), '\D', '', 'g')
            WHEN regexp_replace(lower(coalesce(x.identificador, '')), '\D', '', 'g') ~ '^9[0-9]{8}$'
                THEN '+56' || regexp_replace(lower(x.identificador), '\D', '', 'g')
            ELSE NULL
        END = CASE
            WHEN regexp_replace(lower(coalesce(s.identificador, '')), '\D', '', 'g') ~ '^569[0-9]{8}$'
                THEN '+' || regexp_replace(lower(s.identificador), '\D', '', 'g')
            ELSE '+56' || regexp_replace(lower(s.identificador), '\D', '', 'g')
        END
      ORDER BY x.creado_en ASC NULLS LAST, x.id ASC
      LIMIT 1
  );

UPDATE fidelizacion_socios s
SET email = lower(s.identificador),
    actualizado_en = clock_timestamp()
WHERE s.email IS NULL
  AND position('@' in coalesce(s.identificador, '')) > 0
  AND NOT EXISTS (
      SELECT 1 FROM fidelizacion_socios o
      WHERE o.empresa_id = s.empresa_id
        AND o.id <> s.id
        AND lower(coalesce(o.email, '')) = lower(s.identificador)
  )
  AND s.id = (
      SELECT x.id FROM fidelizacion_socios x
      WHERE x.empresa_id = s.empresa_id
        AND lower(coalesce(x.identificador, '')) = lower(s.identificador)
        AND position('@' in coalesce(x.identificador, '')) > 0
      ORDER BY x.creado_en ASC NULLS LAST, x.id ASC
      LIMIT 1
  );

-- Migrar filas del borrador `clientes` (empresa_id) hacia socios, luego renombrar.
DO $$
DECLARE
    r RECORD;
    sid TEXT;
    e164 TEXT;
    digitos TEXT;
BEGIN
    IF to_regclass('public.clientes') IS NULL THEN
        RETURN;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'clientes' AND column_name = 'empresa_id'
    ) THEN
        RETURN;
    END IF;

    FOR r IN SELECT * FROM clientes LOOP
        e164 := r.telefono_e164;
        sid := NULL;
        IF e164 IS NOT NULL THEN
            SELECT id INTO sid FROM fidelizacion_socios
            WHERE empresa_id = r.empresa_id AND telefono_e164 = e164 LIMIT 1;
            IF sid IS NULL THEN
                SELECT id INTO sid FROM fidelizacion_socios
                WHERE empresa_id = r.empresa_id AND identificador = lower(e164) LIMIT 1;
            END IF;
        END IF;
        IF sid IS NULL AND r.correo IS NOT NULL THEN
            SELECT id INTO sid FROM fidelizacion_socios
            WHERE empresa_id = r.empresa_id AND lower(coalesce(email, identificador)) = lower(r.correo)
            LIMIT 1;
        END IF;
        IF sid IS NULL THEN
            sid := 'SOC-' || substr(replace(gen_random_uuid()::text, '-', ''), 1, 16);
            INSERT INTO fidelizacion_socios (
                empresa_id, id, identificador, nombre, telefono_e164, email,
                notas_preferencias, codigo_socio
            ) VALUES (
                r.empresa_id, sid,
                lower(coalesce(e164, r.correo, r.id)),
                coalesce(nullif(trim(r.nombre), ''), 'Cliente Club'),
                e164, nullif(lower(trim(coalesce(r.correo, ''))), ''),
                r.notas_preferencias,
                'CF-' || upper(substr(md5(r.empresa_id || ':' || sid), 1, 10))
            )
            ON CONFLICT DO NOTHING;
        ELSE
            UPDATE fidelizacion_socios SET
                nombre = coalesce(nullif(trim(r.nombre), ''), nombre),
                telefono_e164 = coalesce(telefono_e164, e164),
                email = coalesce(email, nullif(lower(trim(coalesce(r.correo, ''))), '')),
                notas_preferencias = coalesce(notas_preferencias, r.notas_preferencias),
                actualizado_en = clock_timestamp()
            WHERE empresa_id = r.empresa_id AND id = sid;
        END IF;

        INSERT INTO fidelizacion_origenes_legados (empresa_id, id, origen, clave_externa, socio_id, payload)
        VALUES (
            r.empresa_id,
            'OLG-' || substr(replace(gen_random_uuid()::text, '-', ''), 1, 16),
            'platform_clientes_tmp',
            r.id,
            sid,
            jsonb_build_object('nombre', r.nombre, 'telefono_e164', r.telefono_e164, 'correo', r.correo)
        )
        ON CONFLICT (empresa_id, origen, clave_externa) DO NOTHING;

        -- Reasignar cuentas que apuntaban a cliente_unificado_id (ya dropeada) vía origen.
        UPDATE cuentas SET socio_fidelizacion_id = coalesce(socio_fidelizacion_id, sid)
        WHERE empresa_id = r.empresa_id AND socio_fidelizacion_id IS NULL
          AND id IN (
              SELECT cuenta_id FROM mesa_sesion_eventos
              WHERE empresa_id = r.empresa_id AND tipo = 'cliente' AND valor = sid
          );
    END LOOP;

    IF to_regclass('public.legado_club_clientes_platform') IS NULL THEN
        ALTER TABLE clientes RENAME TO legado_club_clientes_platform;
    END IF;
END $$;
