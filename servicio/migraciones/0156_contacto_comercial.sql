-- IN-04 (#201): contacto comercial público del competidor. Solo el contacto del NEGOCIO, tomado de su propio sitio aprobado.
-- Los correos que parecen personales (gmail, hotmail…) no se guardan: solo se cuenta cuántos se descartaron para revisión humana.
-- Reversión: servicio/migraciones/reversiones/0156_contacto_comercial.sql
ALTER TABLE mi_competidor_perfil
    ADD COLUMN IF NOT EXISTS telefono TEXT,
    ADD COLUMN IF NOT EXISTS email_comercial TEXT,
    ADD COLUMN IF NOT EXISTS sitio_web TEXT,
    ADD COLUMN IF NOT EXISTS contacto_fuente TEXT,
    ADD COLUMN IF NOT EXISTS contacto_capturado_en TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS contacto_descartado INTEGER NOT NULL DEFAULT 0 CHECK (contacto_descartado >= 0);
