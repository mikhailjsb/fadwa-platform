# Concilio de revisión crítica — 2026-12-29

Revisión de toda la plataforma (caja, cierre, apertura, órdenes, stock, inventario, reportería, contabilidad, seguridad, front) hecha por **siete roles**, cada uno con su
foco y trabajando de forma independiente sobre el código (`main` en `a85eca6` + cambios del día): **arquitecto**, **dev back de caja**, **dev back de stock**, **contador/auditor**,
**dev front/UX**, **hacker** (caja blanca) y **QA**. Cada rol ejecutó pruebas propias contra bases desechables cuando pudo; separó lo VERIFICADO (lo ejecutó o lo leyó) de lo SUPUESTO.
Este documento consolida los siete informes, dice qué se corrigió en este cambio y qué queda como issue.

Complementa [`AUDITORIA_RENDIMIENTO_Y_MODELO_2026-12-29.md`](AUDITORIA_RENDIMIENTO_Y_MODELO_2026-12-29.md) (rendimiento y modelo de datos) y [`../manual/COMO_OPERA.md`](../manual/COMO_OPERA.md).

## 1. Conclusión

- **Lo sólido** (verificado): la autorización (las 463 rutas dan 401 sin sesión y ninguna ruta de negocio omite el permiso), la idempotencia, el bloqueo contra doble cierre y doble cobro,
  el descuento de stock por receta, el FEFO bajo concurrencia, el XML/DTE con `defusedxml`, la cadena retiro → custodia → depósito → conciliación, y el dinero entero sin `float`.
- **Lo débil** está en tres frentes: **(1) el cierre de caja** (el Z no cuadraba consigo mismo; se cierra con cuentas sin cobrar; los cobros sin conexión se asientan por hora de llegada),
  **(2) la contabilidad** (no hay IVA débito/crédito, libros ni F29; la venta contable incluye dinero de la Fundación) y **(3) el inventario** (ajustes de conteo que consumen el lote equivocado,
  stock que no vuelve tras una reversa).
- **Hallazgo transversal de este pedido**: los archivos y la pantalla no tenían configuración de formato numérico, y había **18 lectores de números distintos** (uno leía «1.500» como 1,5).

## 2. Corregido en este cambio (con prueba)

| # | Hallazgo | Rol | Severidad | Corrección |
|---|---|---|---|---|
| 1 | Sin configuración de formato numérico y de moneda; CSV con decimal punto (Excel en Chile lo lee como texto o fecha) | front, contador | Alta | Pantalla *Gestión › Sistema › Formato y moneda*, `GET/PUT /cafeteria/formato`, migración `0179`. Los CSV usan el separador y el decimal elegidos (por defecto `;` y coma). |
| 2 | 18 lectores de números en formularios: «1.500» se guardaba como 1,5; «1.234,50» daba NaN | front | Alta | `leerNumero`/`aNumero` únicos, con 7 casos de prueba, también con la configuración inversa. |
| 3 | **Corte Z que no cuadra consigo mismo** tras un retiro al cierre (esperado 3.000, contado 18.000, diferencia 0) | back caja | Alta | Un turno cerrado conserva el esperado contra el que se contó. |
| 4 | **Una cuenta de crédito se podía cobrar en caja y además facturar** (doble cobro) | back caja | Alta | `registrar_pago` la rechaza: «se factura al cliente». |
| 5 | **Dos pagos iguales sin referencia: el segundo se descartaba en silencio** | QA | Alta | Sin referencia el pago no se confunde con otro; la repetición la cubre la `Idempotency-Key`. |
| 6 | Un `.xlsx` de 147 KB (1.000.000 de filas) bloqueaba el servidor 15–43 s y 117 MB | hacker | Alta | Tope de filas al recorrer, parseo en un hilo y lectura de máx. 1 MB. |
| 7 | Inyección de fórmulas en CSV (nombre de socio, producto, persona) en 3 exportaciones | hacker | Media | **Un solo escritor** (`escritor_csv`) en todas las exportaciones CSV; una prueba falla si alguien escribe CSV a mano. |
| 8 | El log de acceso de uvicorn imprimía la query (celular y RUN de socios, `code` y `state` de OAuth) | hacker | Media | `access_log=False`; el log propio nunca guarda la query. |
| 9 | Datos fuera de rango o con byte NUL daban 500 | QA | Alta | Manejador global de `DataError` → 422. |

