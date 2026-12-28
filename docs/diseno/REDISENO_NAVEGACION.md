# Rediseño de navegación y densidad (shell v2)

Diagnóstico 2026-12-28 y plan en 3 fases. Código: `frontend/lib/menu.js` (menú único, 2 niveles), `frontend/lib/shell.js` (sidebar colapsable + migas),
`frontend/scripts/linea-base-viewport.mjs` (medición a 1440×900).

## Estructura
- **Operación en vivo** (pantalla limpia, sidebar colapsado por defecto, sin migas): Caja · Salón · Cocina y barra.
- **Gestión y estrategia**: Carta y menús · Bodega y compras · Inteligencia comercial · Finanzas · Seguridad y sistema.
- **Laboratorio** (plegado): Nubox y personal · Getnet y documentos de venta · Financiamiento · Crédito empresas · Descongelación. Hoy operan en simulación.
- Máximo 2 niveles (ítem → hijo). Las rutas y los `?query` actuales no cambian: los QR impresos y los favoritos siguen funcionando.
- Apagar el shell: `NEXT_PUBLIC_SHELL_V2=0` (vuelve a la barra horizontal; es variable de build).

## Fase 1 (hecha)
Sidebar + migas, simulaciones fuera del menú de trabajo, filas de pestañas duplicadas de `/gestion` y los grupos de `/bodega` quitados
(el menú ya los lista). Prueba: `tests/menu.test.mjs` (rol, profundidad, simulaciones, ubicación).

## Fase 2 (pendiente)
Partir `/gestion` en Inteligencia y Sistema con redirecciones; vista ejecutiva de inicio; paginar Ventas y márgenes (137 filas = 9.199 px en la captura de
2026-12-22), tabla de carta y existencias; Competencia de 6 a 3 subpestañas + drawer de señales; QR y Estudio de diseño a «Marca y eventos».

## Fase 3 (pendiente, por impacto en margen)
1) quiebre → aviso → borrador de compra; 2) carga de mínimos y costos de insumos; 3) alerta de margen cuando sube un costo; 4) impresión térmica y
comandas; 5) merma rápida; 6) cierre de caja que lee el voucher; 7) anulación, reimpresión y descuentos con tope en caja.

## Línea base (shell v2, API simulada sin datos, 1440×900)
Caja, Salón, Cocina, Carta, Bodega, Efectivo, Accesos: 900 px (caben). Gestión: Ventas 900, Seguridad ≈ 946, Competencia ≈ 1146, Contabilidad ≈ 1079, Cierre ≈ 1630.
Con datos reales las tablas largas crecen más: es una cota inferior. Repetir con `node scripts/linea-base-viewport.mjs` contra staging.
