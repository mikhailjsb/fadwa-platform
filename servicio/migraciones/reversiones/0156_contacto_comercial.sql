-- Reversión de 0156_contacto_comercial. Manual, con aprobación y respaldo: borra el contacto comercial capturado.
ALTER TABLE mi_competidor_perfil
    DROP COLUMN IF EXISTS contacto_descartado,
    DROP COLUMN IF EXISTS contacto_capturado_en,
    DROP COLUMN IF EXISTS contacto_fuente,
    DROP COLUMN IF EXISTS sitio_web,
    DROP COLUMN IF EXISTS email_comercial,
    DROP COLUMN IF EXISTS telefono;
