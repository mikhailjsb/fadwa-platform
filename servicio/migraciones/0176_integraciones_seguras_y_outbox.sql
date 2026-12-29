-- Integraciones externas seguras y cola transaccional (outbox).
-- Idempotente: CREATE TABLE IF NOT EXISTS / CREATE INDEX IF NOT EXISTS.
-- empresa_id es TEXT como el resto del esquema (empresas.id).
-- Credenciales solo cifradas; la API expone huella/máscara, nunca el secreto.

CREATE TABLE IF NOT EXISTS integraciones_config (
    id BIGSERIAL PRIMARY KEY,
    empresa_id TEXT NOT NULL REFERENCES empresas(id) ON DELETE CASCADE,
    proveedor TEXT NOT NULL CHECK (proveedor IN (
        'getnet', 'sii_dte', 'nubox', 'google_oauth', 'eventos_web'
    )),
    modo TEXT NOT NULL DEFAULT 'simulado' CHECK (modo IN ('simulado', 'sandbox', 'produccion')),
    endpoint_url TEXT,
    credenciales_cifradas TEXT,
    credenciales_huella TEXT,
    activo BOOLEAN NOT NULL DEFAULT FALSE,
    circuito_estado TEXT NOT NULL DEFAULT 'cerrado'
        CHECK (circuito_estado IN ('cerrado', 'abierto', 'semi_abierto')),
    fallos_consecutivos INT NOT NULL DEFAULT 0,
    circuito_abierto_hasta TIMESTAMPTZ,
    ultimo_check_en TIMESTAMPTZ,
    ultimo_check_ok BOOLEAN,
    ultimo_error TEXT,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (empresa_id, proveedor)
);

CREATE INDEX IF NOT EXISTS integraciones_config_empresa_idx
    ON integraciones_config (empresa_id);

CREATE TABLE IF NOT EXISTS integraciones_outbox (
    id BIGSERIAL PRIMARY KEY,
    empresa_id TEXT NOT NULL REFERENCES empresas(id) ON DELETE CASCADE,
    proveedor TEXT NOT NULL,
    tipo_evento TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    respuesta JSONB,
    estado TEXT NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'en_proceso', 'completado', 'fallo_permanente')),
    intentos INT NOT NULL DEFAULT 0,
    max_intentos INT NOT NULL DEFAULT 5,
    proximo_intento_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ultimo_error TEXT,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completado_en TIMESTAMPTZ,
    UNIQUE (empresa_id, proveedor, idempotency_key)
);

CREATE INDEX IF NOT EXISTS integraciones_outbox_poll_idx
    ON integraciones_outbox (estado, proximo_intento_en);

CREATE INDEX IF NOT EXISTS integraciones_outbox_empresa_idx
    ON integraciones_outbox (empresa_id, creado_en DESC);

CREATE TABLE IF NOT EXISTS integraciones_webhooks_log (
    id BIGSERIAL PRIMARY KEY,
    empresa_id TEXT,
    proveedor TEXT NOT NULL,
    nonce TEXT NOT NULL,
    firma_valida BOOLEAN NOT NULL,
    ip_origen TEXT,
    payload_hash TEXT NOT NULL,
    estado_http INT NOT NULL,
    recibido_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (proveedor, nonce)
);

CREATE INDEX IF NOT EXISTS integraciones_webhooks_log_recibido_idx
    ON integraciones_webhooks_log (recibido_en DESC);
