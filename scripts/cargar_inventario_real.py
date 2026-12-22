"""Carga insumos y recetas REALES de la cafetería a una plataforma, desde CSV locales (`datos/…`, fuera del repositorio).

Los datos no se versionan: este script solo aplica reglas y envía por HTTPS a `POST /cafeteria/sucursales/{id}/inventario/importar`.
Regla: solo se carga lo inequívoco; todo lo ambiguo queda en el informe para que lo decida una persona (nada se rellena ni se adivina).
  - Insumo: unidad base conocida (g, ml, un→u, porción→porcion). Sin ella, solo si la unidad de compra ya es g, ml o unidad.
  - Receta: solo si TODAS sus líneas tienen cantidad > 0, unidad igual a la del insumo y el insumo está cargado (una receta a medias subestimaría el consumo).
Uso: python scripts/cargar_inventario_real.py --insumos datos/…/insumos_maestro.csv --recetas datos/…/recetas_lineas.csv --sucursal ID [--aplicar]
Variables: FADWA_FRONT, FADWA_CARGA_USUARIO, FADWA_CARGA_CLAVE y, si la cuenta tiene 2FA de automatización, FADWA_CARGA_TOTP_SECRETO."""
import argparse, csv, json, os, sys, urllib.request, urllib.error, http.cookiejar
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

BASE = {"g": "g", "gr": "g", "gramos": "g", "ml": "ml", "un": "u", "unidad": "u", "u": "u", "porción": "porcion", "porcion": "porcion"}


def dec(x):
    try:
        v = Decimal(str(x).strip().replace(",", "."))
        return v if v.is_finite() else None
    except (InvalidOperation, AttributeError):
        return None


def preparar(insumos_csv, recetas_csv):
    insumos, rech_i, unidad_de = [], [], {}
    for f in csv.DictReader(open(insumos_csv, encoding="utf-8-sig")):
        n = f["insumo"].strip()
        base = BASE.get(f.get("unidad_base_costos", "").strip().lower())
        compra = BASE.get(f.get("unidad", "").strip().lower())
        unidad = base or compra
        if not n or not unidad:
            rech_i.append((n or "(sin nombre)", f"unidad no determinable (compra «{f.get('unidad','')}», base «{f.get('unidad_base_costos','')}»)"))
            continue
        costo = dec(f.get("costo_unidad_base", "")) if base else None
        insumos.append({"nombre": n, "unidad": unidad, "costo_referencia_clp": str(costo.quantize(Decimal("0.000001"))) if costo is not None and costo >= 0 else None})
        unidad_de[n.casefold()] = unidad
    lineas = defaultdict(list)
    for f in csv.DictReader(open(recetas_csv, encoding="utf-8-sig")):
        lineas[f["producto"].strip()].append(f)
    recetas, rech_r = [], []
    for prod, fs in lineas.items():
        motivos = []
        out = []
        for f in fs:
            ins, q, u = f["insumo"].strip(), dec(f["cantidad"]), BASE.get(f["unidad"].strip().lower())
            if ins.casefold() not in unidad_de: motivos.append(f"«{ins}» no está cargado")
            elif q is None or q <= 0: motivos.append(f"«{ins}» sin cantidad")
            elif u is None: motivos.append(f"«{ins}» con unidad «{f['unidad']}» no reconocida")
            elif u != unidad_de[ins.casefold()]: motivos.append(f"«{ins}» en {u} pero el insumo está en {unidad_de[ins.casefold()]}")
            else: out.append({"insumo": ins, "cantidad": str(q)})
        if motivos or not out: rech_r.append((prod, "; ".join(motivos) or "sin líneas"))
        else: recetas.append({"producto": prod, "lineas": out})
    return insumos, recetas, rech_i, rech_r


def enviar(front, usuario, clave, secreto, sucursal, cuerpo):
    cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    def post(ruta, datos):
        r = urllib.request.Request(front + "/api" + ruta, data=json.dumps(datos).encode(), headers={"content-type": "application/json"}, method="POST")
        try:
            with op.open(r, timeout=120) as x: return x.status, json.loads(x.read() or b"{}")
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
    st, d = post("/sesion", {"usuario": usuario, "clave": clave})
    if st == 401 and d.get("detail") == "codigo_totp_requerido" and secreto:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1])); from servicio import totp
        st, d = post("/sesion", {"usuario": usuario, "clave": clave, "totp": totp.codigo(secreto)})
    if st != 200: raise SystemExit(f"No se pudo ingresar ({st}).")
    return post(f"/cafeteria/sucursales/{sucursal}/inventario/importar", cuerpo)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--insumos", required=True); ap.add_argument("--recetas", required=True); ap.add_argument("--sucursal", required=True); ap.add_argument("--aplicar", action="store_true"); a = ap.parse_args()
    insumos, recetas, rech_i, rech_r = preparar(a.insumos, a.recetas)
    print(f"Insumos listos: {len(insumos)} · no cargables: {len(rech_i)} · Recetas listas: {len(recetas)} · no cargables: {len(rech_r)}")
    print("Motivos de recetas no cargables:", dict(Counter(m.split('«')[0].strip() or m for _, m in rech_r).most_common(6)))
    if not a.aplicar: print("Simulacro: no se envió nada. Usa --aplicar para cargar."); raise SystemExit(0)
    st, inf = enviar(os.environ.get("FADWA_FRONT", "https://front-staging-28cd086c.up.railway.app"), os.environ["FADWA_CARGA_USUARIO"], os.environ["FADWA_CARGA_CLAVE"], os.environ.get("FADWA_CARGA_TOTP_SECRETO"), a.sucursal, {"insumos": insumos, "recetas": recetas})
    print(st, json.dumps({"insumos": {k: (len(v) if isinstance(v, list) else v) for k, v in inf.get("insumos", {}).items()}, "recetas": {k: (len(v) if isinstance(v, list) else v) for k, v in inf.get("recetas", {}).items()}}, ensure_ascii=False) if st == 200 else inf)
    if st == 200:
        out = Path("datos") / "carga_inventario_informe.json"; out.parent.mkdir(exist_ok=True); out.write_text(json.dumps({"no_cargados_insumos": rech_i, "no_cargadas_recetas": rech_r, "servidor": inf}, ensure_ascii=False, indent=1)); print("Detalle:", out)