## 3. Pendiente (issues, por tema)

### 3.1 Caja: cierre y asiento del dinero
- **Se cierra el turno y el día con cuentas abiertas sin cobrar** (verificado): el cobro cae después en el turno siguiente. Exigir cuentas en saldo cero o una lista con motivo.
- **Cobros sin conexión se asientan por hora de llegada, no por `X-Ocurrido-En`** (verificado por lectura; lo vieron el arquitecto y el dev de caja): el efectivo esperado del turno siguiente se infla con ventas ajenas. Guardar `ocurrido_en` y asignar al turno que estaba abierto.
- Una **reversa** se asienta en el turno abierto al revertir, no en el de origen, y puede dejar el esperado negativo (verificado).
- «Cobros sin turno» es un pendiente permanente aunque el turno siguiente los absorba (verificado): la observación de cierre se vuelve rutina.
- **Propinas**: no existen en el modelo de pago; el efectivo esperado no las descuenta (falso sobrante si se cuentan en el cajón).
- Cuenta con total 0 queda abierta y **bloquea la mesa**: no existe anular cuenta, cortesía ni descuento por rol (verificado) — requiere política de gerencia (#357).
- Tolerancia de arqueo por defecto 0 (cualquier diferencia de $1 es «revisión»); un turno olvidado de ayer recibe las ventas de hoy; la caja secundaria no recibe cobros.

### 3.2 Stock e inventario
- **Ajuste de conteo negativo consume los lotes buenos y deja el vencido** (verificado).
- **Cancelar una unidad tras revertir un pago no devuelve el stock** (verificado): el costo de ventas y el consumo semanal quedan desfasados.
- **Descartar una descongelación vuelve a dejar esas porciones como congeladas** (verificado).
- `inventario_inicial` no es idempotente y acepta negativos (verificado; hoy las rutas validan antes).
- **Posible deadlock** entre dos pagos simultáneos con insumos compartidos (supuesto, sin reproducir): acumular la receta de toda la cuenta y descontar ordenado.
- El descuento ocurre al liquidar la cuenta, no al enviar la comanda (decisión de diseño; el costo del faltante `sin_lote` es el «vigente» del día).

### 3.3 Costeo y valorización
- **`costo_vigente` ordena por reloj de pared** (`vigente_desde = clock_timestamp()`): un reloj que retrocede invierte el orden. El QA lo reprodujo con un precio posterior (−150 en vez de −750) y `dmesg` del equipo muestra saltos de reloj: es la **causa probable de la prueba intermitente** (#383). Producción es afectada por el mismo orden.
- No hay valorización de inventario ni método de costeo declarado (FEFO es consumo físico, no costeo). El costo de compra no distingue neto de bruto.
- El IVA tiene **dos fuentes**: `iva.py` (configurable) y constantes cableadas (`precios.py`, `conectores.py`, `costos/auditoria.py`).

### 3.4 Contabilidad (crítico para declarar)
- **No hay IVA débito ni crédito en los asientos**, ni libro de ventas, libro de compras ni resumen mensual de IVA/F29. La cuenta `iva_credito` existe y ningún asiento la usa; `cierres_mensuales` no se usa.
- **La venta contable incluye dinero de la Fundación** (pasivo): `total_ventas_clp` y los asientos suman todo. Usar `titulares_venta`.
- La **comisión de Getnet** no tiene asiento (el depósito es neto de comisión) y la conciliación es simulada.
- Los documentos tributarios son simulados (decisión consciente y documentada); falta el vínculo folio SII ↔ pago y el congelamiento del cierre mensual.
- Reportes: el Z no distingue débito de crédito (`debito` siempre 0; #374).

### 3.5 Seguridad
- **Bloqueo de cuentas por cualquiera** (verificado): 6 claves malas contra un usuario lo dejan fuera aunque use la clave correcta; el contador cuenta solo por usuario, sin IP.
- **Webhooks**: la firma de pasarelas no lleva marca de tiempo ni nonce (se puede repetir); ambos webhooks escriben en la base aunque la firma sea inválida y no tienen límite de tasa.
- Menores: `/docs` y `/openapi.json` expuestos con `COOKIE_SEGURA=0` (valor por defecto); clave mínima de 6 caracteres; el filtro CSRF se apaga si no hay orígenes configurados; clave de cifrado de demostración si falta la maestra y `EMPRESA_ES_SINTETICA=1`; SSRF residual por DNS rebinding; CSP con `script-src 'unsafe-inline'`.
- El club público sin autenticación (#373, ya abierto).

### 3.6 Calidad
- Dos **pruebas intermitentes** en la suite completa de este equipo (#383): costo vigente por reloj (arriba) y `test_si_falta_stock_la_venta_no_se_bloquea` (saldo 218 en vez de −7, no reproducible solo).
- Sin pruebas para: pago con referencia vacía (ahora sí), reversa tras cierre de turno, `regularizar`, cambio de hora y medianoche, validación de entradas por ruta.
- Sin E2E con navegador para: reversa de pago, reapertura de día y cierre diario con pendientes, modo sin conexión (cola y reenvío), doble envío en cobro, dos pestañas sobre el mismo turno, descuentos, conteo con aprobación, canje de fidelización.
- La idempotencia es opcional a nivel de dominio (`clave=None` ejecuta sin protección): una prueba que recorra las rutas POST debería exigirla.

### 3.7 Front y UX
- **Doble envío en el cobro**: el bloqueo es un estado de React; dos toques antes del re-render pueden disparar dos cobros (el servidor lo protege con la clave; falta el candado con `useRef`).
- Los formularios de bodega y compras no avisan al salir con datos sin guardar y no tienen cola sin conexión.
- Fechas formateadas con la zona del navegador en `caja/turno.js`, `caja/corte.js`, `gestion/competencia.js`.
- Formato disperso: `toLocaleString` suelto, «$ 2.800», «12 %» y «12%». Con la configuración nueva, `pesos()` y `numero()` son la vía; falta migrar los usos sueltos.
- Botones de filtro de cocina de 34 px (bajo los 44 px táctiles).

### 3.8 Arquitectura y modelo
- Doble modelo heredado (`productos`/`movimientos_stock` vs `productos_venta`/`movimientos_kardex`): confirmar que ningún flujo (`facturas_proveedor`, `notas_credito_proveedor`) escriba en el viejo antes de cualquier consolidación.
- La cola sin conexión vive solo en `localStorage` de un equipo: se pierden cobros si se borran los datos del navegador. Pasar a IndexedDB y alertar pendientes antiguos.
- Zona horaria duplicada en varios módulos; un candado de sesión (`vigilancia_mercado`) podría quedar retenido si saliera del pool (sin confirmar).

## 4. Formato numérico y de archivos: cómo queda

| Dónde | Antes | Ahora |
|---|---|---|
| Montos en pantalla | `$4.500` fijo (Intl es-CL) | Configurable: separadores, símbolo, código y decimales de la moneda, posición del símbolo |
| Cantidades | `toLocaleString` suelto | `numero(valor, decimales)` con el mismo formato |
| Lectura de lo que escribe una persona | 18 variantes de `replace(',', '.')` | `leerNumero`/`aNumero` únicos; «1.500»=1500, «1,5»=1,5 |
| CSV (todas las exportaciones) | `;`, BOM y decimal con punto, sin neutralizar fórmulas | Separador y decimal configurables (por defecto `;` y coma), sin notación científica ni miles, fórmulas neutralizadas |
| XLSX | Números reales con formato | Sin cambio (Excel lo muestra según la configuración regional del computador) |
| PDF | `$24.980` fijo | Usa la moneda configurada |
| Configuración | No existía | `formato_numerico` por empresa; sin fila rige el formato chileno |

## 5. Metodología y límites

Los informes de cada rol se escribieron sin ver los de los demás. Las pruebas de los roles viven fuera del repositorio (bases desechables, ya borradas); lo que se pudo convertir en una
regresión permanente quedó como prueba del repositorio (§2). **No se probó** contra staging ni producción, ni el cambio de hora de Chile con reloj inyectado, ni la impresión de 80 mm, ni
táctil o Excel reales. Lo marcado «supuesto» en cada ítem debe confirmarse antes de actuar.
