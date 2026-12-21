"""Genera el dossier de aceptación v1.1 a partir de la matriz de trazabilidad.

Uso: python scripts/dossier_aceptacion.py [--run evidence/runs/<corrida>.json] [--out docs/control/DOSSIER_ACEPTACION_v1.1.md]

Solo lee: matriz, corrida del harness y archivos de evidencia. No decide la
aceptación (eso es del acta v1.1 de Gerencia); clasifica cada RF según lo que
se puede comprobar de forma mecánica:

  LISTO_PARA_FIRMA   pruebas citadas halladas en la corrida vigente (todas PASS) y evidencia existente
  CON_RESERVAS       cumple lo anterior pero depende de simulación, terceros o tiene notas pendientes
  NO_LISTO           alguna prueba citada no se encuentra, falla, o falta el archivo de evidencia
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESERVA = re.compile(r"simul|VT-0\d|sin proveedor|bloquead|pendiente(?! acta)(?! revisi)|no verificad|parcial|propuest", re.I)
TEST = re.compile(r"\btest_[A-Za-z0-9_]+\*?")


def ultima_corrida() -> Path:
    corridas = sorted(p for p in (ROOT / "evidence/runs").glob("2*_*.json"))
    return corridas[-1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    ap.add_argument("--out", default="docs/control/DOSSIER_ACEPTACION_v1.1.md")
    a = ap.parse_args()
    run_path = Path(a.run) if a.run else ultima_corrida()
    run = json.loads(run_path.read_text(encoding="utf-8"))
    casos = run["casos"]
    resultado = {c["caso"]: c["observado"] for c in casos}
    nombres = list(resultado)
    por_rf: dict[str, list[dict]] = {}
    for c in casos:
        for rf in c.get("requisitos", []):
            por_rf.setdefault(rf, []).append(c)

    filas = []
    for r in csv.DictReader((ROOT / "REQUIREMENTS_TRACEABILITY_MATRIX.csv").open(encoding="utf-8")):
        citadas = sorted(set(TEST.findall(r["pruebas"])))
        faltan, fallan, ok = [], [], 0
        for t in citadas:
            hits = [n for n in nombres if t.rstrip("*") in n]
            if not hits:
                faltan.append(t)
            elif any(resultado[h] != "PASS" for h in hits):
                fallan.append(t)
            else:
                ok += 1
        ev = [e for e in r["evidencia"].split(";") if e.strip()]
        ev_falta = [e.strip() for e in ev if e.strip().startswith("evidence/") and not (ROOT / e.strip()).exists()]
        etiquetadas = por_rf.get(r["rf"], [])
        sin_pruebas = not citadas and not etiquetadas
        if faltan or fallan or ev_falta or sin_pruebas:
            clase = "NO_LISTO"
        elif RESERVA.search(r["nota"] + " " + r["titulo"]):
            clase = "CON_RESERVAS"
        else:
            clase = "LISTO_PARA_FIRMA"
        motivo = []
        if faltan:
            motivo.append("no halladas en la corrida: " + ", ".join(faltan))
        if fallan:
            motivo.append("fallan: " + ", ".join(fallan))
        if ev_falta:
            motivo.append("evidencia ausente: " + ", ".join(ev_falta))
        if sin_pruebas:
            motivo.append("sin pruebas citadas ni etiquetadas")
        if clase == "CON_RESERVAS":
            motivo.append("nota: " + r["nota"].split("|")[0].strip())
        filas.append((r, clase, ok, len(citadas), len(etiquetadas), "; ".join(motivo)))

    cuenta = {k: sum(1 for f in filas if f[1] == k) for k in ("LISTO_PARA_FIRMA", "CON_RESERVAS", "NO_LISTO")}
    res = run["resumen"]
    L = [
        "# Dossier de aceptación v1.1 (borrador mecánico)",
        "",
        f"Generado por `scripts/dossier_aceptacion.py` sobre `{run['commit'][:8]}` con la corrida `{run_path.relative_to(ROOT)}` "
        f"({res}). **No es la aceptación**: ningún requisito pasa a ACCEPTED hasta el acta v1.1 de Gerencia (B-16).",
        "",
        "La clasificación solo comprueba que las pruebas citadas en la matriz existen y pasan en la corrida vigente y que "
        "los archivos de evidencia existen. No juzga si la prueba cubre el requisito: eso lo revisa una persona.",
        "",
        f"| Clase | RF |\n|---|---|\n| LISTO_PARA_FIRMA | {cuenta['LISTO_PARA_FIRMA']} |\n"
        f"| CON_RESERVAS | {cuenta['CON_RESERVAS']} |\n| NO_LISTO | {cuenta['NO_LISTO']} |",
        "",
        "| RF | Prio | Título | Clase | Citadas OK | Etiquetadas en corrida | Motivo / reserva |",
        "|---|---|---|---|---|---|---|",
    ]
    for r, clase, ok, n, et, motivo in sorted(filas, key=lambda f: (f[1] != "NO_LISTO", f[1] != "CON_RESERVAS", f[0]["rf"])):
        L.append(f"| {r['rf']} | {r['prioridad']} | {r['titulo']} | {clase} | {ok}/{n} | {et} | {motivo.replace('|', '/')} |")
    out = ROOT / a.out
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(cuenta, "->", out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
