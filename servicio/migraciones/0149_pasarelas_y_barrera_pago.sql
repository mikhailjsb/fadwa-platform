-- Pasarelas de pago seguras (#222) y barrera pago→QR / teléfono / aviso listo (#221).
-- Idempotente y no destructiva: CREATE IF NOT EXISTS / ADD COLUMN IF NOT EXISTS.
-- Los secretos de pasarela se guardan cifrados; la API solo expone estado + últimos 4.

-- Política de cobro online por empresa (alimenta la barrera pago-primero).
CREATE TABLE IF NOT EXISTS pasarelas_politica (
    empresa_id TEXT PRIMARY KEY REFERENCES empresas(id),
    pago_online_obligatorio BOOLEAN NOT NULL DEFAULT true,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_por TEXT
);

-- Configuración por proveedor chileno. Secretos cifrados; nunca en claro.
CREATE TABLE IF NOT EXISTS pasarelas_pago (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    proveedor TEXT NOT NULL CHECK (proveedor IN ('getnet', 'webpay', 'mercadopago', 'khipu', 'flow')),
    activa BOOLEAN NOT NULL DEFAULT false,
    entorno TEXT NOT NULL DEFAULT 'sandbox' CHECK (entorno IN ('sandbox', 'produccion')),
    prioridad INTEGER NOT NULL DEFAULT 100 CHECK (prioridad >= 1 AND prioridad <= 999),
    comercio_id TEXT,
    -- Fragmentos enmascarados (últimos 4) para la UI; el material secreto vive en secreto_cifrado.
    api_key_ultimos4 TEXT CHECK (api_key_ultimos4 IS NULL OR api_key_ultimos4 ~ '^[0-9A-Za-z]{4}$'),
    secret_ultimos4 TEXT CHECK (secret_ultimos4 IS NULL OR secret_ultimos4 ~ '^[0-9A-Za-z]{4}$'),
    secreto_cifrado BYTEA,
    tiene_credenciales BOOLEAN NOT NULL DEFAULT false,
    webhook_url_path TEXT,
    ultimo_webhook_en TIMESTAMPTZ,
    ultimo_webhook_ok BOOLEAN,
    ultimo_webhook_detalle TEXT,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_por TEXT,
    PRIMARY KEY (empresa_id, proveedor)
);

CREATE TABLE IF NOT EXISTS pasarelas_auditoria (
    id BIGSERIAL PRIMARY KEY,
    empresa_id TEXT NOT NULL,
    proveedor TEXT NOT NULL,
    actor_id TEXT,
    accion TEXT NOT NULL,
    detalle JSONB NOT NULL DEFAULT '{}'::jsonb,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS pasarelas_auditoria_empresa_idx
    ON pasarelas_auditoria (empresa_id, creado_en DESC);

-- Contacto y estado de pago del pedido web (mutable; pedidos_publicos sigue siendo solo inserción).
CREATE TABLE IF NOT EXISTS pedidos_web_contacto (
    empresa_id TEXT NOT NULL,
    cuenta_id TEXT NOT NULL,
    token TEXT NOT NULL,
    telefono_e164 TEXT NOT NULL CHECK (telefono_e164 ~ '^\+569[0-9]{8}$'),
    pago_confirmado BOOLEAN NOT NULL DEFAULT false,
    pago_confirmado_en TIMESTAMPTZ,
    comanda_liberada BOOLEAN NOT NULL DEFAULT false,
    liberado_en TIMESTAMPTZ,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, cuenta_id),
    UNIQUE (empresa_id, token),
    FOREIGN KEY (empresa_id, cuenta_id) REFERENCES cuentas(empresa_id, id)
);
CREATE INDEX IF NOT EXISTS pedidos_web_contacto_telefono_idx
    ON pedidos_web_contacto (empresa_id, telefono_e164);
CREATE INDEX IF NOT EXISTS pedidos_web_contacto_pendientes_idx
    ON pedidos_web_contacto (empresa_id, pago_confirmado) WHERE pago_confirmado = false;

-- Cola de aviso al cliente cuando el pedido pasa a «listo».
CREATE TABLE IF NOT EXISTS avisos_pedido_cliente (
    empresa_id TEXT NOT NULL,
    id TEXT NOT NULL,
    cuenta_id TEXT NOT NULL,
    canal TEXT NOT NULL DEFAULT 'whatsapp_manual'
        CHECK (canal IN ('whatsapp_manual', 'whatsapp', 'sms')),
    telefono_e164 TEXT NOT NULL CHECK (telefono_e164 ~ '^\+569[0-9]{8}$'),
    estado TEXT NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'enviado', 'manual')),
    mensaje TEXT NOT NULL,
    codigo_retiro TEXT,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    enviado_en TIMESTAMPTZ,
    PRIMARY KEY (empresa_id, id)
);
CREATE INDEX IF NOT EXISTS avisos_pedido_cliente_cuenta_idx
    ON avisos_pedido_cliente (empresa_id, cuenta_id, creado_en DESC);
