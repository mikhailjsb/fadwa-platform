-- Kardex: causa «produccion» para consumo/ingreso de tandas (no es merma).
-- Idempotente y no destructiva: solo amplía el CHECK si aún no incluye el valor.
-- Reversión: servicio/migraciones/reversiones/0151_kardex_causa_produccion.sql

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'movimientos_kardex_causa_check'
          AND pg_get_constraintdef(oid) NOT LIKE '%''produccion''%'
    ) THEN
        ALTER TABLE movimientos_kardex DROP CONSTRAINT movimientos_kardex_causa_check;
        ALTER TABLE movimientos_kardex
            ADD CONSTRAINT movimientos_kardex_causa_check CHECK (causa IN (
                'inventario_inicial', 'venta', 'entrega_virtual', 'guia_emitida', 'merma',
                'recepcion', 'liberacion_cuarentena', 'ajuste', 'reclamo', 'traslado',
                'regularizacion', 'correccion', 'produccion'));
    ELSIF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'movimientos_kardex_causa_check'
    ) THEN
        ALTER TABLE movimientos_kardex
            ADD CONSTRAINT movimientos_kardex_causa_check CHECK (causa IN (
                'inventario_inicial', 'venta', 'entrega_virtual', 'guia_emitida', 'merma',
                'recepcion', 'liberacion_cuarentena', 'ajuste', 'reclamo', 'traslado',
                'regularizacion', 'correccion', 'produccion'));
    END IF;
END $$;
