-- Formato de números y moneda por empresa: cómo se ven los montos en pantalla y cómo salen en los archivos descargables (CSV).
-- Sin fila, se usa el formato chileno por defecto ($1.234.567, decimal con coma, CSV con «;» y coma decimal).
CREATE TABLE IF NOT EXISTS formato_numerico (
    empresa_id        TEXT PRIMARY KEY REFERENCES empresas(id),
    decimal_pantalla  TEXT NOT NULL DEFAULT ',' CHECK (decimal_pantalla IN (',', '.')),
    miles_pantalla    TEXT NOT NULL DEFAULT '.' CHECK (miles_pantalla IN ('.', ',', ' ', '')),
    moneda_codigo     TEXT NOT NULL DEFAULT 'CLP' CHECK (moneda_codigo ~ '^[A-Z]{3}$'),
    moneda_simbolo    TEXT NOT NULL DEFAULT '$' CHECK (char_length(moneda_simbolo) BETWEEN 1 AND 4),
    moneda_decimales  SMALLINT NOT NULL DEFAULT 0 CHECK (moneda_decimales BETWEEN 0 AND 2),
    simbolo_antes     BOOLEAN NOT NULL DEFAULT true,
    archivo_separador TEXT NOT NULL DEFAULT ';' CHECK (archivo_separador IN (';', ',', E'\t')),
    archivo_decimal   TEXT NOT NULL DEFAULT ',' CHECK (archivo_decimal IN (',', '.')),
    actualizado_por   TEXT,
    actualizado_en    TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (decimal_pantalla <> miles_pantalla),
    CHECK (archivo_separador <> archivo_decimal)
);
