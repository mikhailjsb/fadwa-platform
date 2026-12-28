-- Reversión de 0173_menus_interludio_y_notas.
-- Quita el menú Interludio y el check de menu; no borra la carta principal
-- (los ajustes de precio/nota de carta quedan: reimportar snapshot anterior si hace falta).

DELETE FROM catalogo_revision_variantes WHERE producto_id LIKE 'interludio-%';
DELETE FROM catalogo_revision_items WHERE producto_id LIKE 'interludio-%';
DELETE FROM carta_sucursal WHERE producto_id LIKE 'interludio-%';
DELETE FROM producto_variantes WHERE producto_id LIKE 'interludio-%';
DELETE FROM producto_versiones WHERE producto_id LIKE 'interludio-%';
DELETE FROM productos_venta WHERE id LIKE 'interludio-%';
DELETE FROM carta_categorias WHERE id LIKE 'interludio-%' OR menu = 'interludio';

ALTER TABLE carta_categorias DROP CONSTRAINT IF EXISTS carta_categorias_menu_chk;

DELETE FROM schema_migrations WHERE version = '0173_menus_interludio_y_notas';
