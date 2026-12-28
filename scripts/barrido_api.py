"""Barrido de la API en vivo: inicia sesión con cada usuario de demo y pide TODAS las rutas GET sin parámetros de ruta.

Reporta cualquier 5xx (error del servidor) y las lentas (> 1,5 s). Uso:
    python scripts/demo_local.py &            # API de demo en :8000
    FADWA_SIN_ENV=1 python scripts/barrido_api.py [http://127.0.0.1:8000]
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("FADWA_SIN_ENV", "1")
import demo_local  # noqa: E402
from servicio import totp  # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
USUARIOS = ["cajera", "cocina", "bodega", "administra", "compras", "gerente", "supervisora"]
LENTA_S = 1.5


def sesion(usuario: str) -> httpx.Client:
    c = httpx.Client(base_url=BASE, timeout=60, headers={"Origin": os.environ.get("ORIGEN_FRONT", "http://127.0.0.1:3002").split(",")[0]})
    r = c.post("/sesion", json={"usuario": usuario, "clave": demo_local.DEMO_CLAVE})
    if r.status_code == 401 and "totp" in r.text:
        r = c.post("/sesion", json={"usuario": usuario, "clave": demo_local.DEMO_CLAVE, "totp": totp.codigo(demo_local.DEMO_TOTP)})
    if r.status_code != 200:
        raise SystemExit(f"no pude iniciar sesión como {usuario}: {r.status_code} {r.text[:120]}")
    return c


def main() -> int:
    esquema = httpx.get(f"{BASE}/openapi.json", timeout=30).json()
    rutas = [p for p, ops in esquema["paths"].items() if "get" in ops and "{" not in p]
    sucursales = {}
    malos, lentos, total = [], [], 0
    for u in USUARIOS:
        try:
            c = sesion(u)
        except SystemExit as e:
            print(e); continue
        yo = c.get("/cafeteria/yo").json()
        suc = (yo.get("sucursales") or [{}])[0].get("sucursal_id", "")
        for p in rutas:
            params = {}
            for prm in esquema["paths"][p]["get"].get("parameters", []):
                if prm.get("in") == "query" and prm.get("required"):
                    n = prm["name"]
                    params[n] = suc if "sucursal" in n else ("2026-12" if "mes" in n else "x")
            t0 = time.perf_counter()
            try:
                r = c.get(p, params=params)
            except httpx.HTTPError as e:
                malos.append((u, p, f"excepción {type(e).__name__}")); continue
            dt = time.perf_counter() - t0
            total += 1
            if r.status_code == 503 and "configurado" in r.text:
                continue                      # integración sin configurar en la demo: no es un error
            if r.status_code >= 500:
                malos.append((u, p, f"{r.status_code} {r.text[:140]}"))
            elif dt > LENTA_S:
                lentos.append((u, p, f"{dt:.1f} s"))
    print(f"{total} consultas ({len(rutas)} rutas × {len(USUARIOS)} usuarios)")
    print(f"\n5xx: {len(malos)}")
    for m in sorted(set((p, d) for _, p, d in malos)): print("  ", *m)
    print(f"\nlentas (> {LENTA_S} s): {len(lentos)}")
    for m in sorted(set(lentos), key=lambda x: -float(x[2].split()[0]))[:15]: print("  ", *m)
    return 1 if malos else 0


if __name__ == "__main__":
    raise SystemExit(main())
