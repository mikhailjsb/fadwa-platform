# Runbook · carga de inventario real

Objetivo: llevar insumos y recetas reales de la cafetería a la plataforma sin versionar datos confidenciales ni adivinar.

1. Los CSV preparados viven en `datos/…` (carpeta local, **fuera de los repositorios**): insumos con unidad y costo por unidad base, y líneas de receta con cantidad y unidad.
2. **Simulacro** (no envía nada): `python scripts/cargar_inventario_real.py --insumos <insumos.csv> --recetas <recetas.csv> --sucursal <ID>`. Muestra cuántos insumos y recetas se pueden cargar y por qué se descarta el resto.
3. **Aplicar**: agregar `--aplicar` con `FADWA_FRONT`, `FADWA_CARGA_USUARIO`, `FADWA_CARGA_CLAVE` (y `FADWA_CARGA_TOTP_SECRETO` solo para una cuenta de automatización). La cuenta necesita `configurar_estructura` en el local y `publicar_producto`. Una cuenta real con 2FA ingresa su código a mano: no pasa por el script.
4. El servidor responde un informe (creados, sin cambio, rechazados con motivo) y el script guarda el detalle en `datos/carga_inventario_informe.json` (confidencial).
5. Es **idempotente**: repetir no duplica; una receta distinta crea una versión nueva del producto con el mismo precio y estación.

Reglas que no se saltan: un insumo existente no cambia de unidad; una receta con una línea dudosa no se carga; no se inventan existencias (hacer un conteo físico en «Contar» de `/bodega`).

Pendiente de decisión humana (B-20): equivalencias de bolsa, caja, paquete y bandeja; nombres únicos de insumos duplicados; cantidades faltantes; equivalencia de una rebanada; conteo físico inicial.
