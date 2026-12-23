-- Ciclo de mesa completo + parámetros de salón + vistas de ciencia de datos.
-- Idempotente y aditiva. Número 0155: otro PR paralelo usa 0154_radar_comercial.
-- Reversión: servicio/migraciones/reversiones/0155_salon_ciclo_analitica.sql

-- 1) Eventos de sesión: cuenta pedida, traslado, unión y liberación.
ALTER TABLE mesa_sesion_eventos DROP CONSTRAINT IF EXISTS mesa_sesion_eventos_tipo_check;
ALTER TABLE mesa_sesion_eventos ADD CONSTRAINT mesa_sesion_eventos_tipo_check
    CHECK (tipo IN (
        'apertura', 'cierre', 'estado', 'asignacion', 'comensales', 'cliente', 'limpieza',
        'cuenta_pedida', 'traslado', 'union_cuentas', 'liberacion'
    ));

-- 2) Columnas de ciclo / analítica en cuentas.
ALTER TABLE cuentas
    ADD COLUMN IF NOT EXISTS cuenta_pedida_en TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS canal_servicio TEXT
        CHECK (canal_servicio IS NULL OR canal_servicio IN (
            'mesa', 'mostrador', 'llevar', 'web_retiro', 'web_mesa'
        )),
    ADD COLUMN IF NOT EXISTS motivo_visita TEXT,
    ADD COLUMN IF NOT EXISTS zona_snapshot TEXT,
    ADD COLUMN IF NOT EXISTS asientos_snapshot INTEGER
        CHECK (asientos_snapshot IS NULL OR (asientos_snapshot >= 1 AND asientos_snapshot <= 30)),
    ADD COLUMN IF NOT EXISTS mesa_origen_id TEXT,
    ADD COLUMN IF NOT EXISTS cuenta_unida_en_id TEXT;

-- Estado operativo admite «cuenta_pedida» (override manual del ciclo).
ALTER TABLE cuentas DROP CONSTRAINT IF EXISTS cuentas_estado_operativo_check;
ALTER TABLE cuentas ADD CONSTRAINT cuentas_estado_operativo_check
    CHECK (estado_operativo IS NULL OR estado_operativo IN (
        'esperando_atencion', 'en_preparacion', 'lista_retiro', 'servida', 'cuenta_pedida'
    ));

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'cuentas_mesa_origen_fk') THEN
        ALTER TABLE cuentas
            ADD CONSTRAINT cuentas_mesa_origen_fk
            FOREIGN KEY (empresa_id, sucursal_id, mesa_origen_id)
            REFERENCES mesas(empresa_id, sucursal_id, id);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'cuentas_cuenta_unida_fk') THEN
        ALTER TABLE cuentas
            ADD CONSTRAINT cuentas_cuenta_unida_fk
            FOREIGN KEY (empresa_id, cuenta_unida_en_id)
            REFERENCES cuentas(empresa_id, id);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS cuentas_canal_servicio_idx
    ON cuentas (empresa_id, sucursal_id, canal_servicio)
    WHERE canal_servicio IS NOT NULL;

CREATE INDEX IF NOT EXISTS cuentas_zona_snapshot_idx
    ON cuentas (empresa_id, sucursal_id, zona_snapshot)
    WHERE zona_snapshot IS NOT NULL;

-- Una sola cuenta abierta por mesa (si hay duplicados históricos, conserva la más antigua).
WITH dup AS (
    SELECT empresa_id, sucursal_id, mesa_id, id,
           row_number() OVER (
               PARTITION BY empresa_id, sucursal_id, mesa_id
               ORDER BY abierta_en ASC, id ASC
           ) AS rn
    FROM cuentas
    WHERE estado = 'abierta' AND mesa_id IS NOT NULL
)
UPDATE cuentas c
SET mesa_id = NULL,
    version = version + 1
FROM dup d
WHERE c.empresa_id = d.empresa_id
  AND c.id = d.id
  AND d.rn > 1;

CREATE UNIQUE INDEX IF NOT EXISTS cuentas_una_abierta_por_mesa
    ON cuentas (empresa_id, sucursal_id, mesa_id)
    WHERE estado = 'abierta' AND mesa_id IS NOT NULL;

