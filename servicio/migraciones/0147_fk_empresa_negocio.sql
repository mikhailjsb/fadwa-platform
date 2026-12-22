-- R-11: claves foráneas de tablas de negocio hacia empresas(id).
-- Idempotente: crea empresas placeholder solo si faltan referencias, y agrega cada FK si aún no existe.
-- No toca tablas de infraestructura/históricas (auditoría, sesiones, outbox, etc.).

-- 1) Asegurar que todo empresa_id de negocio exista en empresas (RUT sintético único, sin inventar datos reales).
WITH refs AS (
    SELECT empresa_id FROM usuarios
    UNION SELECT empresa_id FROM cartola_movimientos
    UNION SELECT empresa_id FROM cartolas_bancarias
    UNION SELECT empresa_id FROM cierres_mensuales
    UNION SELECT empresa_id FROM comisiones_medios
    UNION SELECT empresa_id FROM conciliaciones_bancarias
    UNION SELECT empresa_id FROM custodia_depositos
    UNION SELECT empresa_id FROM empresa_modulos
    UNION SELECT empresa_id FROM fidelizacion_reglas
    UNION SELECT empresa_id FROM versiones_modelo
),
faltantes AS (
    SELECT DISTINCT r.empresa_id
    FROM refs r
    WHERE r.empresa_id IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM empresas e WHERE e.id = r.empresa_id)
)
INSERT INTO empresas (id, rut, razon_social)
SELECT f.empresa_id,
       'pendiente-' || left(md5(f.empresa_id), 12),
       'Empresa pendiente de completar'
FROM faltantes f;

-- 2) Agregar FKs si no existen (PostgreSQL: ADD CONSTRAINT no es IF NOT EXISTS nativo).
DO $$
DECLARE
    c RECORD;
BEGIN
    FOR c IN
        SELECT * FROM (VALUES
            ('usuarios', 'usuarios_empresa_fk'),
            ('cartola_movimientos', 'cartola_movimientos_empresa_fk'),
            ('cartolas_bancarias', 'cartolas_bancarias_empresa_fk'),
            ('cierres_mensuales', 'cierres_mensuales_empresa_fk'),
            ('comisiones_medios', 'comisiones_medios_empresa_fk'),
            ('conciliaciones_bancarias', 'conciliaciones_bancarias_empresa_fk'),
            ('custodia_depositos', 'custodia_depositos_empresa_fk'),
            ('empresa_modulos', 'empresa_modulos_empresa_fk'),
            ('fidelizacion_reglas', 'fidelizacion_reglas_empresa_fk'),
            ('versiones_modelo', 'versiones_modelo_empresa_fk')
        ) AS t(tabla, nombre)
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = c.nombre AND conrelid = c.tabla::regclass
        ) THEN
            EXECUTE format(
                'ALTER TABLE %I ADD CONSTRAINT %I FOREIGN KEY (empresa_id) REFERENCES empresas(id)',
                c.tabla, c.nombre
            );
        END IF;
    END LOOP;
END $$;
