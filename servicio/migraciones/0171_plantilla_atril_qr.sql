-- Plantilla editable del atril acrílico QR de mesa (frente ¿Qué pido? / reverso ¿Te gustó?).
-- Idempotente. Reversión: servicio/migraciones/reversiones/0171_plantilla_atril_qr.sql

CREATE TABLE IF NOT EXISTS plantilla_atril_qr (
    empresa_id TEXT NOT NULL REFERENCES empresas(id),
    sucursal_id TEXT NOT NULL,
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_por TEXT,
    PRIMARY KEY (empresa_id, sucursal_id),
    FOREIGN KEY (empresa_id, sucursal_id) REFERENCES sucursales(empresa_id, id)
);
