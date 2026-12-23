-- Reversión de 0158_ingenieria_menu. Manual, con aprobación y respaldo: borra las decisiones de ingeniería de menú (y su historial)
-- porque el CHECK anterior ya no las admite.
DELETE FROM mi_decision_eventos WHERE decision_id IN (SELECT id FROM mi_decisiones_comerciales WHERE tipo = 'ingenieria_menu');
DELETE FROM mi_decisiones_comerciales WHERE tipo = 'ingenieria_menu';
ALTER TABLE mi_decisiones_comerciales DROP CONSTRAINT IF EXISTS mi_decisiones_comerciales_tipo_check;
ALTER TABLE mi_decisiones_comerciales ADD CONSTRAINT mi_decisiones_comerciales_tipo_check CHECK (tipo IN (
    'ajuste_precio', 'combo_hora_valle', 'reactivacion_club', 'contraoferta_promo'
));
DELETE FROM schema_migrations WHERE version = '0158_ingenieria_menu';
