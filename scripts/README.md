Sin scripts de migracion ni de DNS.

- `e2e_bodega.py`: prueba funcional de /bodega con navegador real contra la demo local (`demo_local.py` + front en :3001): gerencia define, bodega opera; comprueba roles, vista previa de recepción, traslado, conteo y celular. Deja capturas en `evidence/e2e-bodega/`.
- `e2e_bodega_ciclo.py`: ciclo completo de compras en /bodega con tres personas (gerencia, bodega, administración): pedir, orden, aprobar, recibir, facturar, pagar, contar, ajustar y temperatura.
- `e2e_bodega_complementos.py`: precios de comercio, cotizaciones, historial, correcciones y descongelación simulada.
