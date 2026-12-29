-- Limpieza única: el local tiene pocas mesas (Fadwa parte con 8) y quedaron mesas de más (Mesa 12, 13… hasta la 26 y más).
-- Elimina las mesas llamadas «Mesa N» con N > 11. Es defensiva: NUNCA toca una mesa que tenga cualquier cuenta (abierta o
-- cobrada), que esté juntada o que sea parte de una junta, ni una con historial en otra tabla (una clave foránea lo impide).
-- Esas se conservan, guardadas fuera del salón. Lo que se elimina no se puede recuperar.
DO $$
DECLARE
    r RECORD;
    eliminadas INT := 0;
    conservadas INT := 0;
BEGIN
    FOR r IN
        SELECT m.empresa_id, m.sucursal_id, m.id
        FROM mesas m
        WHERE m.nombre ~ '^Mesa [0-9]{1,6}$'
          AND substring(m.nombre FROM 6)::int > 11
          AND cardinality(m.fusion_de) = 0
          AND m.fusionada_en IS NULL
        ORDER BY m.empresa_id, m.sucursal_id, substring(m.nombre FROM 6)::int, m.id
    LOOP
        IF EXISTS (SELECT 1 FROM cuentas c
                   WHERE c.empresa_id = r.empresa_id AND c.sucursal_id = r.sucursal_id AND c.mesa_id = r.id) THEN
            UPDATE mesas SET activa = false
            WHERE empresa_id = r.empresa_id AND sucursal_id = r.sucursal_id AND id = r.id;
            conservadas := conservadas + 1;
            CONTINUE;
        END IF;
        BEGIN
            DELETE FROM mesas_qr WHERE empresa_id = r.empresa_id AND sucursal_id = r.sucursal_id AND mesa_id = r.id;
            DELETE FROM mesas WHERE empresa_id = r.empresa_id AND sucursal_id = r.sucursal_id AND id = r.id;
            eliminadas := eliminadas + 1;
        EXCEPTION WHEN foreign_key_violation THEN
            UPDATE mesas SET activa = false
            WHERE empresa_id = r.empresa_id AND sucursal_id = r.sucursal_id AND id = r.id;
            conservadas := conservadas + 1;
        END;
    END LOOP;
    RAISE NOTICE 'mesas sobre la 11: % eliminadas, % conservadas por tener historial', eliminadas, conservadas;
END $$;
