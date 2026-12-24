"""Prueba la lectura del voucher de Getnet con TU clave del proveedor de visión, sobre un archivo local, sin tocar la base de datos ni subir nada.

    GEMINI_API_KEY=... python scripts/probar_lectura_voucher.py ruta/al/voucher.jpg

Imprime lo que leyó el proveedor, si las partes suman el total del voucher y los montos que se propondrían en el cierre. La imagen se envía al
proveedor de visión configurado (Google Gemini por defecto; VISION_PROVEEDOR=openai para otro compatible) y no se guarda en ninguna parte.
No pegues la clave en el repositorio ni en conversaciones: pásala solo por variable de entorno."""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from servicio import vision  # noqa: E402
from servicio.cafeteria import lectura_voucher  # noqa: E402
from servicio.cafeteria.cierre_estructurado import CONCEPTOS_BASE  # noqa: E402

MIMES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".pdf": "application/pdf"}


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    ruta = Path(sys.argv[1])
    mime = MIMES.get(ruta.suffix.lower())
    if not ruta.is_file() or mime is None:
        print("Indica un archivo .jpg, .png, .webp o .pdf que exista.")
        return 2
    proveedor = vision.proveedor_configurado()
    if proveedor is None:
        print("No hay proveedor de visión: define GEMINI_API_KEY (o VISION_PROVEEDOR=openai con VISION_API_KEY).")
        return 1
    contenido = ruta.read_bytes()
    print(f"Leyendo {ruta.name} ({len(contenido) / 1024:.0f} KB) con {proveedor.nombre}…")
    try:
        bruto = lectura_voucher.extraer(proveedor, contenido, mime)
    except (vision.VisionFallida, vision.VisionNoConfigurada) as error:
        print(f"No se pudo leer: {error}")
        return 1
    lectura = lectura_voucher.normalizar(bruto)
    print(json.dumps(lectura, ensure_ascii=False, indent=2))
    c = lectura["coherencia"]
    print("\nCoherencia del voucher:", "cuadra" if c["cuadra"] else f"NO cuadra (partes {c['suma_partes_clp']} contra total {c['total_leido_clp']})" if c["cuadra"] is False else "sin total para comprobar")
    conceptos = [{"concepto_id": i, "nombre": n, "grupo": g, "naturaleza": nat, "rol": r, "con_cantidad": cc, "orden": o, "activo": True, "base": True}
                 for i, n, g, nat, r, cc, o in CONCEPTOS_BASE]
    print("\nSe propondría en el cierre:")
    for p in lectura_voucher.partidas_sugeridas(lectura, conceptos):
        print(f"  {p['concepto_id']:<24} ${p['monto_clp']:>10,}".replace(",", ".") + (f"  ({p['cantidad']} operaciones)" if "cantidad" in p else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
