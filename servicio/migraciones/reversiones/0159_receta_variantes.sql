-- Reversión de 0159_receta_variantes. Manual, con aprobación y respaldo: las ventas con variante vuelven a descontar la receta base.
-- La tabla es de solo inserción: se elimina el trigger antes de borrar.
DROP TRIGGER IF EXISTS receta_variante_inmutable ON receta_variante_lineas;
DROP TABLE IF EXISTS receta_variante_lineas;
DELETE FROM schema_migrations WHERE version = '0159_receta_variantes';
