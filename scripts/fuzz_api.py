"""Fuzz de formularios del servidor: manda cuerpos vacíos, con tipos equivocados y valores extremos a TODAS las rutas que escriben
(POST/PUT/PATCH/DELETE) y reporta cualquier 5xx: una entrada mala debe dar 4xx, nunca romper el servidor.

Usar SOLO contra una demo desechable (muta datos):  DEMO_BASE=fadwa_fuzz DEMO_PORT=8101 python scripts/demo_local.py &
    FADWA_SIN_ENV=1 python scripts/fuzz_api.py http://127.0.0.1:8101
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("FADWA_SIN_ENV", "1")
import demo_local  # noqa: E402
from servicio import totp  # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8101"
USUARIOS = ["gerente", "administra"]            # los que más rutas de escritura abren
CUERPOS = [None, {}, [], "x", {"motivo": 1, "monto": "abc", "cantidad": -5, "id": None}, {"nombre": "x" * 20000}, {"precio_clp": 1e308, "cantidad": 10**30},
           {"sucursal_id": "' OR 1=1 --", "texto": "<script>alert(1)</script>", "fecha": "ayer"}]
SALTAR = ("/sesion", "/auth/", "/cuenta/2fa", "/cuenta/clave", "/salud", "/publico", "/api/v1/public/webhooks")


def sesion(usuario: str) -> httpx.Client:
    c = httpx.Client(base_url=BASE, timeout=60, headers={"Origin": os.environ.get("ORIGEN_FRONT", "http://127.0.0.1:3002").split(",")[0]})
    r = c.post("/sesion", json={"usuario": usuario, "clave": demo_local.DEMO_CLAVE})
    if r.status_code == 401 and "totp" in r.text:
        r = c.post("/sesion", json={"usuario": usuario, "clave": demo_local.DEMO_CLAVE, "totp": totp.codigo(demo_local.DEMO_TOTP)})
    r.raise_for_status()
    return c


def main() -> int:
    esquema = httpx.get(f"{BASE}/openapi.json", timeout=30).json()
    malos: dict[tuple, str] = {}
    n = 0
    for u in USUARIOS:
        c = sesion(u)
        for ruta, ops in esquema["paths"].items():
            if ruta.startswith(SALTAR):
                continue
            for metodo in ("post", "put", "patch", "delete"):
                if metodo not in ops:
                    continue
                url = re.sub(r"\{[^}]+\}", "ID-INEXISTENTE", ruta)
                for cuerpo in CUERPOS:
                    try:
                        kw = {} if cuerpo is None else {"content": json.dumps(cuerpo), "headers": {"Content-Type": "application/json", "Idempotency-Key": "fuzz-" + str(n)}}
                        r = c.request(metodo.upper(), url, params={"sucursal_id": "CENTRO", "mes": "2026-12"}, **kw)
                    except httpx.HTTPError as e:
                        malos[(metodo.upper(), ruta)] = f"excepción {type(e).__name__}"; continue
                    n += 1
                    if r.status_code >= 500 and not (r.status_code == 503 and "configurado" in r.text):
                        malos[(metodo.upper(), ruta)] = f"{r.status_code} con cuerpo {json.dumps(cuerpo)[:50]} → {r.text[:100]}"
    print(f"{n} peticiones malintencionadas; 5xx distintos: {len(malos)}")
    for (m, r), d in sorted(malos.items()): print(f"  {m} {r}: {d}")
    return 1 if malos else 0


if __name__ == "__main__":
    raise SystemExit(main())
