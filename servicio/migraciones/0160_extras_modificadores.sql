-- Extras y modificadores de la venta (leche de avena, shot extra…): cobran su precio y descuentan su propio inventario.
-- Un extra puede SUMAR un insumo (shot extra: +9 g de café) o REEMPLAZAR uno de la receta (leche de avena en lugar de leche, en la misma cantidad
-- que lleva ese producto y tamaño: por eso el reemplazo se define como una proporción del insumo reemplazado y no como una cifra fija).
-- La receta del extra es inmutable y numerada; cada línea de venta congela el extra, su nombre, su precio y la revisión que usó.
-- Reversión: servicio/migraciones/reversiones/0160_extras_modificadores.sql
CREATE TABLE modificadores (
    empresa_id TEXT NOT NULL REFERENCES empresas (id),
    id TEXT NOT NULL,
    nombre TEXT NOT NULL CHECK (length(btrim(nombre)) BETWEEN 1 AND 60),
    precio_extra_clp INTEGER NOT NULL DEFAULT 0 CHECK (precio_extra_clp >= 0),
    activo BOOLEAN NOT NULL DEFAULT true,
    orden INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (empresa_id, id)
);

-- A qué productos se le puede pedir cada extra.
CREATE TABLE producto_modificadores (
    empresa_id TEXT NOT NULL,
    producto_id TEXT NOT NULL,
    modificador_id TEXT NOT NULL,
    PRIMARY KEY (empresa_id, producto_id, modificador_id),
    FOREIGN KEY (empresa_id, producto_id) REFERENCES productos_venta (empresa_id, id),
    FOREIGN KEY (empresa_id, modificador_id) REFERENCES modificadores (empresa_id, id)
);

CREATE TABLE modificador_receta_lineas (
    empresa_id TEXT NOT NULL,
    modificador_id TEXT NOT NULL,
    rev INTEGER NOT NULL CHECK (rev > 0),
    linea INTEGER NOT NULL CHECK (linea > 0),
    modo TEXT NOT NULL CHECK (modo IN ('suma', 'reemplaza')),
    insumo_id TEXT NOT NULL,
    -- suma: cantidad absoluta en la unidad base (g, ml, u). reemplaza: proporción de lo que la receta lleva del insumo reemplazado (1 = igual).
    cantidad NUMERIC(18,6) NOT NULL CHECK (cantidad > 0),
    reemplaza_insumo_id TEXT,
    definida_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    definida_por TEXT NOT NULL,
    PRIMARY KEY (empresa_id, modificador_id, rev, linea),
    CHECK ((modo = 'reemplaza') = (reemplaza_insumo_id IS NOT NULL)),
    FOREIGN KEY (empresa_id, modificador_id) REFERENCES modificadores (empresa_id, id),
    FOREIGN KEY (empresa_id, insumo_id) REFERENCES insumos (empresa_id, id),
    FOREIGN KEY (empresa_id, reemplaza_insumo_id) REFERENCES insumos (empresa_id, id)
);
CREATE TRIGGER modificador_receta_inmutable BEFORE UPDATE OR DELETE ON modificador_receta_lineas
    FOR EACH ROW EXECUTE FUNCTION nucleo_solo_insercion();

-- Lo que se pidió en cada línea, congelado: aunque después cambie el nombre, el precio o la receta del extra.
CREATE TABLE lineas_cuenta_modificadores (
    empresa_id TEXT NOT NULL,
    linea_id TEXT NOT NULL,
    modificador_id TEXT NOT NULL,
    nombre TEXT NOT NULL,
    precio_extra_clp INTEGER NOT NULL CHECK (precio_extra_clp >= 0),
    rev INTEGER,   -- revisión de la receta del extra vigente al pedir; NULL si el extra no descuenta inventario
    PRIMARY KEY (empresa_id, linea_id, modificador_id),
    FOREIGN KEY (empresa_id, linea_id) REFERENCES lineas_cuenta (empresa_id, id),
    FOREIGN KEY (empresa_id, modificador_id) REFERENCES modificadores (empresa_id, id)
);
