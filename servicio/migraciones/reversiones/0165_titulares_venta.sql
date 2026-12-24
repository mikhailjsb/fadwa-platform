-- Reversión de 0165_titulares_venta. Manual, con aprobación y respaldo: se pierde a qué titular pertenecía cada producto y cada línea vendida
-- (todo vuelve a contarse como venta propia) y la configuración de titulares. Las ventas y los pagos no se tocan.
DROP TRIGGER IF EXISTS lineas_cuenta_titular_antes ON lineas_cuenta;
DROP FUNCTION IF EXISTS lineas_cuenta_titular();
ALTER TABLE lineas_cuenta DROP COLUMN IF EXISTS titular_id;
ALTER TABLE productos_venta DROP COLUMN IF EXISTS titular_id;
DROP TABLE IF EXISTS titulares_venta;
UPDATE caja_conceptos SET nombre = 'Ventas de la Fundación' WHERE id = 'fundacion' AND nombre = 'Fundación: ventas fuera del POS';
DELETE FROM schema_migrations WHERE version = '0165_titulares_venta';
