-- Reversión de 0148_idempotencia_usuario. Se ejecuta a mano, en una transacción,
-- solo con aprobación y respaldo previo. Si hay claves duplicadas entre usuarios
-- (mismo empresa_id+clave), la vuelta a la PK antigua falla a propósito.

ALTER TABLE claves_idempotencia DROP CONSTRAINT IF EXISTS claves_idempotencia_pkey;

-- Conserva una fila por (empresa_id, clave): la más reciente.
DELETE FROM claves_idempotencia a
 USING claves_idempotencia b
 WHERE a.empresa_id = b.empresa_id
   AND a.clave = b.clave
   AND a.ctid < b.ctid;

ALTER TABLE claves_idempotencia
    ADD PRIMARY KEY (empresa_id, clave);

ALTER TABLE claves_idempotencia DROP COLUMN IF EXISTS usuario_id;

DELETE FROM schema_migrations WHERE version = '0148_idempotencia_usuario';
