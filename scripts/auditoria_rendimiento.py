#!/usr/bin/env python3
"""Auditoría de rendimiento de la API en vivo: cada ruta GET, cada usuario de la demo.

Mide por petición (lee `Server-Timing`, que la API emite con MEDIR_RESPUESTA=1): consultas SQL, tiempo en base,
tiempo total y bytes de respuesta, con 1 llamada fría y 4 tibias. Sospechosos: N+1 (muchas consultas), lentas,
pesadas, sin compresión y respuestas repetidas.

    DEMO_PG=postgresql://postgres@localhost:55432/postgres MEDIR_RESPUESTA=1 DEMO_PORT=8123 DEMO_BASE=fadwa_audit python scripts/demo_local.py &
    python scripts/auditoria_rendimiento.py http://127.0.0.1:8123 [--json salida.json]
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("FADWA_SIN_ENV", "1")
import demo_local  # noqa: E402
from servicio import totp  # noqa: E402

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8000")
USUARIOS = ["gerente", "administra", "compras", "bodega", "cajera", "cocina", "supervisora"]
TIBIAS = 4
_ST = re.compile(r'db;dur=([\d.]+);desc="(\d+) consultas", total;dur=([\d.]+)')


def sesion(usuario: str) -> httpx.Client:
    c = httpx.Client(base_url=BASE, timeout=90, headers={"Origin": os.environ.get("ORIGEN_FRONT", "http://127.0.0.1:3002").split(",")[0],
                                                          "Accept-Encoding": "gzip"})
    r = c.post("/sesion", json={"usuario": usuario, "clave": demo_local.DEMO_CLAVE})
    if r.status_code == 401 and "totp" in r.text:
        r = c.post("/sesion", json={"usuario": usuario, "clave": demo_local.DEMO_CLAVE, "totp": totp.codigo(demo_local.DEMO_TOTP)})
    if r.status_code != 200:
        raise SystemExit(f"no pude iniciar sesión como {usuario}: {r.status_code}")
    return c


def medir(c: httpx.Client, ruta: str, params: dict) -> dict | None:
    r = c.get(ruta, params=params)
    m = _ST.search(r.headers.get("server-timing", ""))
    if not m:
        return None
    return {"estado": r.status_code, "db_ms": float(m[1]), "consultas": int(m[2]), "ms": float(m[3]), "bytes": len(r.content),
            "comprimida": "content-encoding" in r.headers, "huella": hash(r.content)}


def main() -> int:
    esquema = httpx.get(f"{BASE}/openapi.json", timeout=30).json()
    rutas = [p for p, ops in esquema["paths"].items() if "get" in ops and "{" not in p]
    mejores: dict[str, dict] = {}
    for u in USUARIOS:
        c = sesion(u)
        suc = ((c.get("/cafeteria/yo").json().get("sucursales") or [{}])[0]).get("sucursal_id", "")
        for p in rutas:
            params = {}
            for prm in esquema["paths"][p]["get"].get("parameters", []):
                if prm.get("in") == "query" and prm.get("required"):
                    n = prm["name"]
                    params[n] = suc if "sucursal" in n else ("2026-12" if "mes" in n else "x")
            try:
                fria = medir(c, p, params)
            except httpx.HTTPError:
                continue
            if not fria or fria["estado"] != 200:
                continue
            tibias = [medir(c, p, params) for _ in range(TIBIAS)]
            tibias = [t for t in tibias if t]
            if not tibias:
                continue
            fila = {"ruta": p, "usuario": u, "consultas": fria["consultas"],
                    "consultas_tibia": int(statistics.median(t["consultas"] for t in tibias)),
                    "frio_ms": fria["ms"], "ms": statistics.median(t["ms"] for t in tibias),
                    "db_ms": statistics.median(t["db_ms"] for t in tibias), "bytes": fria["bytes"],
                    "comprimida": fria["comprimida"], "repetida": len({t["huella"] for t in tibias}) == 1}
            previa = mejores.get(p)
            if previa is None or fila["bytes"] > previa["bytes"]:
                mejores[p] = fila
    filas = sorted(mejores.values(), key=lambda f: -f["ms"])
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    n = len(filas)
    ms = sorted(f["ms"] for f in filas)
    print(f"{n} rutas GET con 200 · p50 {ms[n // 2]:.0f} ms · p95 {ms[int(n * .95)]:.0f} ms · máx {ms[-1]:.0f} ms")
    print(f"consultas: mediana {statistics.median(f['consultas_tibia'] for f in filas):.0f} · máx {max(f['consultas_tibia'] for f in filas)}")
    print(f"bytes: total {sum(f['bytes'] for f in filas) / 1e6:.2f} MB · sin comprimir {sum(1 for f in filas if not f['comprimida'] and f['bytes'] > 1400)} rutas > 1,4 KB")
    print("\nTop 15 por tiempo:")
    for f in filas[:15]:
        print(f"  {f['ms']:7.0f} ms  db {f['db_ms']:6.0f}  {f['consultas_tibia']:4d} consultas  {f['bytes'] / 1024:7.1f} KB  {f['ruta']} ({f['usuario']})")
    print("\nTop 15 por consultas (N+1):")
    for f in sorted(filas, key=lambda f: -f["consultas_tibia"])[:15]:
        print(f"  {f['consultas_tibia']:4d} consultas  {f['ms']:7.0f} ms  {f['ruta']} ({f['usuario']})")
    print("\nTop 10 por peso:")
    for f in sorted(filas, key=lambda f: -f["bytes"])[:10]:
        print(f"  {f['bytes'] / 1024:7.1f} KB  {f['ruta']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
