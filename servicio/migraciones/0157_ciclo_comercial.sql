-- Ciclo comercial cerrado: decisiones accionables + panel curado Chillán + canal de captura.
-- Idempotente y aditiva. No modifica 0156 ni anteriores.
-- Reversión: servicio/migraciones/reversiones/0157_ciclo_comercial.sql

-- 1) Decisiones comerciales (propuesta → aprobada → en ejecución → medida | descartada).
CREATE TABLE IF NOT EXISTS mi_decisiones_comerciales (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    sucursal_id TEXT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN (
        'ajuste_precio', 'combo_hora_valle', 'reactivacion_club', 'contraoferta_promo'
    )),
    estado TEXT NOT NULL DEFAULT 'propuesta' CHECK (estado IN (
        'propuesta', 'aprobada', 'en_ejecucion', 'medida', 'descartada'
    )),
    prioridad SMALLINT NOT NULL DEFAULT 2 CHECK (prioridad BETWEEN 1 AND 3),
    titulo TEXT NOT NULL,
    resumen TEXT NOT NULL,
    accion_sugerida TEXT NOT NULL,
    producto_id TEXT NULL,
    competidor_id TEXT NULL,
    franja_dia SMALLINT NULL CHECK (franja_dia IS NULL OR (franja_dia BETWEEN 0 AND 6)),
    franja_hora SMALLINT NULL CHECK (franja_hora IS NULL OR (franja_hora BETWEEN 0 AND 23)),
    socios_objetivo_count INTEGER NOT NULL DEFAULT 0 CHECK (socios_objetivo_count >= 0),
    impacto_mensual_estimado_clp BIGINT NULL,
    base_calculo TEXT NOT NULL CHECK (base_calculo IN ('pos_real', 'estimado_sin_pos')),
    evidencia JSONB NOT NULL DEFAULT '{}'::jsonb,
    baseline JSONB NOT NULL DEFAULT '{}'::jsonb,
    resultado_real JSONB NULL,
    dedup_clave TEXT NOT NULL,
    creada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    aprobada_en TIMESTAMPTZ NULL,
    aprobada_por TEXT NULL,
    iniciada_en TIMESTAMPTZ NULL,
    medida_en TIMESTAMPTZ NULL,
    descartada_motivo TEXT NULL,
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, competidor_id) REFERENCES mi_competidores(empresa_id, id),
    FOREIGN KEY (empresa_id, producto_id) REFERENCES productos_venta(empresa_id, id)
);

CREATE UNIQUE INDEX IF NOT EXISTS mi_decisiones_dedup_abiertas
    ON mi_decisiones_comerciales (empresa_id, dedup_clave)
    WHERE estado IN ('propuesta', 'aprobada', 'en_ejecucion');

CREATE INDEX IF NOT EXISTS mi_decisiones_estado_idx
    ON mi_decisiones_comerciales (empresa_id, estado, prioridad, creada_en DESC);

CREATE INDEX IF NOT EXISTS mi_decisiones_sucursal_idx
    ON mi_decisiones_comerciales (empresa_id, sucursal_id, estado)
    WHERE sucursal_id IS NOT NULL;

-- 2) Bitácora inmutable de transiciones.
CREATE TABLE IF NOT EXISTS mi_decision_eventos (
    empresa_id TEXT NOT NULL,
    id TEXT NOT NULL,
    decision_id TEXT NOT NULL,
    estado_anterior TEXT NOT NULL,
    estado_nuevo TEXT NOT NULL,
    actor_id TEXT NULL,
    nota TEXT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, decision_id) REFERENCES mi_decisiones_comerciales(empresa_id, id)
);

CREATE INDEX IF NOT EXISTS mi_decision_eventos_decision_idx
    ON mi_decision_eventos (empresa_id, decision_id, creado_en);

-- 3) Panel curado de Chillán: semillas idempotentes + vínculo a competidor.
CREATE TABLE IF NOT EXISTS mi_panel_chillan_semillas (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    clave TEXT NOT NULL,
    competidor_id TEXT NOT NULL,
    nombre TEXT NOT NULL,
    direccion TEXT NOT NULL DEFAULT '',
    cuenta_instagram TEXT NULL,
    url_publica TEXT NULL,
    rubro TEXT NOT NULL DEFAULT 'cafeteria',
    activo BOOLEAN NOT NULL DEFAULT true,
    sembrado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, clave),
    FOREIGN KEY (empresa_id, competidor_id) REFERENCES mi_competidores(empresa_id, id)
);

CREATE UNIQUE INDEX IF NOT EXISTS mi_panel_chillan_competidor_uidx
    ON mi_panel_chillan_semillas (empresa_id, competidor_id);

-- 4) Canal de captura en fuentes (foto, texto libre, CSV, web).
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'mi_fuentes' AND column_name = 'canal_captura'
    ) THEN
        ALTER TABLE mi_fuentes
            ADD COLUMN canal_captura TEXT
            CHECK (canal_captura IS NULL OR canal_captura IN (
                'foto_carta', 'texto_libre', 'web_publica', 'csv'
            ));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS mi_fuentes_canal_captura_idx
    ON mi_fuentes (empresa_id, canal_captura)
    WHERE canal_captura IS NOT NULL;
