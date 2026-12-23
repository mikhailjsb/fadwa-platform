-- Radar Comercial Fadwa — Fase 1: catálogo canónico, sinónimos, emparejamientos con carta,
-- historial inmutable de precios observados, perfil público del competidor y alertas comerciales.
-- Idempotente y aditiva. Reversión: servicio/migraciones/reversiones/0154_radar_comercial.sql

-- ---------------------------------------------------------------------------
-- Catálogo canónico de productos de mercado (por empresa).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mi_catalogo_canonico (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    nombre TEXT NOT NULL,
    categoria TEXT NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT true,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS mi_catalogo_canonico_nombre_uq
    ON mi_catalogo_canonico (empresa_id, lower(nombre));
CREATE INDEX IF NOT EXISTS mi_catalogo_canonico_categoria
    ON mi_catalogo_canonico (empresa_id, categoria) WHERE activo;

-- ---------------------------------------------------------------------------
-- Sinónimos editables → catálogo (Capuccino / Cappuccino / Capuchino).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mi_sinonimos (
    empresa_id TEXT NOT NULL,
    id TEXT NOT NULL,
    catalogo_id TEXT NOT NULL,
    texto TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, catalogo_id) REFERENCES mi_catalogo_canonico(empresa_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS mi_sinonimos_texto_uq
    ON mi_sinonimos (empresa_id, lower(texto));
CREATE INDEX IF NOT EXISTS mi_sinonimos_catalogo
    ON mi_sinonimos (empresa_id, catalogo_id);

-- ---------------------------------------------------------------------------
-- Emparejamientos explícitos catálogo ↔ productos_venta / producto_variantes.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mi_emparejamientos (
    empresa_id TEXT NOT NULL,
    id TEXT NOT NULL,
    catalogo_id TEXT NOT NULL,
    producto_id TEXT NOT NULL,
    variante_id TEXT,
    estado TEXT NOT NULL DEFAULT 'sugerido'
        CHECK (estado IN ('sugerido', 'confirmado', 'rechazado')),
    confianza NUMERIC(4,3) NOT NULL CHECK (confianza >= 0 AND confianza <= 1),
    origen TEXT NOT NULL CHECK (origen IN ('automatico', 'humano', 'csv')),
    confirmado_por TEXT,
    motivo TEXT NOT NULL DEFAULT '',
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, catalogo_id) REFERENCES mi_catalogo_canonico(empresa_id, id),
    FOREIGN KEY (empresa_id, producto_id) REFERENCES productos_venta(empresa_id, id)
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'mi_emparejamientos_variante_fk'
    ) THEN
        ALTER TABLE mi_emparejamientos
            ADD CONSTRAINT mi_emparejamientos_variante_fk
            FOREIGN KEY (empresa_id, producto_id, variante_id)
            REFERENCES producto_variantes(empresa_id, producto_id, id);
    END IF;
END $$;

-- Un producto (o variante) solo puede estar confirmado una vez por empresa.
CREATE UNIQUE INDEX IF NOT EXISTS mi_emparejamientos_producto_confirmado_uq
    ON mi_emparejamientos (empresa_id, producto_id, (COALESCE(variante_id, '')))
    WHERE estado = 'confirmado';
CREATE INDEX IF NOT EXISTS mi_emparejamientos_estado
    ON mi_emparejamientos (empresa_id, estado, catalogo_id);

-- ---------------------------------------------------------------------------
-- Historial inmutable: una fila por observación/recolección (no se pierde la
-- historia si el precio vuelve a un valor anterior).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mi_precios_observados (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    competidor_id TEXT NOT NULL,
    fuente_id TEXT NOT NULL,
    recoleccion_id TEXT NOT NULL,
    observacion_id TEXT,
    senal_id TEXT,
    catalogo_id TEXT,
    producto_nombre TEXT NOT NULL,
    nombre_original TEXT,
    variante_tamano TEXT,
    precio_clp INTEGER NOT NULL CHECK (precio_clp > 0),
    tipo_precio TEXT NOT NULL CHECK (tipo_precio IN ('regular', 'promocional', 'combo')),
    categoria TEXT NOT NULL DEFAULT '',
    enlace TEXT,
    confianza NUMERIC(4,3) NOT NULL CHECK (confianza >= 0 AND confianza <= 1),
    observado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, competidor_id) REFERENCES mi_competidores(empresa_id, id),
    FOREIGN KEY (empresa_id, fuente_id) REFERENCES mi_fuentes(empresa_id, id),
    FOREIGN KEY (empresa_id, recoleccion_id) REFERENCES mi_recolecciones(empresa_id, id),
    FOREIGN KEY (empresa_id, observacion_id) REFERENCES mi_observaciones(empresa_id, id),
    FOREIGN KEY (empresa_id, senal_id) REFERENCES mi_senales(empresa_id, id),
    FOREIGN KEY (empresa_id, catalogo_id) REFERENCES mi_catalogo_canonico(empresa_id, id)
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger WHERE tgname = 'mi_precios_observados_inmutables'
    ) THEN
        CREATE TRIGGER mi_precios_observados_inmutables
            BEFORE UPDATE OR DELETE ON mi_precios_observados
            FOR EACH ROW EXECUTE FUNCTION nucleo_solo_insercion();
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS mi_precios_observados_serie
    ON mi_precios_observados (empresa_id, competidor_id, producto_nombre, observado_en DESC);
