-- Vencimiento de puntos como movimiento inmutable (fidelidad con fadwa-fidelizacion, PHP).
-- Los lotes (0152) vencen a 12 meses de calendario; al vencer, sus puntos restantes se descuentan del saldo con un
-- movimiento `vencimiento` (idempotente por lote: referencia `vence:<lote>`), sin borrar nada.
ALTER TABLE fidelizacion_movimientos DROP CONSTRAINT IF EXISTS fidelizacion_movimientos_tipo_check;
ALTER TABLE fidelizacion_movimientos ADD CONSTRAINT fidelizacion_movimientos_tipo_check
    CHECK (tipo IN ('acumulacion', 'canje', 'reversa', 'migracion', 'vencimiento'));
