-- Reversión de 0161_cierre_estructurado. Manual, con aprobación y respaldo: se pierden las partidas del cierre, la evidencia de los vouchers,
-- las personas por turno y la configuración de impresión. Los turnos y sus cierres no se tocan.
DROP TABLE IF EXISTS documento_plantillas;
DROP TABLE IF EXISTS caja_turno_personas;
DROP TRIGGER IF EXISTS caja_evidencias_inmutable ON caja_evidencias;
DROP TABLE IF EXISTS caja_evidencias;
DROP TRIGGER IF EXISTS caja_cierre_partidas_inmutable ON caja_cierre_partidas;
DROP TABLE IF EXISTS caja_cierre_partidas;
DROP TABLE IF EXISTS caja_conceptos;
DELETE FROM schema_migrations WHERE version = '0161_cierre_estructurado';
