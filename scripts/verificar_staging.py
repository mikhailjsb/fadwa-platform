#!/usr/bin/env python3
"""Verificación de un ambiente desplegado (staging) sin credenciales ni escritura: solo peticiones públicas.

Comprueba que la API y el front responden, que la versión es la esperada y que las rutas añadidas existen (responden 401
«pide sesión» y no 404 «no está desplegada»). No sustituye al E2E con sesión: dice si el despliegue es el que se cree.

Uso:  python scripts/verificar_staging.py --api https://... --front https://... [--version 0.12.0]
Sale con código 1 si algo falla.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
# (método, ruta, estado esperado): 401 = existe y exige sesión.
RUTAS_API = (
    ("GET", "/readiness", 200),
    ("GET", "/cafeteria/mercado/posicion", 401),
    ("GET", "/cafeteria/mercado/vigilancia/estado", 401),
    ("POST", "/cafeteria/mercado/vigilancia/ejecutar", 401),
    ("POST", "/cafeteria/mercado/fuentes/aprobar-descubiertas", 401),
    ("GET", "/cafeteria/mercado/competidores/X/actividad", 401),
    ("GET", "/cafeteria/mercado/radar/resumen", 401),
    ("GET", "/cafeteria/mercado/radar/decisiones", 401),
    ("POST", "/cafeteria/mercado/radar/decisiones/generar", 401),
    ("POST", "/cafeteria/mercado/radar/panel-chillan/sembrar", 401),
    ("POST", "/cafeteria/mercado/radar/captura/texto", 401),
    ("GET", "/cafeteria/fidelizacion/socios/exportar.csv", 401),
    ("GET", "/cafeteria/fidelizacion/vencimientos/estado", 401),
    ("POST", "/cafeteria/sucursales/X/salon/mesas/eliminar", 401),
    ("DELETE", "/cafeteria/sucursales/X/salon/mesas/M1", 401),
    ("GET", "/cafeteria/mercado/fuentes/X/vista-previa", 401),
    ("GET", "/cafeteria/productos/X/variantes/Y/receta", 401),
    ("PUT", "/cafeteria/productos/X/variantes/Y/receta", 401),
    ("GET", "/cafeteria/modificadores", 401),
    ("GET", "/cafeteria/cierre/turnos/X", 401),
    ("GET", "/cafeteria/cierre/S/titulares", 401),
    ("POST", "/cafeteria/cierre/turnos/X/leer-voucher", 401),
    ("GET", "/cafeteria/cierre/lectura-voucher", 401),
    ("PUT", "/cafeteria/cierre/titulares/fundacion", 401),
    ("PUT", "/cafeteria/cierre/productos/X/titular", 401),
    ("GET", "/cafeteria/cierre/S/terceros", 401),
    ("PUT", "/cafeteria/cierre/turnos/X/partidas", 401),
    ("POST", "/cafeteria/cierre/turnos/X/evidencias", 401),
    ("GET", "/cafeteria/cierre/S/propinas", 401),
    ("PUT", "/cafeteria/cierre/plantillas/cierre", 401),
    ("PUT", "/cafeteria/modificadores/X", 401),
)


def consultar(url: str, metodo: str = "GET", espera: float = 15.0) -> tuple[int, bytes]:
    req = urllib.request.Request(url, method=metodo, data=b"{}" if metodo == "POST" else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "fadwa-verificar-staging/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=espera) as r:
            return r.status, r.read(65536)
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, b""


def verificar(api: str, front: str | None, version: str | None, consulta=consultar) -> list[tuple[bool, str]]:
    api = api.rstrip("/")
    version = version or (RAIZ / "VERSION").read_text(encoding="utf-8").strip()
    r: list[tuple[bool, str]] = []
    estado, cuerpo = consulta(f"{api}/version")
    try:
        publicada = json.loads(cuerpo or b"{}").get("version")
    except ValueError:
        publicada = None
    r.append((estado == 200 and publicada == version, f"versión de la API: {publicada or 'sin respuesta'} (esperada {version})"))
    for metodo, ruta, esperado in RUTAS_API:
        estado, _ = consulta(f"{api}{ruta}", metodo)
        r.append((estado == esperado, f"{metodo} {ruta} -> {estado or 'sin respuesta'} (esperado {esperado})"))
    if front:
        estado, _ = consulta(f"{front.rstrip('/')}/login")
        r.append((estado == 200, f"front /login -> {estado or 'sin respuesta'} (esperado 200)"))
    return r


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--api", required=True)
    a.add_argument("--front")
    a.add_argument("--version", help="por defecto, el archivo VERSION del repositorio")
    args = a.parse_args(argv)
    resultados = verificar(args.api, args.front, args.version)
    for ok, texto in resultados:
        print(("OK    " if ok else "FALLA ") + texto)
    fallas = sum(1 for ok, _ in resultados if not ok)
    print(f"\n{len(resultados) - fallas} de {len(resultados)} comprobaciones correctas" + ("" if not fallas else f"; {fallas} fallan"))
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
