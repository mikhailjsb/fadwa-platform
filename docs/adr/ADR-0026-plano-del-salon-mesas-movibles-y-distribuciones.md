# ADR-0026 — Plano del salón: mesas movibles, juntar y separar, distribuciones

Estado: implementado y verificado en staging (sin ACCEPTED hasta el acta v1.1)
Fecha: 2026-12-22
Relacionado: RF-011 (estaciones y mesas), RF-050, ADR-0020 (QR de mesa), ADR-0022 (accesos y estructura), migraciones `0145` y `0146`
Decide: responsable de desarrollo (a pedido del equipo operativo)

## Contexto
Las mesas eran una lista sin ubicación. La cafetería funciona en la Oficina N°14 del Edificio Los Roques (sala angosta con mesón, vitrina, caja y un área de espera) y necesita **indicar dónde va cada mesa, moverlas para eventos, sumar mesas y juntar varias en una**, de forma fácil y sin cuadros técnicos. Los planos de arquitectura entregados traen las medidas de cada equipo pero no las mesas.

## Decisión
1. **Plano 2D a escala** (centímetros desde la esquina superior izquierda), dibujado en SVG: mobiliario fijo (`planos_salon.elementos`) y mesas con posición, medidas, forma, giro y asientos (columnas nuevas de `mesas`). Sin 3D.
2. **Arrastrar para ubicar**, con alineación a 10 cm, límites del local y aviso de choques; el servidor valida igual (dentro del local, valores acotados) y aplica los cambios **todo o nada**.
3. **Mesa guardada** (`activa = false`) en vez de borrar: su QR, cuentas e historial no se tocan; la caja solo ve las activas. No se guarda una mesa con cuenta abierta.
4. **Juntar** 2 o más mesas crea una mesa nueva que cubre el rectángulo de todas (máximo 4 m por lado) y suma asientos; las originales quedan guardadas y recuerdan en cuál están. **Separar** las reactiva donde estaban. No se juntan mesas con cuenta abierta.
5. **Distribuciones**: foto con nombre de la posición y estado de cada mesa; aplicarla vuelve a ella y deja coherentes las uniones. Una mesa con cuenta abierta nunca se guarda fuera: se informa.
6. **Permisos**: ver el plano, quien ve el local; cambiarlo, quien configura su estructura (`configurar_estructura`). Todo cambio queda auditado.
7. **Plantilla de la Oficina N°14** con las medidas rotuladas en los planos; las posiciones son aproximadas y se corrigen en pantalla. Los planos originales no se versionan.

## Alternativas descartadas
- **Editor 3D o escena en capas:** no aporta a operar la caja y complica el uso en tablet.
- **Borrar mesas** al quitarlas: perdería el QR y el historial.
- **Juntar cuentas junto con las mesas:** es una operación de negocio con cobros y comandas; se decide aparte.
- **Digitalizar el plano de arquitectura automáticamente:** no hay escala confiable en los PDF; se prefiere medidas rotuladas más ajuste manual.

## Consecuencias
- La caja puede abrir cuentas sobre el plano o en lista; las mesas sin ubicar siguen disponibles en la lista.
- Cambiar de «Normal» a «Evento» es un clic; falta programarlo por fecha.
- Pendiente: juntar cuentas de mesas unidas, importar el plano desde un archivo, y reordenar por arrastre en la lista (hoy: numerar en orden y arrastrar en el plano).

## Verificación
`servicio/cafeteria/tests/test_accesos.py` (permisos, límites, todo o nada, cuenta abierta, distribuciones, lote, juntar y separar), `servicio/public/tests/test_pedidos_publicos.py` (migraciones `0145` y `0146` se revierten y se reaplican), `frontend/tests/salon.test.mjs` (geometría, choques, unión, numeración). Harness `evidence/runs/20261222T151556Z_c94a89b0.json` (585 PASS) y Firefox contra staging (arrastrar y persistir, agregar varias, crear, numerar, juntar, separar: 7 de 7).
