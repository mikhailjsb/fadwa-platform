-- Lectura automática del voucher de Getnet (#311): lo que el proveedor de visión transcribió de cada foto o PDF, guardado junto a la evidencia.
-- Solo sugiere: nada del cierre cambia hasta que la persona confirma los montos. De solo inserción, como la evidencia que lee.
-- Reversión: servicio/migraciones/reversiones/0166_lectura_voucher.sql
CREATE TABLE caja_voucher_lecturas (
    empresa_id TEXT NOT NULL,
    id TEXT NOT NULL,
    turno_id TEXT NOT NULL,
    evidencia_id TEXT NOT NULL,
    proveedor TEXT NOT NULL,
    modelo TEXT,
    resultado JSONB NOT NULL,       -- lo transcrito, normalizado (montos enteros, fechas ISO, coherencia de la propia lectura)
    creado_por TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, turno_id) REFERENCES caja_turnos (empresa_id, id),
    FOREIGN KEY (empresa_id, evidencia_id) REFERENCES caja_evidencias (empresa_id, id)
);
CREATE INDEX caja_voucher_lecturas_turno ON caja_voucher_lecturas (empresa_id, turno_id, creado_en);
CREATE TRIGGER caja_voucher_lecturas_inmutable BEFORE UPDATE OR DELETE ON caja_voucher_lecturas
    FOR EACH ROW EXECUTE FUNCTION nucleo_solo_insercion();
