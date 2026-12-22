-- Reversión de 0145_salon_plano_y_distribuciones. Se ejecuta a mano, en una transacción, solo con aprobación y respaldo previo.
-- Se pierden el plano, las distribuciones guardadas y la posición de las mesas; las mesas, sus cuentas y QR siguen existiendo.
DROP TABLE distribuciones_salon;
DROP TABLE planos_salon;
ALTER TABLE mesas
    DROP CONSTRAINT mesas_posicion_completa,
    DROP COLUMN activa, DROP COLUMN asientos, DROP COLUMN rotacion, DROP COLUMN forma,
    DROP COLUMN alto_cm, DROP COLUMN ancho_cm, DROP COLUMN pos_y, DROP COLUMN pos_x;
DELETE FROM schema_migrations WHERE version = '0145_salon_plano_y_distribuciones';
