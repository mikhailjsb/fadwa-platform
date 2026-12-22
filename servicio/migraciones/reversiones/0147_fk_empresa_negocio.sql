-- Reversión de 0147_fk_empresa_negocio. Se ejecuta a mano, en una transacción, solo con aprobación y respaldo previo.
-- Quita las FKs de negocio hacia empresas; no borra las filas placeholder creadas en empresas.

ALTER TABLE usuarios DROP CONSTRAINT IF EXISTS usuarios_empresa_fk;
ALTER TABLE cartola_movimientos DROP CONSTRAINT IF EXISTS cartola_movimientos_empresa_fk;
ALTER TABLE cartolas_bancarias DROP CONSTRAINT IF EXISTS cartolas_bancarias_empresa_fk;
ALTER TABLE cierres_mensuales DROP CONSTRAINT IF EXISTS cierres_mensuales_empresa_fk;
ALTER TABLE comisiones_medios DROP CONSTRAINT IF EXISTS comisiones_medios_empresa_fk;
ALTER TABLE conciliaciones_bancarias DROP CONSTRAINT IF EXISTS conciliaciones_bancarias_empresa_fk;
ALTER TABLE custodia_depositos DROP CONSTRAINT IF EXISTS custodia_depositos_empresa_fk;
ALTER TABLE empresa_modulos DROP CONSTRAINT IF EXISTS empresa_modulos_empresa_fk;
ALTER TABLE fidelizacion_reglas DROP CONSTRAINT IF EXISTS fidelizacion_reglas_empresa_fk;
ALTER TABLE versiones_modelo DROP CONSTRAINT IF EXISTS versiones_modelo_empresa_fk;

DELETE FROM schema_migrations WHERE version = '0147_fk_empresa_negocio';
