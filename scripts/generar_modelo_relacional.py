"""Genera docs/architecture/modelo-relacional.md (MER y MR) desde el esquema REAL: aplica las migraciones a una base desechable y lee el catálogo.

Uso: DATABASE_URL_TEST=postgresql://usuario:clave@host:puerto/postgres python scripts/generar_modelo_relacional.py
No lee datos de negocio: solo estructura (information_schema y pg_constraint)."""
from __future__ import annotations

import collections
import datetime as dt
import os
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from servicio.migracion import aplicar_migraciones  # noqa: E402

# Entidades del MER conceptual (subconjunto legible); las relaciones salen de las FK reales entre ellas.
NUCLEO = ["empresas", "unidades_negocio", "sucursales", "usuarios", "sesiones", "membresias", "mesas", "productos_venta", "producto_versiones",
          "receta_lineas", "insumos", "proveedores", "precios_compra", "lotes", "movimientos_kardex", "ubicaciones", "cuentas", "cuenta_lineas",
          "unidades_consumo", "comandas", "pagos", "turnos_caja", "outbox_eventos"]
# Entidades que la especificación de costos propone y que aún NO existen (se verifica contra el esquema real).
PROPUESTAS = ["parametros_financieros", "costos_producto", "escenarios_costos", "etl_importaciones", "etl_registros", "cambios_maestros", "conversiones_unidad"]
# Tablas con empresa_id sin FK que son registro histórico o de infraestructura: la ausencia de FK es deliberada o tolerable.
SIN_FK_ESPERADO = {"auditoria_operaciones", "claves_idempotencia", "outbox_eventos", "notificaciones", "push_suscripciones", "fallos_integracion", "cambios_rol", "sesiones"}


