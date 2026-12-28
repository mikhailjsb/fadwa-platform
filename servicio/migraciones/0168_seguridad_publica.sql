-- Observabilidad y protección del canal público: eventos, bloqueo de IP y tasa persistente.
-- Idempotente. Reversión: servicio/migraciones/reversiones/0168_seguridad_publica.sql

CREATE TABLE IF NOT EXISTS eventos_seguridad_publica (
    id BIGSERIAL PRIMARY KEY,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sucursal_id TEXT NULL,
    tipo TEXT NOT NULL,
    severidad TEXT NOT NULL DEFAULT 'media'
        CHECK (severidad IN ('baja', 'media', 'alta', 'critica')),
    ip TEXT NOT NULL,
    pais TEXT NULL,
    region TEXT NULL,
    ciudad TEXT NULL,
    ruta TEXT NULL,
    mesa_id TEXT NULL,
    mesa_etiqueta TEXT NULL,
    detalle TEXT NULL,
    puntaje INTEGER NOT NULL DEFAULT 1,
    bloqueado BOOLEAN NOT NULL DEFAULT FALSE,
    user_agent TEXT NULL
);

CREATE INDEX IF NOT EXISTS eventos_seguridad_publica_creado_idx
    ON eventos_seguridad_publica (creado_en DESC);

CREATE INDEX IF NOT EXISTS eventos_seguridad_publica_ip_creado_idx
    ON eventos_seguridad_publica (ip, creado_en DESC);

CREATE INDEX IF NOT EXISTS eventos_seguridad_publica_tipo_creado_idx
    ON eventos_seguridad_publica (tipo, creado_en DESC);

CREATE TABLE IF NOT EXISTS ips_bloqueadas_publico (
    id BIGSERIAL PRIMARY KEY,
    ip TEXT NOT NULL UNIQUE,
    motivo TEXT NOT NULL,
    bloqueada_hasta TIMESTAMPTZ NULL,
    creado_por TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    activa BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS limites_tasa_publico (
    clave TEXT NOT NULL,
    ventana_inicio BIGINT NOT NULL,
    conteo INTEGER NOT NULL DEFAULT 1,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (clave, ventana_inicio)
);

COMMENT ON TABLE eventos_seguridad_publica IS 'Eventos de abuso/protección del canal público (QR, PIN, tasa, origen, geo)';
COMMENT ON TABLE ips_bloqueadas_publico IS 'Lista de IPs bloqueadas para el canal público; bloqueada_hasta NULL = permanente';
COMMENT ON TABLE limites_tasa_publico IS 'Contadores de tasa persistentes por clave y bucket de época';
