-- Dirección postal del proveedor para armar rutas de compra (Google Maps).
-- Sin dirección real la parada queda fuera de ruta; nunca se inventan coordenadas.
ALTER TABLE proveedores
    ADD COLUMN IF NOT EXISTS direccion TEXT;

COMMENT ON COLUMN proveedores.direccion IS
    'Dirección verificada del proveedor. Si falta, la parada no entra en Google Maps.';
