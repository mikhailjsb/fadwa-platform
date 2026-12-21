-- Código de retiro corto de los pedidos hechos por internet (5 caracteres sin letras ambiguas: sin I, L, O, 0 ni 1).
-- El token largo sigue siendo el enlace privado de seguimiento; el código es lo que se muestra, se dicta o se escanea en el mostrador.
-- Único por empresa y local. Los pedidos anteriores quedan sin código (NULL): solo se siguen por su enlace.
ALTER TABLE pedidos_publicos ADD COLUMN codigo_retiro TEXT
    CHECK (codigo_retiro IS NULL OR codigo_retiro ~ '^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{5}$');
CREATE UNIQUE INDEX pedidos_publicos_codigo_retiro_unico
    ON pedidos_publicos (empresa_id, sucursal_id, codigo_retiro) WHERE codigo_retiro IS NOT NULL;
