-- Señales OSINT de audiencia propia Fadwa (competidor_id NULL, alcance = audiencia_fadwa).
-- Idempotente y aditiva. Reversión: servicio/migraciones/reversiones/0164_osint_audiencia_fadwa.sql

-- competidor_id opcional (NULL = audiencia Fadwa)
ALTER TABLE mi_osint_senales
    ALTER COLUMN competidor_id DROP NOT NULL;

ALTER TABLE mi_osint_alertas
    ALTER COLUMN competidor_id DROP NOT NULL;

-- Alcance: competencia (default) o audiencia propia
ALTER TABLE mi_osint_senales
    ADD COLUMN IF NOT EXISTS alcance TEXT NOT NULL DEFAULT 'competencia';

ALTER TABLE mi_osint_alertas
    ADD COLUMN IF NOT EXISTS alcance TEXT NOT NULL DEFAULT 'competencia';

UPDATE mi_osint_senales
SET alcance = CASE WHEN competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END
WHERE alcance IS NULL
   OR alcance NOT IN ('audiencia_fadwa', 'competencia');

UPDATE mi_osint_alertas
SET alcance = CASE WHEN competidor_id IS NULL THEN 'audiencia_fadwa' ELSE 'competencia' END
WHERE alcance IS NULL
   OR alcance NOT IN ('audiencia_fadwa', 'competencia');

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'mi_osint_senales_alcance_chk'
    ) THEN
        ALTER TABLE mi_osint_senales
            ADD CONSTRAINT mi_osint_senales_alcance_chk
            CHECK (
                alcance IN ('audiencia_fadwa', 'competencia')
                AND (
                    (alcance = 'competencia' AND competidor_id IS NOT NULL)
                    OR (alcance = 'audiencia_fadwa' AND competidor_id IS NULL)
                )
            );
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'mi_osint_alertas_alcance_chk'
    ) THEN
        ALTER TABLE mi_osint_alertas
            ADD CONSTRAINT mi_osint_alertas_alcance_chk
            CHECK (
                alcance IN ('audiencia_fadwa', 'competencia')
                AND (
                    (alcance = 'competencia' AND competidor_id IS NOT NULL)
                    OR (alcance = 'audiencia_fadwa' AND competidor_id IS NULL)
                )
            );
    END IF;
END $$;

-- Canal X (Twitter) para menciones de audiencia
ALTER TABLE mi_osint_senales DROP CONSTRAINT IF EXISTS mi_osint_senales_canal_check;
ALTER TABLE mi_osint_senales
    ADD CONSTRAINT mi_osint_senales_canal_check
    CHECK (canal IN (
        'manual', 'web_publica', 'rss', 'instagram', 'facebook', 'x',
        'google_maps', 'archivo', 'observacion'
    ));

CREATE INDEX IF NOT EXISTS mi_osint_senales_alcance
    ON mi_osint_senales (empresa_id, alcance, capturado_en DESC);
CREATE INDEX IF NOT EXISTS mi_osint_alertas_alcance
    ON mi_osint_alertas (empresa_id, alcance, creado_en DESC);

COMMENT ON COLUMN mi_osint_senales.alcance IS
    'competencia = señal de un competidor; audiencia_fadwa = reseñas/comentarios de clientes Fadwa';
COMMENT ON COLUMN mi_osint_alertas.alcance IS
    'competencia = alerta de rival; audiencia_fadwa = pulso de nuestra audiencia';
