-- Productos con titular: lo que se vende en la cafetería puede ser de Fadwa (propio) o de un tercero (la Fundación), que se recauda aquí y se rinde aparte.
-- El titular es un mantenedor por empresa; cada producto apunta a uno y cada línea de venta congela el del momento (por trigger, así vale para el
-- mostrador, la web y cualquier otra vía que inserte líneas). Un tercero no es venta propia: sale de ventas, márgenes y Radar, y tiene su liquidación mensual.
-- Reversión: servicio/migraciones/reversiones/0165_titulares_venta.sql
CREATE TABLE titulares_venta (
    empresa_id TEXT NOT NULL REFERENCES empresas (id),
    id TEXT NOT NULL CHECK (id ~ '^[a-z0-9_]{2,40}$'),
    nombre TEXT NOT NULL CHECK (length(btrim(nombre)) BETWEEN 1 AND 80),
    tipo TEXT NOT NULL CHECK (tipo IN ('propio', 'tercero')),
    afecta_iva BOOLEAN NOT NULL DEFAULT true,          -- si el precio de sus productos lleva IVA (se informa en la liquidación)
    documento TEXT CHECK (documento IS NULL OR length(documento) <= 200),   -- qué documento respalda la venta (texto libre, para la liquidación)
    activo BOOLEAN NOT NULL DEFAULT true,
    base BOOLEAN NOT NULL DEFAULT false,
    PRIMARY KEY (empresa_id, id)
);

ALTER TABLE productos_venta ADD COLUMN titular_id TEXT NOT NULL DEFAULT 'fadwa';
ALTER TABLE lineas_cuenta ADD COLUMN titular_id TEXT;   -- NULL = Fadwa (ventas anteriores a esta migración)

CREATE FUNCTION lineas_cuenta_titular() RETURNS trigger AS $$
BEGIN
    IF NEW.titular_id IS NULL THEN
        SELECT p.titular_id INTO NEW.titular_id FROM productos_venta p WHERE p.empresa_id = NEW.empresa_id AND p.id = NEW.producto_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER lineas_cuenta_titular_antes BEFORE INSERT ON lineas_cuenta FOR EACH ROW EXECUTE FUNCTION lineas_cuenta_titular();

INSERT INTO titulares_venta (empresa_id, id, nombre, tipo, afecta_iva, base)
SELECT id, 'fadwa', 'Fadwa', 'propio', true, true FROM empresas ON CONFLICT DO NOTHING;
INSERT INTO titulares_venta (empresa_id, id, nombre, tipo, afecta_iva, base)
SELECT id, 'fundacion', 'Fundación', 'tercero', true, true FROM empresas ON CONFLICT DO NOTHING;

-- Ahora la Fundación se detecta por producto; el monto manual queda para lo que se venda fuera del POS.
UPDATE caja_conceptos SET nombre = 'Fundación: ventas fuera del POS' WHERE id = 'fundacion' AND nombre = 'Ventas de la Fundación';