-- 3) Parámetros de salón por sucursal (horarios + umbrales SLA).
CREATE TABLE IF NOT EXISTS salon_parametros (
    empresa_id TEXT NOT NULL,
    sucursal_id TEXT NOT NULL,
    -- Por día de semana (0=lun … 6=dom): { "apertura": "08:00", "cierre": "22:00", "cerrado": false }
    horarios JSONB NOT NULL DEFAULT '[
        {"apertura":"08:00","cierre":"22:00","cerrado":false},
        {"apertura":"08:00","cierre":"22:00","cerrado":false},
        {"apertura":"08:00","cierre":"22:00","cerrado":false},
        {"apertura":"08:00","cierre":"22:00","cerrado":false},
        {"apertura":"08:00","cierre":"22:00","cerrado":false},
        {"apertura":"09:00","cierre":"22:00","cerrado":false},
        {"apertura":"09:00","cierre":"21:00","cerrado":false}
    ]'::jsonb,
    permanencia_ambar_min INTEGER NOT NULL DEFAULT 45
        CHECK (permanencia_ambar_min >= 5 AND permanencia_ambar_min <= 240),
    permanencia_alerta_min INTEGER NOT NULL DEFAULT 75
        CHECK (permanencia_alerta_min >= 10 AND permanencia_alerta_min <= 480),
    espera_sin_pedido_min INTEGER NOT NULL DEFAULT 10
        CHECK (espera_sin_pedido_min >= 1 AND espera_sin_pedido_min <= 120),
    cocina_min INTEGER NOT NULL DEFAULT 15
        CHECK (cocina_min >= 1 AND cocina_min <= 180),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_por TEXT,
    PRIMARY KEY (empresa_id, sucursal_id),
    FOREIGN KEY (empresa_id, sucursal_id) REFERENCES sucursales(empresa_id, id),
    CHECK (permanencia_alerta_min >= permanencia_ambar_min)
);

-- 4) Vistas de ciencia de datos (una fila por visita / línea / evento).
CREATE OR REPLACE VIEW v_ds_visita_salon AS
SELECT
    c.empresa_id,
    c.sucursal_id,
    c.id AS cuenta_id,
    c.estado,
    c.modalidad,
    COALESCE(c.canal_servicio,
        CASE
            WHEN EXISTS (
                SELECT 1 FROM pedidos_web_contacto pw
                WHERE pw.empresa_id = c.empresa_id AND (
                    pw.cuenta_id = c.id
                    OR EXISTS (
                        SELECT 1 FROM cuentas origen
                        WHERE origen.empresa_id = c.empresa_id
                          AND origen.cuenta_unida_en_id = c.id
                          AND pw.cuenta_id = origen.id
                    )
                )
            ) AND COALESCE(c.mesa_id, c.mesa_origen_id) IS NOT NULL THEN 'web_mesa'
            WHEN EXISTS (
                SELECT 1 FROM pedidos_web_contacto pw
                WHERE pw.empresa_id = c.empresa_id AND (
                    pw.cuenta_id = c.id
                    OR EXISTS (
                        SELECT 1 FROM cuentas origen
                        WHERE origen.empresa_id = c.empresa_id
                          AND origen.cuenta_unida_en_id = c.id
                          AND pw.cuenta_id = origen.id
                    )
                )
            ) THEN 'web_retiro'
            WHEN c.mesa_id IS NOT NULL THEN 'mesa'
            ELSE 'mostrador'
        END
    ) AS canal_servicio,
    c.mesa_id,
    c.mesa_origen_id,
    c.cuenta_unida_en_id,
    c.zona_snapshot,
    c.asientos_snapshot,
    c.comensales,
    c.motivo_visita,
    c.atendido_por,
    u.nombre AS atendido_nombre,
    c.socio_fidelizacion_id AS socio_id,
    c.preferencias_cliente,
    c.abierta_en,
    (
        SELECT min(l.creado_en) FROM lineas_cuenta l
        WHERE l.empresa_id = c.empresa_id AND l.cuenta_id = c.id
    ) AS primer_pedido_en,
    (
        SELECT min(e.creado_en)
        FROM comanda_eventos e
        JOIN comandas co ON co.empresa_id = e.empresa_id AND co.id = e.comanda_id
        WHERE e.empresa_id = c.empresa_id AND co.cuenta_id = c.id AND e.evento = 'enviada'
    ) AS primera_comanda_en,
    (
        SELECT min(e.creado_en)
        FROM comanda_eventos e
        JOIN comandas co ON co.empresa_id = e.empresa_id AND co.id = e.comanda_id
        WHERE e.empresa_id = c.empresa_id AND co.cuenta_id = c.id AND e.evento = 'preparada'
    ) AS lista_en,
    (
        SELECT min(e.creado_en)
        FROM comanda_eventos e
        JOIN comandas co ON co.empresa_id = e.empresa_id AND co.id = e.comanda_id
        WHERE e.empresa_id = c.empresa_id AND co.cuenta_id = c.id AND e.evento = 'entregada'
    ) AS entregada_en,
    c.cuenta_pedida_en,
    c.liquidada_en,
    (
        SELECT min(ev.creado_en)
        FROM mesa_sesion_eventos ev
        WHERE ev.empresa_id = c.empresa_id AND ev.cuenta_id = c.id AND ev.tipo = 'liberacion'
    ) AS liberacion_en,
    c.total_clp,
    c.pagado_clp,
    COALESCE(c.descuento_fidelizacion_clp, 0) AS descuento_fidelizacion_clp,
    CASE
        WHEN c.abierta_en IS NOT NULL AND c.liquidada_en IS NOT NULL
        THEN EXTRACT(EPOCH FROM (c.liquidada_en - c.abierta_en)) / 60.0
        ELSE NULL
    END AS permanencia_hasta_liquidacion_min,
    CASE
        WHEN c.abierta_en IS NOT NULL AND (
            SELECT min(ev.creado_en)
            FROM mesa_sesion_eventos ev
            WHERE ev.empresa_id = c.empresa_id AND ev.cuenta_id = c.id AND ev.tipo = 'liberacion'
        ) IS NOT NULL
        THEN EXTRACT(EPOCH FROM ((
            SELECT min(ev.creado_en)
            FROM mesa_sesion_eventos ev
            WHERE ev.empresa_id = c.empresa_id AND ev.cuenta_id = c.id AND ev.tipo = 'liberacion'
        ) - c.abierta_en)) / 60.0
        ELSE NULL
    END AS permanencia_hasta_liberacion_min
