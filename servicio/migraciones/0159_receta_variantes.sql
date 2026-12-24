-- Receta propia de una variante (tamaño) de un producto. Sin esto, un latte grande descuenta del inventario lo mismo que uno chico.
-- Es una receta COMPLETA y explícita (lo que se ve es lo que se descuenta), inmutable y numerada por `rev`: cada línea de venta usa la
-- `rev` vigente cuando se creó (definida_en <= creado_en de la línea), igual por el mostrador o por la web, sin depender de la versión
-- del producto. Un producto/variante sin receta propia usa la receta base de su versión (comportamiento anterior).
-- Reversión: servicio/migraciones/reversiones/0159_receta_variantes.sql
CREATE TABLE receta_variante_lineas (
    empresa_id TEXT NOT NULL,
    producto_id TEXT NOT NULL,
    variante_id TEXT NOT NULL,
    rev INTEGER NOT NULL CHECK (rev > 0),
    insumo_id TEXT NOT NULL,
    cantidad NUMERIC(18,6) NOT NULL CHECK (cantidad > 0),
    definida_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    definida_por TEXT NOT NULL,
    PRIMARY KEY (empresa_id, producto_id, variante_id, rev, insumo_id),
    FOREIGN KEY (empresa_id, producto_id, variante_id) REFERENCES producto_variantes (empresa_id, producto_id, id),
    FOREIGN KEY (empresa_id, insumo_id) REFERENCES insumos (empresa_id, id)
);
CREATE INDEX receta_variante_vigente ON receta_variante_lineas (empresa_id, producto_id, variante_id, definida_en);
CREATE TRIGGER receta_variante_inmutable BEFORE UPDATE OR DELETE ON receta_variante_lineas
    FOR EACH ROW EXECUTE FUNCTION nucleo_solo_insercion();
