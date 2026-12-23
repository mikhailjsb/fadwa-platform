-- Reversión de 0151_kardex_causa_produccion. Manual, con aprobación y respaldo.
-- Los movimientos de producción quedan como ajuste (el saldo no cambia).
ALTER TABLE movimientos_kardex DISABLE TRIGGER kardex_inmutable;
UPDATE movimientos_kardex SET causa = 'ajuste' WHERE causa = 'produccion';
ALTER TABLE movimientos_kardex ENABLE TRIGGER kardex_inmutable;

ALTER TABLE movimientos_kardex DROP CONSTRAINT IF EXISTS movimientos_kardex_causa_check;
ALTER TABLE movimientos_kardex
    ADD CONSTRAINT movimientos_kardex_causa_check CHECK (causa IN (
        'inventario_inicial', 'venta', 'entrega_virtual', 'guia_emitida', 'merma',
        'recepcion', 'liberacion_cuarentena', 'ajuste', 'reclamo', 'traslado',
        'regularizacion', 'correccion'));

DELETE FROM schema_migrations WHERE version = '0151_kardex_causa_produccion';
