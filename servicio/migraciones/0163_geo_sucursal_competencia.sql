-- Coordenadas de sucursal Fadwa y presión competitiva por cercanía.
-- Perfil de competidor (mi_competidor_perfil) ya tiene latitud/longitud/direccion (0154).
-- Idempotente. Reversión: servicio/migraciones/reversiones/0163_geo_sucursal_competencia.sql

ALTER TABLE sucursales
    ADD COLUMN IF NOT EXISTS direccion TEXT,
    ADD COLUMN IF NOT EXISTS latitud NUMERIC(10,7),
    ADD COLUMN IF NOT EXISTS longitud NUMERIC(10,7);

COMMENT ON COLUMN sucursales.direccion IS 'Dirección pública de la sucursal (p. ej. Arturo Prat 430, Loc 14, Chillán)';
COMMENT ON COLUMN sucursales.latitud IS 'Latitud WGS84 del local Fadwa';
COMMENT ON COLUMN sucursales.longitud IS 'Longitud WGS84 del local Fadwa';

-- Defecto Cafetería Fadwa Chillán (verificado).
UPDATE sucursales
SET
    direccion = COALESCE(NULLIF(direccion, ''), 'Arturo Prat 430, Loc 14, Chillán'),
    latitud = COALESCE(latitud, -36.612842),
    longitud = COALESCE(longitud, -72.097311)
WHERE lower(nombre) LIKE '%fadwa%'
   OR lower(nombre) LIKE '%chillán%'
   OR lower(nombre) LIKE '%chillan%';

-- Si la empresa solo tiene una sucursal sin coords, aplica el mismo ancla Chillán.
UPDATE sucursales s
SET
    direccion = COALESCE(NULLIF(s.direccion, ''), 'Arturo Prat 430, Loc 14, Chillán'),
    latitud = COALESCE(s.latitud, -36.612842),
    longitud = COALESCE(s.longitud, -72.097311)
WHERE s.latitud IS NULL
  AND s.longitud IS NULL
  AND (
    SELECT count(*) FROM sucursales x WHERE x.empresa_id = s.empresa_id
  ) = 1;

ALTER TABLE mi_panel_chillan_semillas
    ADD COLUMN IF NOT EXISTS latitud NUMERIC(10,7),
    ADD COLUMN IF NOT EXISTS longitud NUMERIC(10,7);

CREATE INDEX IF NOT EXISTS sucursales_geo_idx
    ON sucursales (empresa_id)
    WHERE latitud IS NOT NULL AND longitud IS NOT NULL;