FROM cuentas c
LEFT JOIN usuarios u ON u.id = c.atendido_por;

CREATE OR REPLACE VIEW v_ds_linea_venta AS
SELECT
    l.empresa_id,
    l.sucursal_id,
    l.cuenta_id,
    l.id AS linea_id,
    l.producto_id,
    l.producto_version,
    l.variante_id,
    l.precio_unitario_clp,
    l.cantidad,
    (l.precio_unitario_clp * l.cantidad) AS subtotal_clp,
    l.observacion,
    l.creado_en,
    l.creado_por,
    c.mesa_id,
    COALESCE(c.canal_servicio,
        CASE
            WHEN EXISTS (
                SELECT 1 FROM pedidos_web_contacto pw
                WHERE pw.empresa_id = c.empresa_id AND (
                    pw.cuenta_id = c.id
                    OR EXISTS (
                        SELECT 1 FROM cuentas origen
                        WHERE origen.empresa_id = c.empresa_id
                          AND origen.cuenta_unida_en_id = c.id
                          AND pw.cuenta_id = origen.id
                    )
                )
            ) AND COALESCE(c.mesa_id, c.mesa_origen_id) IS NOT NULL THEN 'web_mesa'
            WHEN EXISTS (
                SELECT 1 FROM pedidos_web_contacto pw
                WHERE pw.empresa_id = c.empresa_id AND (
                    pw.cuenta_id = c.id
                    OR EXISTS (
                        SELECT 1 FROM cuentas origen
                        WHERE origen.empresa_id = c.empresa_id
                          AND origen.cuenta_unida_en_id = c.id
                          AND pw.cuenta_id = origen.id
                    )
                )
            ) THEN 'web_retiro'
            WHEN c.mesa_id IS NOT NULL THEN 'mesa'
            ELSE 'mostrador'
        END
    ) AS canal_servicio,
    c.zona_snapshot,
    c.estado AS estado_cuenta,
    c.abierta_en,
    c.liquidada_en,
    c.socio_fidelizacion_id AS socio_id
FROM lineas_cuenta l
JOIN cuentas c ON c.empresa_id = l.empresa_id AND c.id = l.cuenta_id;

CREATE OR REPLACE VIEW v_ds_eventos_mesa AS
SELECT
    ev.id AS evento_id,
    ev.empresa_id,
    ev.sucursal_id,
    ev.mesa_id,
    ev.cuenta_id,
    ev.tipo,
    ev.valor,
    ev.valor_previo,
    ev.actor,
    ev.creado_en,
    c.canal_servicio,
    c.zona_snapshot,
    c.socio_fidelizacion_id AS socio_id
FROM mesa_sesion_eventos ev
LEFT JOIN cuentas c ON c.empresa_id = ev.empresa_id AND c.id = ev.cuenta_id;
