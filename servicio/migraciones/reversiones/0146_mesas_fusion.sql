-- Reversión de 0146_mesas_fusion. Se ejecuta a mano, en una transacción, solo con aprobación y respaldo previo.
-- Las mesas juntas dejan de recordar su origen (las originales siguen guardadas como inactivas; reactivarlas se hace desde el plano).
ALTER TABLE mesas DROP COLUMN fusionada_en, DROP COLUMN fusion_de;
DELETE FROM schema_migrations WHERE version = '0146_mesas_fusion';
