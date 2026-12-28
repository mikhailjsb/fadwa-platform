# Instrucciones

- En textos visibles de interfaz o mensajes mostrados al usuario nunca deben aparecer códigos internos (`RF-NN`, `VT-NN`, `SDD-NN`, `ADR-NN`, `DA-NN`, `CA-NN`); esos códigos solo van en documentación y comentarios de código.
- No hacer push a hotelherencia/plataforma-salman-herencia-oficial desde este trabajo.
- No compartir tablas con el hotel. El adaptador de CORE permanece en simulador hasta un contrato real.
- No cargar precios de produccion, DTE, Getnet ni exportaciones de clientes.
- RF-020 conserva sus tres disparadores. No implementar la formula de disponibilidad de DA-04 como si estuviera firmada.
- Una factura no acredita recepcion (RF-032).
- Una recomendacion de inteligencia no cambia precios.
- La adenda v1.2 (RF-086 a RF-090, SDD-20) esta propuesta, no aprobada. El codigo DA-06 esta en colision y no se reutiliza.
- Definition of Done del paquete: migracion reversible si hay esquema, `scripts/verificar.sh` en verde (el CI de GitHub esta apagado a proposito), prueba, revision humana. Simulacion no es integracion.
- RF-073 (bloqueo de pedidos por falta de insumos, D-04) fue retirado el 2026-12-02. No implementar bloqueo de pedidos por insumos.
- Las estadisticas de ventas (RF-080) no consideran descuentos ni devoluciones. Caja, contabilidad e inventario si los registran.
- Estado de D-01 a D-14: `specs/decisiones-2026-12-02.md`.

## Cómo se produce (desde 2026-12-28)
- **Directo a `main`, sin PR**, y **sin CI de GitHub** (decisión del dueño: «entorpece los deploy»). La red de seguridad es local: `scripts/verificar.sh` (rápido, ~20 s) antes de cada push y `--completo` (suite en paralelo + `next build`, ~2 min) antes de una versión. Activar el gancho una vez: `git config core.hooksPath .githooks`.
- **Varios agentes empujan a `main` a la vez.** Antes de empezar: `git fetch && git log origin/main -10`; trabaja desde un clon o worktree propio con HEAD suelto (`git checkout --detach origin/main`) y empuja con `git push origin HEAD:main` para no mover la rama `main` de otra carpeta. Rebasa justo antes de empujar.
- **E2E con la pila real:** `scripts/verificar.sh --e2e` (~1 min: barrido de la API, fuzz de formularios, flujo de venta) y `--e2e-completo` (suma los 4 E2E de acciones con navegador —bodega, ciclo de abastecimiento, precios/descongelación y cierre de caja— y el recorrido del menú). Levantan PostgreSQL, API y front desechables y los apagan. Los E2E de acciones dependen del orden (bodega crea lo que usa el ciclo).
- **Migraciones:** número siguiente libre (revisa `origin/main`), con su reversión, y **no se aplican en producción sin orden explícita**.
- **Rendimiento:** toda función pura que se llame en un cruce carta × competencia (o en bucles por producto) lleva caché; `scripts/perf_mercado.py` mide tiempo y consultas SQL con una carta de 150 productos y debe mantenerse bajo ~1 s por operación.