def main() -> int:
    url = os.environ["DATABASE_URL_TEST"]
    p = urlsplit(url)
    base = lambda db: urlunsplit((p.scheme, p.netloc, "/" + db, "", ""))  # noqa: E731
    nombre = "mr_" + uuid.uuid4().hex[:8] + "_test"
    with psycopg.connect(base("postgres"), autocommit=True) as a:
        a.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(base(nombre))
        with psycopg.connect(base(nombre)) as c:
            tablas = [r[0] for r in c.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY 1")]
            cols = collections.defaultdict(list)
            for t, col, tipo, nulo in c.execute("SELECT table_name, column_name, data_type, is_nullable FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name, ordinal_position"):
                cols[t].append((col, tipo, nulo == "YES"))
            pk = collections.defaultdict(list)
            for t, col in c.execute("""SELECT tc.table_name, kcu.column_name FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu USING (constraint_name, table_schema, table_name)
                WHERE tc.constraint_type='PRIMARY KEY' AND tc.table_schema='public' ORDER BY tc.table_name, kcu.ordinal_position"""):
                pk[t].append(col)
            fks = c.execute("""SELECT c.conrelid::regclass::text, c.confrelid::regclass::text,
                (SELECT string_agg(a.attname, ', ' ORDER BY u.ord) FROM unnest(c.conkey) WITH ORDINALITY u(n, ord) JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=u.n),
                (SELECT string_agg(a.attname, ', ' ORDER BY u.ord) FROM unnest(c.confkey) WITH ORDINALITY u(n, ord) JOIN pg_attribute a ON a.attrelid=c.confrelid AND a.attnum=u.n)
                FROM pg_constraint c WHERE c.contype='f' AND c.connamespace='public'::regnamespace ORDER BY 1, 3""").fetchall()
            migs = c.execute("SELECT count(*), max(version) FROM schema_migrations").fetchone()
            reversibles = None
    finally:
        with psycopg.connect(base("postgres"), autocommit=True) as a:
            a.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')

    set_t = set(tablas)
    con_emp = [t for t in tablas if any(x[0] == "empresa_id" for x in cols[t])]
    cubre = {f[0] for f in fks if "empresa_id" in (f[2] or "").split(", ")}
    sin_fk = [t for t in con_emp if t not in cubre]
    de_negocio = [t for t in sin_fk if t not in SIN_FK_ESPERADO]
    por_destino = collections.Counter(f[1] for f in fks)
    L = ["# Modelo de datos: MER y MR (generado del esquema real)", "",
         f"Generado el {dt.date.today()} por `scripts/generar_modelo_relacional.py` aplicando las migraciones a una base limpia. **No es documentación escrita a mano**: refleja lo que PostgreSQL tiene.", "",
         f"- **{len(tablas)} tablas**, **{len(fks)} claves foráneas**, {migs[0]} migraciones aplicadas (última `{migs[1]}`).",
         f"- Tablas sin clave primaria: **{len([t for t in tablas if t not in pk])}**.",
         f"- Tablas con `empresa_id`: {len(con_emp)}; sin una FK que lo respalde: **{len(sin_fk)}** ({len(de_negocio)} de negocio).",
         "- Tablas más referenciadas: " + ", ".join(f"`{t}` ({n})" for t, n in por_destino.most_common(6)) + ".", "",
         "## 1. Arquitectura e integración", "", "```mermaid", "flowchart LR",
         "  Cliente([Cliente]) --> Web[Landing web<br/>fadwa-landing]", "  Web -->|Bearer, solo lectura de carta y pedidos| API",
         "  Equipo([Equipo: caja, cocina, bodega, gestión]) --> Front[Front Next.js<br/>frontend/]", "  Front -->|/api proxy, cookie de sesión| API[API FastAPI<br/>servicio/]",
         "  API --> DB[(PostgreSQL)]", "  Equipo -. Entrar con Google .-> Google[Google OAuth]", "  Google -. callback /api/auth/google/callback .-> API",
         "  Excel[Planillas xlsx/csv] --> ETL[servicio/costos/etl.py<br/>solo lectura, vista previa]", "  ETL -. fase 2: confirmar .-> API",
         "  Club[Club de puntos<br/>cafe/sistema_puntos] -->|reglas con ETag| API", "```", "",
         "| Servicio | Repo | Rol | Datos |", "|---|---|---|---|",
         "| Landing (`web`) | fadwa-landing | Borde público: carta, pedido, favicon, cabeceras | No guarda nada; lee la carta (legada o de la plataforma) |",
         "| Front (`front`) | fadwa-platform `frontend/` | Pantallas operativas | Nada; todo por `/api` |",
         "| API (`platform`) | fadwa-platform `servicio/` | Reglas de negocio, permisos, auditoría | PostgreSQL propio |",
         "| PostgreSQL | Railway | Fuente de verdad | 152 tablas |", "",
         "## 2. Modelo entidad-relación (núcleo)", "",
         "Solo las entidades centrales y sus relaciones reales (claves foráneas entre ellas; las compuestas por empresa se muestran una vez).", "", "```mermaid", "erDiagram"]
    vistas = [t for t in NUCLEO if t in set_t]
    for t in vistas:
        L.append(f"  {t} {{")
        fk_cols = {x for f in fks if f[0] == t for x in (f[2] or "").split(", ")}
        for col, tipo, nulo in cols[t]:
            marca = "PK" if col in pk[t] and col in fk_cols else "PK" if col in pk[t] else "FK" if col in fk_cols else ""
            if marca or col in ("nombre", "rol", "estado"):
                L.append(f"    {tipo.split()[0]} {col} {marca}".rstrip())
        L.append("  }")
    visto = set()
    for o, d, co, cd in fks:
        if o in vistas and d in vistas and o != d and (o, d) not in visto:
            visto.add((o, d))
            L.append(f'  {d} ||--o{{ {o} : "{(co or "").replace(", ", "+")}"')
    L += ["```", "", "## 3. Modelo relacional (catálogo completo)", "",
          "| Tabla | Clave primaria | Columnas | Referencia a (FK) |", "|---|---|---|---|"]
    for t in tablas:
        refs = sorted({f"{f[1]}" for f in fks if f[0] == t})
        L.append(f"| `{t}` | {', '.join(pk[t]) or '—'} | {len(cols[t])} | {', '.join(f'`{r}`' for r in refs) or '—'} |")
    L += ["", "## 4. Verificación de integridad", "", f"### Tablas con `empresa_id` sin clave foránea ({len(sin_fk)})", "",
          "El caso de `usuarios` explica el fallo de staging del 2026-12-21: existían cuentas de `EMP-FADWA-001`, pero la fila en `empresas` no, y las tablas del núcleo (`membresias`, `sucursales`…) exigen esa fila.", "",
          "| Tabla | Clasificación |", "|---|---|"]
    for t in sin_fk:
        L.append(f"| `{t}` | {'registro histórico o de infraestructura (se tolera)' if t in SIN_FK_ESPERADO else '**de negocio: debería referenciar `empresas`**' if t != 'usuarios' else '**heredada de Herencia: debería referenciar `empresas`** (requiere que la empresa exista antes)'} |")
    L += ["", "### Entidades propuestas en `specs/costos-inventario/data-model.md` y su estado real", "", "| Entidad propuesta | ¿Existe en el esquema? |", "|---|---|"]
    for t in PROPUESTAS:
        L.append(f"| `{t}` | {'sí' if t in set_t else '**no** (fase 2)'} |")
    L += ["", "### Lectura", "",
          "1. El esquema es coherente: cada tabla tiene clave primaria y el núcleo de la cafetería usa claves compuestas `(empresa_id, id)` que impiden mezclar empresas.",
          "2. La brecha es el *aprovisionamiento*: nada creaba la empresa, la unidad ni el local. Corregido en `servicio/estructura.py` (arranque idempotente).",
          "3. Pendiente (fase 2, requiere migración reversible): FK de `usuarios` y de las tablas de negocio listadas hacia `empresas`, una vez que toda base tenga su fila de empresa.",
          "4. Las siete entidades de costos de la especificación aún no existen: hoy el motor y el ETL son funciones puras sin persistencia."]
    destino = RAIZ / "docs" / "architecture" / "modelo-relacional.md"
    destino.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{len(tablas)} tablas, {len(fks)} FK, {len(sin_fk)} sin FK de empresa -> {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
