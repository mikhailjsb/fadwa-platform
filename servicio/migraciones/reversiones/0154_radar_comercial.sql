-- Reversión de 0154_radar_comercial. Manual, con aprobación y respaldo.
-- Solo DROP de objetos creados por 0154; no toca mi_competidores/fuentes/señales previos.

DROP TABLE IF EXISTS mi_vigilancia_corridas;
DROP TABLE IF EXISTS mi_alertas_comerciales;
DROP TABLE IF EXISTS mi_competidor_perfil;
DROP TABLE IF EXISTS mi_precios_observados;
DROP TABLE IF EXISTS mi_emparejamientos;
DROP TABLE IF EXISTS mi_sinonimos;
DROP TABLE IF EXISTS mi_catalogo_canonico;

DELETE FROM schema_migrations WHERE version = '0154_radar_comercial';
