-- Reversión de 0164_osint_audiencia_fadwa.sql
-- Elimina señales/alertas de audiencia (competidor_id NULL) antes de restaurar NOT NULL.

DELETE FROM mi_osint_alertas WHERE competidor_id IS NULL OR alcance = 'audiencia_fadwa';
DELETE FROM mi_osint_senales WHERE competidor_id IS NULL OR alcance = 'audiencia_fadwa';

DROP INDEX IF EXISTS mi_osint_alertas_alcance;
DROP INDEX IF EXISTS mi_osint_senales_alcance;

ALTER TABLE mi_osint_senales DROP CONSTRAINT IF EXISTS mi_osint_senales_alcance_chk;
ALTER TABLE mi_osint_alertas DROP CONSTRAINT IF EXISTS mi_osint_alertas_alcance_chk;

ALTER TABLE mi_osint_senales DROP COLUMN IF EXISTS alcance;
ALTER TABLE mi_osint_alertas DROP COLUMN IF EXISTS alcance;

ALTER TABLE mi_osint_senales DROP CONSTRAINT IF EXISTS mi_osint_senales_canal_check;
ALTER TABLE mi_osint_senales
    ADD CONSTRAINT mi_osint_senales_canal_check
    CHECK (canal IN (
        'manual', 'web_publica', 'rss', 'instagram', 'facebook',
        'google_maps', 'archivo', 'observacion'
    ));

ALTER TABLE mi_osint_senales ALTER COLUMN competidor_id SET NOT NULL;
ALTER TABLE mi_osint_alertas ALTER COLUMN competidor_id SET NOT NULL;

DELETE FROM schema_migrations WHERE version = '0164_osint_audiencia_fadwa';
