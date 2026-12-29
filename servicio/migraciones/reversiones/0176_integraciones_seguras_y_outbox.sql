DROP TABLE IF EXISTS integraciones_webhooks_log;
DROP TABLE IF EXISTS integraciones_outbox;
DROP TABLE IF EXISTS integraciones_config;
DELETE FROM schema_migrations WHERE version = '0176_integraciones_seguras_y_outbox';
