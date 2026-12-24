Sin scripts de migracion ni de DNS.

- `e2e_bodega.py`: prueba funcional de /bodega con navegador real contra la demo local (`demo_local.py` + front en :3001): gerencia define, bodega opera; comprueba roles, vista previa de recepción, traslado, conteo y celular. Deja capturas en `evidence/e2e-bodega/`.
- `e2e_bodega_ciclo.py`: ciclo completo de compras en /bodega con tres personas (gerencia, bodega, administración): pedir, orden, aprobar, recibir, facturar, pagar, contar, ajustar y temperatura.
- `e2e_bodega_complementos.py`: precios de comercio, cotizaciones, historial, correcciones y descongelación simulada.
- `e2e_cierre.py`: cierre de caja estructurado: voucher con error a propósito, corrección con motivo, foto sin tocar, propinas, impresión y mantenedor.
- `e2e_cierre.py` también prueba la lectura del voucher con un proveedor de visión simulado (arrancar la demo con `VISION_PROVEEDOR=openai VISION_API_KEY=prueba VISION_URL_BASE=http://127.0.0.1:8899/v1 VISION_MODELO=simulado`).
- `probar_lectura_voucher.py`: lee un voucher de Getnet local con tu clave del proveedor de visión (sin base de datos ni subir nada) para comprobar que la lectura funciona antes de activarla.
