#!/usr/bin/env python3
"""Auditoría del modelo de datos sobre una base ya migrada (solo lee el catálogo de PostgreSQL).

    python scripts/auditoria_modelo.py postgresql://postgres@localhost:55432/fadwa_audit [--json salida.json]

Revisa: tablas sin clave primaria, claves foráneas sin índice, índices duplicados, aislamiento por empresa
(tablas con empresa_id sin índice que empiece por empresa_id), tipos de dinero y fechas, columnas de estado sin CHECK,
tablas sin clave foránea a empresas y seguridad a nivel de fila."""
from __future__ import annotations

import json
import sys

import psycopg

CONSULTAS = {
    "resumen": """
        SELECT (SELECT count(*) FROM pg_tables WHERE schemaname = 'public'),
               (SELECT count(*) FROM pg_indexes WHERE schemaname = 'public'),
               (SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace WHERE n.nspname = 'public' AND c.contype = 'f'),
               (SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace WHERE n.nspname = 'public' AND c.contype = 'c'),
               pg_size_pretty(pg_database_size(current_database()))""",
    "sin_pk": """
        SELECT t.tablename FROM pg_tables t WHERE t.schemaname = 'public' AND t.tablename <> 'schema_migrations'
          AND NOT EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conrelid = ('public.' || quote_ident(t.tablename))::regclass AND c.contype = 'p')
        ORDER BY 1""",
    "fk_sin_indice": """
        SELECT c.conrelid::regclass::text AS tabla, c.conname,
               (SELECT string_agg(a.attname, ',' ORDER BY k.ord) FROM unnest(c.conkey) WITH ORDINALITY k(attnum, ord)
                  JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.attnum) AS columnas
        FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
        WHERE c.contype = 'f' AND n.nspname = 'public'
          AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = c.conrelid
                          AND (i.indkey::int2[])[0:cardinality(c.conkey) - 1] = c.conkey)
        ORDER BY 1, 2""",
    "indices_duplicados": """
        SELECT indrelid::regclass::text, array_agg(indexrelid::regclass::text ORDER BY indexrelid::regclass::text)
        FROM pg_index WHERE indrelid::regclass::text NOT LIKE 'pg_%'
        GROUP BY indrelid, indkey, indpred::text, indexprs::text HAVING count(*) > 1""",
    "empresa_sin_indice_inicial": """
        SELECT t.tablename FROM pg_tables t
        WHERE t.schemaname = 'public'
          AND EXISTS (SELECT 1 FROM information_schema.columns col WHERE col.table_schema = 'public' AND col.table_name = t.tablename AND col.column_name = 'empresa_id')
          AND NOT EXISTS (SELECT 1 FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = (i.indkey::int2[])[0]
                          WHERE i.indrelid = ('public.' || quote_ident(t.tablename))::regclass AND a.attname = 'empresa_id')
        ORDER BY 1""",
    "sin_empresa": """
        SELECT t.tablename FROM pg_tables t
        WHERE t.schemaname = 'public' AND t.tablename NOT IN ('schema_migrations')
          AND NOT EXISTS (SELECT 1 FROM information_schema.columns col WHERE col.table_schema = 'public' AND col.table_name = t.tablename AND col.column_name = 'empresa_id')
        ORDER BY 1""",
    "dinero_tipo_dudoso": """
        SELECT table_name, column_name, data_type FROM information_schema.columns
        WHERE table_schema = 'public' AND (column_name LIKE '%\\_clp' OR column_name LIKE 'monto%' OR column_name LIKE 'precio%' OR column_name LIKE 'costo%')
          AND data_type IN ('real', 'double precision', 'text', 'character varying', 'money') ORDER BY 1, 2""",
    "timestamp_sin_zona": """
        SELECT table_name, column_name FROM information_schema.columns
        WHERE table_schema = 'public' AND data_type = 'timestamp without time zone' ORDER BY 1, 2""",
    "estado_sin_check": """
        SELECT c.table_name, c.column_name FROM information_schema.columns c
        WHERE c.table_schema = 'public' AND c.data_type IN ('text', 'character varying')
          AND (c.column_name IN ('estado', 'tipo', 'modo', 'rol', 'origen', 'medio', 'canal') OR c.column_name LIKE 'estado\\_%')
          AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.contype = 'c' AND k.conrelid = ('public.' || quote_ident(c.table_name))::regclass
                          AND pg_get_constraintdef(k.oid) LIKE '%' || c.column_name || '%')
        ORDER BY 1, 2""",
    "rls": "SELECT count(*) FILTER (WHERE relrowsecurity), count(*) FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace",
    "mas_grandes": """
        SELECT relname, n_live_tup, pg_size_pretty(pg_total_relation_size(relid)), seq_scan, idx_scan
        FROM pg_stat_user_tables ORDER BY pg_total_relation_size(relid) DESC LIMIT 12""",
    "indices_sin_uso": """
        SELECT s.relname, s.indexrelname, pg_size_pretty(pg_relation_size(s.indexrelid))
        FROM pg_stat_user_indexes s JOIN pg_index i ON i.indexrelid = s.indexrelid
        WHERE s.idx_scan = 0 AND NOT i.indisunique AND NOT i.indisprimary ORDER BY pg_relation_size(s.indexrelid) DESC LIMIT 15""",
}


def main() -> int:
    dsn = next(a for a in sys.argv[1:] if a.startswith("postgres"))
    salida = {}
    with psycopg.connect(dsn) as c:
        for nombre, sql in CONSULTAS.items():
            salida[nombre] = [list(map(str, f)) for f in c.execute(sql).fetchall()]
    if "--json" in sys.argv:
        open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8").write(json.dumps(salida, ensure_ascii=False, indent=1))
    r = salida["resumen"][0]
    print(f"{r[0]} tablas · {r[1]} índices · {r[2]} claves foráneas · {r[3]} CHECK · base {r[4]}")
    rls = salida["rls"][0]
    print(f"seguridad a nivel de fila: {rls[0]} de {rls[1]} tablas")
    for nombre in ("sin_pk", "fk_sin_indice", "indices_duplicados", "empresa_sin_indice_inicial", "sin_empresa", "dinero_tipo_dudoso",
                   "timestamp_sin_zona", "estado_sin_check"):
        filas = salida[nombre]
        print(f"\n{nombre}: {len(filas)}")
        for f in filas[:25]:
            print("  ", " · ".join(f))
        if len(filas) > 25:
            print(f"   … y {len(filas) - 25} más")
    print("\nmás grandes:")
    for f in salida["mas_grandes"]:
        print("  ", " · ".join(f))
    print(f"\níndices sin uso (en esta base de demo, poco confiable): {len(salida['indices_sin_uso'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
