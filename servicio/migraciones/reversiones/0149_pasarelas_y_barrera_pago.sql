-- Reversión de 0149_pasarelas_y_barrera_pago. Manual, con aprobación y respaldo.

DROP TABLE IF EXISTS avisos_pedido_cliente;
DROP TABLE IF EXISTS pedidos_web_contacto;
DROP TABLE IF EXISTS pasarelas_auditoria;
DROP TABLE IF EXISTS pasarelas_pago;
DROP TABLE IF EXISTS pasarelas_politica;

DELETE FROM schema_migrations WHERE version = '0149_pasarelas_y_barrera_pago';
