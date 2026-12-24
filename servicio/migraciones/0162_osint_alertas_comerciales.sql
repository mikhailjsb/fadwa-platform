-- Señales y alertas OSINT de competencia (posts, comentarios, reseñas, promos, precios).
-- Idempotente y aditiva. Reversión: servicio/migraciones/reversiones/0162_osint_alertas_comerciales.sql

CREATE TABLE IF NOT EXISTS mi_osint_senales (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    competidor_id TEXT NOT NULL,
    tipo TEXT NOT NULL
        CHECK (tipo IN (
            'post', 'comentario', 'promocion', 'cambio_precio',
            'lanzamiento_carta', 'horario_evento', 'resena'
        )),
    canal TEXT NOT NULL DEFAULT 'manual'
        CHECK (canal IN (
            'manual', 'web_publica', 'rss', 'instagram', 'facebook',
            'google_maps', 'archivo', 'observacion'
        )),
    titulo TEXT NOT NULL DEFAULT '',
    texto TEXT NOT NULL DEFAULT '',
    enlace TEXT,
    publicado_en TIMESTAMPTZ,
    capturado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    sentimiento TEXT
        CHECK (sentimiento IS NULL OR sentimiento IN ('positivo', 'neutro', 'negativo')),
    severidad TEXT NOT NULL DEFAULT 'seguimiento'
        CHECK (severidad IN ('alta', 'seguimiento', 'oportunidad')),
    precios_detectados INTEGER[] NOT NULL DEFAULT '{}',
    descuentos_detectados TEXT[] NOT NULL DEFAULT '{}',
    hashtags TEXT[] NOT NULL DEFAULT '{}',
    productos_mencionados TEXT[] NOT NULL DEFAULT '{}',
    observacion_id TEXT,
    datos JSONB NOT NULL DEFAULT '{}',
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, competidor_id) REFERENCES mi_competidores(empresa_id, id),
    FOREIGN KEY (empresa_id, observacion_id) REFERENCES mi_observaciones(empresa_id, id)
);

CREATE INDEX IF NOT EXISTS mi_osint_senales_consulta
    ON mi_osint_senales (empresa_id, capturado_en DESC);
CREATE INDEX IF NOT EXISTS mi_osint_senales_competidor
    ON mi_osint_senales (empresa_id, competidor_id, capturado_en DESC);
CREATE INDEX IF NOT EXISTS mi_osint_senales_tipo_sev
    ON mi_osint_senales (empresa_id, tipo, severidad);

CREATE TABLE IF NOT EXISTS mi_osint_alertas (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    senal_id TEXT NOT NULL,
    competidor_id TEXT NOT NULL,
    tipo TEXT NOT NULL,
    severidad TEXT NOT NULL
        CHECK (severidad IN ('alta', 'seguimiento', 'oportunidad')),
    titulo TEXT NOT NULL,
    detalle TEXT NOT NULL DEFAULT '',
    sentimiento TEXT
        CHECK (sentimiento IS NULL OR sentimiento IN ('positivo', 'neutro', 'negativo')),
    estado TEXT NOT NULL DEFAULT 'nueva'
        CHECK (estado IN ('nueva', 'revisada', 'descartada')),
    datos JSONB NOT NULL DEFAULT '{}',
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    revisado_en TIMESTAMPTZ,
    revisado_por TEXT,
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, senal_id) REFERENCES mi_osint_senales(empresa_id, id),
    FOREIGN KEY (empresa_id, competidor_id) REFERENCES mi_competidores(empresa_id, id)
);

CREATE INDEX IF NOT EXISTS mi_osint_alertas_nuevas
    ON mi_osint_alertas (empresa_id, severidad, creado_en DESC)
    WHERE estado = 'nueva';
CREATE INDEX IF NOT EXISTS mi_osint_alertas_consulta
    ON mi_osint_alertas (empresa_id, creado_en DESC);
