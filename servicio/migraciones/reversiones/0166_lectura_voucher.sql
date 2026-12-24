-- Reversión de 0166_lectura_voucher. Manual, con aprobación y respaldo: se pierde lo transcrito de cada voucher (la foto o el PDF y los montos
-- confirmados del cierre no se tocan).
DROP TRIGGER IF EXISTS caja_voucher_lecturas_inmutable ON caja_voucher_lecturas;
DROP TABLE IF EXISTS caja_voucher_lecturas;
DELETE FROM schema_migrations WHERE version = '0166_lectura_voucher';
