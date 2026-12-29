#!/usr/bin/env python3
"""Exporta el contrato de la API: docs/api/openapi.json (OpenAPI 3.1) y docs/api/REFERENCIA.md.

Uso:  python scripts/exportar_openapi.py          # reescribe los dos archivos
      python scripts/exportar_openapi.py --revisar  # sale con 1 si están desactualizados (lo usa verificar.sh)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
DESTINO = RAIZ / "docs" / "api"


def _tipo(esq: dict, comps: dict) -> str:
    if not esq:
        return "cualquiera"
    if "$ref" in esq:
        return esq["$ref"].rsplit("/", 1)[-1]
    for clave in ("anyOf", "oneOf"):
        if clave in esq:
            return " \\| ".join(sorted({_tipo(x, comps) for x in esq[clave]}))
    t = esq.get("type", "cualquiera")
    if t == "array":
        return f"lista de {_tipo(esq.get('items', {}), comps)}"
    extra = []
    if "enum" in esq:
        extra.append("uno de: " + ", ".join(f"`{v}`" for v in esq["enum"]))
    if "format" in esq:
        extra.append(esq["format"])
    for k, n in (("minLength", "mín. largo"), ("maxLength", "máx. largo"), ("minimum", "mín."), ("maximum", "máx."),
                 ("pattern", "patrón")):
        if k in esq:
            extra.append(f"{n} {esq[k]}")
    return str(t) + (f" ({'; '.join(extra)})" if extra else "")


def _campos(esq: dict, comps: dict, profundidad: int = 0) -> list[tuple[str, str, bool, str]]:
    if "$ref" in esq:
        esq = comps.get(esq["$ref"].rsplit("/", 1)[-1], {})
    for clave in ("anyOf", "oneOf"):
        if clave in esq:
            elegido = next((x for x in esq[clave] if x.get("type") != "null"), {})
            return _campos(elegido, comps, profundidad)
    props = esq.get("properties", {})
    req = set(esq.get("required", []))
    filas = []
    for nombre, p in props.items():
        desc = (p.get("description") or p.get("title") or "").replace("\n", " ")
        if "default" in p:
            desc = (desc + f" Por defecto `{json.dumps(p['default'], ensure_ascii=False)}`.").strip()
        filas.append((nombre, _tipo(p, comps), nombre in req, desc))
    return filas


def _esquema_json(op: dict) -> dict:
    cuerpo = (op.get("requestBody") or {}).get("content", {})
    for tipo in ("application/json", "multipart/form-data", "application/x-www-form-urlencoded"):
        if tipo in cuerpo:
            return cuerpo[tipo].get("schema", {})
    return {}


def referencia(esquema: dict) -> str:
    comps = esquema.get("components", {}).get("schemas", {})
    por_tag: dict[str, list] = {}
    for ruta, metodos in sorted(esquema["paths"].items()):
        for metodo, op in metodos.items():
            por_tag.setdefault((op.get("tags") or ["Otros"])[0], []).append((ruta, metodo.upper(), op))
    descripciones = {t["name"]: t["description"] for t in esquema.get("tags", [])}
    total = sum(len(v) for v in por_tag.values())
    out = [
        "# Referencia de la API (generada)", "",
        f"> Generado desde el código por `scripts/exportar_openapi.py` · versión {esquema['info']['version']} · "
        f"OpenAPI {esquema['openapi']} · **{total} operaciones**. No editar a mano: el contrato máquina-legible es "
        "[`openapi.json`](openapi.json). La explicación de cómo opera la plataforma está en "
        "[`../manual/COMO_OPERA.md`](../manual/COMO_OPERA.md).", "",
        "Convenciones: 🔒 sesión (cookie `sid`) · 🔑 token de servicio del borde (Bearer) · ✍️ firma HMAC del cuerpo · 🌐 sin autenticación. Las mutaciones llevan `Idempotency-Key`. "
        "Los permisos finos (rol y sucursal) los aplica el servidor; esta referencia no los lista porque dependen del rol de cada sesión.", "",
        "## Índice", "",
    ]
    for tag in sorted(por_tag):
        ancla = tag.lower().replace(" ", "-").replace("/", "").replace("(", "").replace(")", "")
        out.append(f"- [{tag}](#{ancla}) — {len(por_tag[tag])} operaciones")
    for tag in sorted(por_tag):
        out += ["", f"## {tag}", "", descripciones.get(tag, ""), ""]
        for ruta, metodo, op in por_tag[tag]:
            seg = op.get("security") or []
            nombre_seg = next(iter(seg[0])) if seg else ""
            candado = {"cookieSesion": "🔒", "bearerServicio": "🔑", "firmaHmacPasarelas": "✍️", "firmaHmacGetnet": "✍️"}.get(nombre_seg, "🌐")
            out += [f"### {candado} `{metodo} {ruta}`", "", op.get("summary", ""), ""]
            desc = (op.get("description") or "").strip()
            if desc and desc != op.get("summary"):
                out += [desc, ""]
            params = op.get("parameters", [])
            if params:
                out += ["| Parámetro | En | Tipo | Obligatorio | Descripción |", "|---|---|---|---|---|"]
                for p in params:
                    out.append(f"| `{p['name']}` | {p['in']} | {_tipo(p.get('schema', {}), comps)} | "
                               f"{'sí' if p.get('required') else 'no'} | {(p.get('description') or '').replace(chr(10), ' ')} |")
                out.append("")
            campos = _campos(_esquema_json(op), comps)
            if campos:
                out += ["**Cuerpo**", "", "| Campo | Tipo | Obligatorio | Descripción |", "|---|---|---|---|"]
                out += [f"| `{n}` | {t} | {'sí' if r else 'no'} | {d} |" for n, t, r, d in campos]
                out.append("")
            codigos = ", ".join(sorted(op.get("responses", {})))
            out += [f"Respuestas: {codigos}", ""]
    return "\n".join(out).rstrip() + "\n"


def generar() -> tuple[str, str]:
    from servicio.aplicacion import crear_app

    esquema = crear_app().openapi()
    texto = json.dumps(esquema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return texto, referencia(esquema)


def main() -> int:
    texto, ref = generar()
    destinos = {DESTINO / "openapi.json": texto, DESTINO / "REFERENCIA.md": ref}
    if "--revisar" in sys.argv:
        viejos = [p.name for p, t in destinos.items() if not p.exists() or p.read_text(encoding="utf-8").replace("\r\n", "\n") != t]
        if viejos:
            print("Contrato desactualizado:", ", ".join(viejos), "→ ejecuta scripts/exportar_openapi.py")
            return 1
        print("Contrato de la API al día.")
        return 0
    DESTINO.mkdir(parents=True, exist_ok=True)
    for p, t in destinos.items():
        p.write_text(t, encoding="utf-8", newline="\n")
        print("escrito", p.relative_to(RAIZ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
