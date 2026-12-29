"""Mide tiempo y cantidad de consultas SQL de las pantallas de Gestión con una carta realista (150 productos, 12 competidores).

Uso: DATABASE_URL_TEST=postgresql://… python scripts/perf_mercado.py [--productos 150]
Crea una base desechable, siembra datos sintéticos y reporta `consultas` y `ms` por operación. No toca ninguna base real.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from servicio.cafeteria.alerta_margen import AlertaMargen  # noqa: E402
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado  # noqa: E402
from servicio.cafeteria.radar_comercial import RadarComercial  # noqa: E402
from servicio.core.permisos import Actor, Membresia  # noqa: E402
from servicio.migracion import aplicar_migraciones  # noqa: E402

EMP, SUC = "EMP-PERF", "S1"


class Contador:
    """Envuelve la conexión y cuenta las consultas ejecutadas."""
    def __init__(self, c):
        self._c, self.n, self.sql = c, 0, {}
    def execute(self, *a, **k):
        self.n += 1
        clave = " ".join(str(a[0]).split())[:110] if a else "?"
        self.sql[clave] = self.sql.get(clave, 0) + 1
        return self._c.execute(*a, **k)
    def __getattr__(self, x):
        return getattr(self._c, x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--productos", type=int, default=150)
    args = ap.parse_args()
    base = os.environ["DATABASE_URL_TEST"]
    p = urlsplit(base)
    nombre = f"perf_{uuid.uuid4().hex[:8]}"
    admin_url = urlunsplit((p.scheme, p.netloc, "/postgres", "", ""))
    url = urlunsplit((p.scheme, p.netloc, "/" + nombre, "", ""))
    with psycopg.connect(admin_url, autocommit=True) as a:
        a.execute(f'CREATE DATABASE "{nombre}"')
    try:
        aplicar_migraciones(url)
        with psycopg.connect(url, autocommit=True) as c:
            c.execute("INSERT INTO empresas (id, rut, razon_social) VALUES (%s, '76000009-9', 'Perf') ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO unidades_negocio VALUES (%s, 'CAFETERIA', 'Fadwa') ON CONFLICT DO NOTHING", (EMP,))
            c.execute("INSERT INTO usuarios (id, empresa_id, nombre, rol, clave_hash) VALUES ('u-ger', %s, 'ger', 'caja', 'x')", (EMP,))
            c.execute("INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) VALUES (%s, %s, 'CAFETERIA', 'Centro', true) ON CONFLICT DO NOTHING", (EMP, SUC))
            for i in range(40):
                c.execute("INSERT INTO insumos VALUES (%s, %s, %s, 'g', NULL)", (EMP, f"i{i}", f"Insumo {i}"))
                c.execute("INSERT INTO precios_compra (empresa_id, insumo_id, costo_unitario_clp, origen, referencia, vigente_desde) VALUES (%s, %s, 5, 'factura', 'a', now() - interval '60 days')", (EMP, f"i{i}"))
                c.execute("INSERT INTO precios_compra (empresa_id, insumo_id, costo_unitario_clp, origen, referencia) VALUES (%s, %s, %s, 'factura', 'b')", (EMP, f"i{i}", Decimal(5 + i % 4)))
            for i in range(args.productos):
                pid = f"P{i}"
                c.execute("INSERT INTO productos_venta (empresa_id, id, nombre) VALUES (%s, %s, %s)", (EMP, pid, f"Producto {i} {'latte' if i % 3 == 0 else 'torta'}"))
                c.execute("INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por) VALUES (%s, %s, 1, %s, 'barra', 'u-ger')", (EMP, pid, 2500 + (i % 20) * 100))
                for k in range(3):
                    c.execute("INSERT INTO receta_lineas (empresa_id, producto_id, version, insumo_id, cantidad) VALUES (%s, %s, 1, %s, %s)", (EMP, pid, f"i{(i + k) % 40}", 20 + k))
                c.execute("INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible) VALUES (%s, %s, %s, 1, true)", (EMP, SUC, pid))
            actor = Actor(usuario_id="u-ger", membresias=(Membresia(empresa_id=EMP, sucursal_id=None, rol="gerencia"),)) if "membresias" in Actor.__dataclass_fields__ else None
            if actor is None:
                raise SystemExit("la firma de Actor cambió: ajusta scripts/perf_mercado.py")
            mi = InteligenciaMercado(c)
            admin = Actor(usuario_id="u-ger", membresias=(Membresia(empresa_id=EMP, sucursal_id=None, rol="administracion"),))
            for k in range(12):
                comp = mi.registrar_competidor(admin, EMP, f"Rival {k}", "cafeteria", "Chillán", url_publica=f"https://r{k}.example/carta", clave=f"k{k}")
                f = mi.registrar_fuente(admin, EMP, comp["competidor_id"], f"https://r{k}.example/carta", "manual", "Admin", "lic", uso_comercial=True,
                                        vigencia_hasta=date.today() + timedelta(days=300), clave=f"f{k}")
                mi.aprobar_fuente(actor, EMP, f["fuente_id"], "perf") if False else None

            print(f"{args.productos} productos, 40 insumos, 12 competidores")
            if os.environ.get("PERFIL"):
                import cProfile, pstats
                r = RadarComercial(c); r.paridad(actor, EMP, SUC)       # 1.ª: siembra el catálogo
                pr = cProfile.Profile(); pr.enable(); r.paridad(actor, EMP, SUC); pr.disable()
                pstats.Stats(pr).sort_stats("cumulative").print_stats(14)
                return
            for nombre_op, fn in (
                ("asegurar_catalogo 1.ª", lambda r: r.asegurar_catalogo_base(EMP)),
                ("asegurar_catalogo 2.ª", lambda r: r.asegurar_catalogo_base(EMP)),
                ("_carta_y_ventas", lambda r: r._carta_y_ventas(EMP, SUC)),
                ("paridad", lambda r: r.paridad(actor, EMP, SUC)),
                ("resumen (radar)", lambda r: r.resumen(actor, EMP, SUC)),
                ("alertas_de_costo", lambda r: AlertaMargen(r.c).alertas_de_costo(actor, EMP, SUC)),
                ("matriz", lambda r: r.matriz(actor, EMP, SUC)),
                ("temporada", lambda r: r.temporada_comercial(actor, EMP, SUC)),
                ("prediccion", lambda r: r.prediccion(actor, EMP, SUC)),
                ("oportunidades", lambda r: r.oportunidades(actor, EMP, SUC)),
                ("surtido", lambda r: r.surtido(actor, EMP, SUC)),
            ):
                cont = Contador(c)
                r = RadarComercial(cont)
                t0 = time.perf_counter()
                fn(r)
                ms = (time.perf_counter() - t0) * 1000
                print(f"{nombre_op:20s} consultas {cont.n:5d}   {ms:8.0f} ms")
                if os.environ.get("PERFIL_SQL") and cont.n > 50:
                    for sql, veces in sorted(cont.sql.items(), key=lambda x: -x[1])[:5]:
                        print(f"      {veces:5d} × {sql}")
    finally:
        with psycopg.connect(admin_url, autocommit=True) as a:
            a.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')


if __name__ == "__main__":
    main()