CREATE INDEX IF NOT EXISTS mi_precios_observados_catalogo
    ON mi_precios_observados (empresa_id, catalogo_id, observado_en DESC)
    WHERE catalogo_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS mi_precios_observados_recoleccion
    ON mi_precios_observados (empresa_id, recoleccion_id);

-- ---------------------------------------------------------------------------
-- Perfil público del competidor (OSINT: dirección, coords, horarios, rating).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mi_competidor_perfil (
    empresa_id TEXT NOT NULL,
    competidor_id TEXT NOT NULL,
    direccion TEXT,
    latitud NUMERIC(10,7),
    longitud NUMERIC(10,7),
    horarios TEXT,
    rating NUMERIC(3,2) CHECK (rating IS NULL OR (rating >= 0 AND rating <= 5)),
    resenas_count INTEGER CHECK (resenas_count IS NULL OR resenas_count >= 0),
    fuente_perfil TEXT,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, competidor_id),
    FOREIGN KEY (empresa_id, competidor_id) REFERENCES mi_competidores(empresa_id, id)
);

-- ---------------------------------------------------------------------------
-- Alertas comerciales del radar (informativas; nunca cambian precios).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mi_alertas_comerciales (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    tipo TEXT NOT NULL,
    severidad TEXT NOT NULL
        CHECK (severidad IN ('info', 'atencion', 'oportunidad', 'riesgo')),
    titulo TEXT NOT NULL,
    detalle TEXT NOT NULL DEFAULT '',
    catalogo_id TEXT,
    competidor_id TEXT,
    datos JSONB NOT NULL DEFAULT '{}',
    leida BOOLEAN NOT NULL DEFAULT false,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, catalogo_id) REFERENCES mi_catalogo_canonico(empresa_id, id),
    FOREIGN KEY (empresa_id, competidor_id) REFERENCES mi_competidores(empresa_id, id)
);
CREATE INDEX IF NOT EXISTS mi_alertas_comerciales_recientes
    ON mi_alertas_comerciales (empresa_id, creado_en DESC);

-- ---------------------------------------------------------------------------
-- Estado de corridas de vigilancia (última ejecución manual o programada).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mi_vigilancia_corridas (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    id TEXT NOT NULL,
    iniciada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    terminada_en TIMESTAMPTZ,
    disparada_por TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'en_curso'
        CHECK (estado IN ('en_curso', 'ok', 'parcial', 'fallida')),
    resumen JSONB NOT NULL DEFAULT '{}',
    PRIMARY KEY (empresa_id, id)
);
CREATE INDEX IF NOT EXISTS mi_vigilancia_corridas_recientes
    ON mi_vigilancia_corridas (empresa_id, iniciada_en DESC);
