-- Reversión de 0157_ciclo_comercial. Manual, con aprobación y respaldo.
-- Solo DROP de objetos creados por 0157; no toca 0156 ni anteriores.

DROP INDEX IF EXISTS mi_fuentes_canal_captura_idx;

ALTER TABLE mi_fuentes DROP COLUMN IF EXISTS canal_captura;

DROP TABLE IF EXISTS mi_panel_chillan_semillas;
DROP TABLE IF EXISTS mi_decision_eventos;
DROP TABLE IF EXISTS mi_decisiones_comerciales;

DELETE FROM schema_migrations WHERE version = '0157_ciclo_comercial';
