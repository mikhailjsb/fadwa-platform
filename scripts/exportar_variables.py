#!/usr/bin/env python3
"""Genera docs/api/VARIABLES.md: cada variable de entorno que el servicio lee, su valor por defecto y dónde se usa.

Se extrae con `ast` de `servicio/` (no a mano), así no puede quedar desactualizada. `--revisar` falla si cambió.
"""
from __future__ import annotations

import ast
import re
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "docs" / "api" / "VARIABLES.md"
SECRETA = re.compile(r"(KEY|SECRET|TOKEN|CLAVE|PASSWORD|DATABASE_URL|VAPID_PRIVATE|SMTP_USUARIO)", re.I)
GRUPOS = (
    ("Base de datos", ("DATABASE", "DEMO_PG")),
    ("Sesión, cookies y CORS", ("COOKIE", "ORIGEN", "SESSION", "FRONT_URL", "BACKEND_URL", "MFA", "ADMIN", "SUPER_ADMIN", "GOOGLE_CLIENT", "GOOGLE_REDIRECT")),
    ("API pública y borde", ("PUBLIC", "EDGE", "MESA_QR", "RECAPTCHA", "PUBLICO")),
    ("Empresa", ("EMPRESA",)),
    ("Pasarelas e integraciones", ("PASARELAS", "GETNET", "SII", "NUBOX", "INTEGRACION", "OUTBOX", "WEBHOOK")),
    ("Notificaciones", ("VAPID", "SMTP", "AVISO", "WHATSAPP", "SECURITY_ALERT")),
    ("Visión y modelos de IA", ("VISION", "GEMINI", "MODELO", "AGENTE", "OPENAI")),
    ("Inteligencia comercial", ("MERCADO", "HIKER", "OSINT", "GOOGLE_PLACE", "RAILPACK", "INTELIGENCIA", "RADAR", "VIGILANCIA")),
    ("Procesos de fondo y despliegue", ("TAREAS", "MIGRAR", "VERCEL", "RAILWAY", "PORT", "SERVICIO", "APP_ENV", "INVENTARIO", "FIDELIZACION", "AVISOS")),
)


def _nombre(nodo) -> str | None:
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{2,}", nodo.value):
        return nodo.value
    return None


def _defecto(nodo) -> str:
    if nodo is None:
        return "sin valor (apagada o vacía)"
    try:
        valor = ast.literal_eval(nodo)
    except Exception:
        return "calculado"
    return f"`{valor}`" if valor not in ("", None) else "vacío"


def extraer() -> dict[str, dict]:
    datos: dict[str, dict] = defaultdict(lambda: {"defecto": "sin valor (apagada o vacía)", "usos": set()})
    for archivo in sorted((RAIZ / "servicio").rglob("*.py")):
        if "tests" in archivo.parts or "__pycache__" in archivo.parts:
            continue
        rel = archivo.relative_to(RAIZ).as_posix()
        arbol = ast.parse(archivo.read_text(encoding="utf-8"))
        padre = {hijo: p for p in ast.walk(arbol) for hijo in ast.iter_child_nodes(p)}
        for n in ast.walk(arbol):
            nombre = defecto = None
            if isinstance(n, ast.Call) and n.args:
                f = n.func
                es = (isinstance(f, ast.Attribute) and f.attr in ("get", "getenv") and
                      (ast.unparse(f.value) in ("os.environ", "os") ))
                if es:
                    nombre = _nombre(n.args[0])
                    defecto = n.args[1] if len(n.args) > 1 else None
            elif isinstance(n, ast.Subscript) and ast.unparse(n.value) == "os.environ":
                nombre = _nombre(n.slice)
            if nombre and defecto is None:
                # `os.environ.get("X") or "valor"`: el valor por defecto va en el `or` que envuelve la lectura.
                actual = n
                while actual in padre and isinstance(padre[actual], (ast.Call, ast.Attribute, ast.BoolOp, ast.Tuple)):
                    actual = padre[actual]
                    if isinstance(actual, ast.BoolOp) and isinstance(actual.op, ast.Or):
                        lit = [v for v in actual.values if isinstance(v, ast.Constant) and v.value not in ("", None)]
                        if lit:
                            defecto = lit[0]
                            break
            if nombre and nombre != "PYTEST_CURRENT_TEST":
                d = datos[nombre]
                d["usos"].add(rel)
                if defecto is not None and d["defecto"].startswith("sin valor"):
                    d["defecto"] = _defecto(defecto)
    return datos


def generar() -> str:
    datos = extraer()
    por_grupo: dict[str, list[str]] = defaultdict(list)
    for nombre in sorted(datos):
        grupo = next((g for g, pref in GRUPOS if any(nombre.startswith(p) for p in pref)), "Otras")
        por_grupo[grupo].append(nombre)
    sal = ["# Variables de entorno (generado)", "",
           "> Generado por `scripts/exportar_variables.py` leyendo `servicio/` con `ast`: es lo que el código **realmente** lee. "
           "No editar a mano. 🔐 = secreta: solo en el servidor, nunca en el repo, en un log ni en el front. "
           "`NEXT_PUBLIC_*` son del front y sí viajan al navegador (ver `frontend/`).", "",
           f"**{len(datos)} variables.** El .env de ejemplo (`.env.example`) trae solo las de uso habitual.", ""]
    for grupo in [g for g, _ in GRUPOS] + ["Otras"]:
        nombres = por_grupo.get(grupo)
        if not nombres:
            continue
        sal += [f"## {grupo}", "", "| Variable | | Por defecto | Se lee en |", "|---|---|---|---|"]
        for nombre in nombres:
            d = datos[nombre]
            usos = ", ".join(f"`{u}`" for u in sorted(d["usos"])[:3]) + (" …" if len(d["usos"]) > 3 else "")
            sal.append(f"| `{nombre}` | {'🔐' if SECRETA.search(nombre) else ''} | {d['defecto']} | {usos} |")
        sal.append("")
    return "\n".join(sal).rstrip() + "\n"


def main() -> int:
    texto = generar()
    if "--revisar" in sys.argv:
        ok = DESTINO.exists() and DESTINO.read_text(encoding="utf-8").replace("\r\n", "\n") == texto
        print("Variables al día." if ok else "VARIABLES.md desactualizado → ejecuta scripts/exportar_variables.py")
        return 0 if ok else 1
    DESTINO.write_text(texto, encoding="utf-8", newline="\n")
    print("escrito", DESTINO.relative_to(RAIZ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
