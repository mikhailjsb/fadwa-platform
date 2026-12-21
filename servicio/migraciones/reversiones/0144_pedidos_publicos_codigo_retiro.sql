-- Reversión de 0144_pedidos_publicos_codigo_retiro. Se ejecuta a mano, en una transacción, solo con aprobación y respaldo previo.
-- Se pierden los códigos de retiro ya emitidos (los pedidos siguen existiendo y se siguen por su enlace con token).
DROP INDEX pedidos_publicos_codigo_retiro_unico;
ALTER TABLE pedidos_publicos DROP COLUMN codigo_retiro;
DELETE FROM schema_migrations WHERE version = '0144_pedidos_publicos_codigo_retiro';
