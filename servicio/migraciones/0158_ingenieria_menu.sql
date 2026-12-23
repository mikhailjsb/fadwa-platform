-- Ingeniería de menú: un tipo más de decisión comercial (estrellas, caballos de batalla, puzzles y perros) a partir del costo de receta
-- y de las ventas propias del POS. Solo amplía el CHECK del tipo en mi_decisiones_comerciales; no cambia datos.
-- Reversión: servicio/migraciones/reversiones/0158_ingenieria_menu.sql
ALTER TABLE mi_decisiones_comerciales DROP CONSTRAINT IF EXISTS mi_decisiones_comerciales_tipo_check;
ALTER TABLE mi_decisiones_comerciales ADD CONSTRAINT mi_decisiones_comerciales_tipo_check CHECK (tipo IN (
    'ajuste_precio', 'combo_hora_valle', 'reactivacion_club', 'contraoferta_promo', 'ingenieria_menu'
));
