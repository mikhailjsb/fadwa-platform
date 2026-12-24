-- Reversión de 0160_extras_modificadores. Manual, con aprobación y respaldo: las ventas ya hechas conservan su precio total, pero se pierde
-- el detalle de qué extras llevaban. La receta del extra es de solo inserción: se elimina el trigger antes de borrar.
DROP TABLE IF EXISTS lineas_cuenta_modificadores;
DROP TRIGGER IF EXISTS modificador_receta_inmutable ON modificador_receta_lineas;
DROP TABLE IF EXISTS modificador_receta_lineas;
DROP TABLE IF EXISTS producto_modificadores;
DROP TABLE IF EXISTS modificadores;
DELETE FROM schema_migrations WHERE version = '0160_extras_modificadores';
