-- Plano del salón: dónde está cada mesa y cómo se mueve (eventos, juntar mesas, cambios de temporada).
-- Medidas en centímetros desde la esquina superior izquierda del local. Una mesa sin posición (NULL) existe y se usa en la caja, pero aún no está ubicada.
-- `activa = false` guarda la mesa fuera del salón (p. ej. mientras dura un evento); su QR, cuentas e historial no se tocan.
ALTER TABLE mesas
    ADD COLUMN pos_x INTEGER CHECK (pos_x IS NULL OR pos_x BETWEEN 0 AND 5000),
    ADD COLUMN pos_y INTEGER CHECK (pos_y IS NULL OR pos_y BETWEEN 0 AND 5000),
    ADD COLUMN ancho_cm INTEGER NOT NULL DEFAULT 80 CHECK (ancho_cm BETWEEN 30 AND 400),
    ADD COLUMN alto_cm INTEGER NOT NULL DEFAULT 80 CHECK (alto_cm BETWEEN 30 AND 400),
    ADD COLUMN forma TEXT NOT NULL DEFAULT 'cuadrada' CHECK (forma IN ('cuadrada', 'redonda', 'rectangular')),
    ADD COLUMN rotacion INTEGER NOT NULL DEFAULT 0 CHECK (rotacion BETWEEN 0 AND 359),
    ADD COLUMN asientos INTEGER NOT NULL DEFAULT 2 CHECK (asientos BETWEEN 1 AND 30),
    ADD COLUMN activa BOOLEAN NOT NULL DEFAULT true,
    ADD CONSTRAINT mesas_posicion_completa CHECK ((pos_x IS NULL) = (pos_y IS NULL));

-- Medidas del local y mobiliario fijo (mesón, vitrina, caja, zonas) para dibujar el plano.
CREATE TABLE planos_salon (
    empresa_id TEXT NOT NULL,
    sucursal_id TEXT NOT NULL,
    ancho_cm INTEGER NOT NULL CHECK (ancho_cm BETWEEN 200 AND 5000),
    alto_cm INTEGER NOT NULL CHECK (alto_cm BETWEEN 200 AND 5000),
    elementos JSONB NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(elementos) = 'array'),
    actualizado_por TEXT NOT NULL,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, sucursal_id),
    FOREIGN KEY (empresa_id, sucursal_id) REFERENCES sucursales(empresa_id, id)
);

-- Distribuciones guardadas («Normal», «Evento»): la posición y si está activa de cada mesa, para volver a una con un clic.
CREATE TABLE distribuciones_salon (
    empresa_id TEXT NOT NULL,
    sucursal_id TEXT NOT NULL,
    id TEXT NOT NULL,
    nombre TEXT NOT NULL CHECK (length(btrim(nombre)) BETWEEN 1 AND 60),
    mesas JSONB NOT NULL CHECK (jsonb_typeof(mesas) = 'array'),
    creado_por TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, sucursal_id, id),
    UNIQUE (empresa_id, sucursal_id, nombre),
    FOREIGN KEY (empresa_id, sucursal_id) REFERENCES sucursales(empresa_id, id)
);
