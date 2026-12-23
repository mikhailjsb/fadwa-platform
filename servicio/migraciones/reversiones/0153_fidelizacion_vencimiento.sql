-- Reversión de 0153. Manual, con aprobación y respaldo. Falla si ya existen movimientos `vencimiento`:
-- el ledger es de solo inserción y no se borra; en ese caso no revertir.
ALTER TABLE fidelizacion_movimientos DROP CONSTRAINT IF EXISTS fidelizacion_movimientos_tipo_check;
ALTER TABLE fidelizacion_movimientos ADD CONSTRAINT fidelizacion_movimientos_tipo_check
    CHECK (tipo IN ('acumulacion', 'canje', 'reversa', 'migracion'));
