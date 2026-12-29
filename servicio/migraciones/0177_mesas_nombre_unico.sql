-- Nombres de mesa únicos por local. Repara duplicados existentes (no borra mesas ni cuentas)
-- y deja un índice único que ignora mayúsculas y espacios de más.

UPDATE mesas
SET nombre = regexp_replace(btrim(nombre), '\s+', ' ', 'g')
WHERE nombre IS DISTINCT FROM regexp_replace(btrim(nombre), '\s+', ' ', 'g');

UPDATE mesas
SET nombre = left('Mesa ' || COALESCE((regexp_match(id, '^M([0-9]+)$'))[1], id), 40)
WHERE btrim(nombre) = '';

DO $$
DECLARE
    r RECORD;
    i INT;
    candidato TEXT;
BEGIN
    FOR r IN
        SELECT empresa_id, sucursal_id, id, nombre
        FROM (
            SELECT
                empresa_id,
                sucursal_id,
                id,
                nombre,
                row_number() OVER (
                    PARTITION BY empresa_id, sucursal_id, lower(nombre)
                    ORDER BY activa DESC,
                             (pos_x IS NOT NULL AND pos_y IS NOT NULL) DESC,
                             CASE WHEN id ~ '^M[0-9]+$' THEN substring(id FROM 2)::int ELSE 999999 END,
                             id
                ) AS rn
            FROM mesas
        ) t
        WHERE rn > 1
        ORDER BY empresa_id, sucursal_id, id
    LOOP
        i := 1;
        candidato := NULL;
        WHILE i <= 200 LOOP
            candidato := 'Mesa ' || i;
            IF NOT EXISTS (
                SELECT 1 FROM mesas
                WHERE empresa_id = r.empresa_id
                  AND sucursal_id = r.sucursal_id
                  AND lower(nombre) = lower(candidato)
            ) THEN
                UPDATE mesas
                SET nombre = candidato
                WHERE empresa_id = r.empresa_id AND sucursal_id = r.sucursal_id AND id = r.id;
                candidato := NULL;
                EXIT;
            END IF;
            i := i + 1;
        END LOOP;
        IF candidato IS NOT NULL THEN
            UPDATE mesas
            SET nombre = left(r.nombre || ' · ' || r.id, 40)
            WHERE empresa_id = r.empresa_id AND sucursal_id = r.sucursal_id AND id = r.id;
        END IF;
    END LOOP;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS mesas_nombre_local_uq
    ON mesas (empresa_id, sucursal_id, lower(regexp_replace(btrim(nombre), '\s+', ' ', 'g')));
