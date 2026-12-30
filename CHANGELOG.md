# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). El contrato de la API pública (`contracts/public-api.yaml`) se versiona aparte (hoy 0.5.0).

## [Sin publicar]

Nada por ahora.

## [0.18.1] - 2026-12-30

> **Resumen.** El precio es un dato de la base y las métricas dejan de mentir con datos viejos o vacíos. Sin migraciones, sin variables de entorno nuevas, sin cambio de contrato público (campos nuevos aditivos en `GET …/caja/estado`, resumen del salón e inteligencia de salón).
>
> **Verificación local** (`scripts/verificar.sh --completo`, Node 24): backend 1263 pasadas y 1 omitida, front 319 pasadas, `next build` y contrato al día.
>
> **Despliegue:** este corte está en `main` pero **no desplegado**; staging sigue en 0.18.0 hasta que el dueño lo ordene.

### Corregido
- **Un snapshot atrasado ya no revierte precios.** `importar_carta_menu` (botón *Importar* de Carta y `python -m servicio.importar_carta`) conserva el precio vigente de un producto o variante que ya existe; solo toma el del snapshot al crearlo o con `actualizar_precios=True` (`--actualizar-precios` en el CLI). Lo conservado queda en `precios_conservados` del informe. El snapshot `fadwa-menu-snapshot-2026-12-28.json` se alineó con los precios de producción (11 filas: Shakshuka, Choco Dubai, Choco Ceregli, Fatayer de manzana, Rollo de canela, Ceregli tradicional y sin azúcar, Mocaccino, y en Interludio Choco Ceregli, Ceregli de frambuesa y Burma).
- **Métricas del salón que mentían con datos viejos.** Una mesa con la cuenta abierta más de 12 h ya no entra al promedio de permanencia ni de espera en vivo: se cuenta aparte («Abiertas hace días»). En Inteligencia de salón, las visitas con más de 12 h abiertas quedan fuera de permanencia, servicio y RevPASH (siguen en ventas y ticket) y se avisa cuántas fueron. «Conviene reforzar el turno» exige al menos 3 llegadas en la franja, y el aviso de tiempo de servicio exige 5 visitas con primer pedido medido.
- **«Cobertura de costos: 100 %» sin ventas.** Sin unidades vendidas en el período la cobertura es `null` y la pantalla y el CSV dicen «sin ventas en el período».
- **Turno de caja abierto por días.** `GET …/caja/estado` informa `abierto_hace_min` y `turno_antiguo` (más de 16 h); la pestaña Turno lo avisa.

### Notas
- Sin migraciones, sin variables de entorno nuevas y sin cambio de contrato público. Los campos nuevos de la API son aditivos.

## [0.18.0] - 2026-12-29

> **Resumen.** Formato y moneda configurables y un lector único de números; correcciones del concilio de revisión (corte Z, doble cobro de crédito, seguridad de archivos y log); arreglos del salón (mesas únicas y «Agregar» en orden); lote B/C de caja, bodega, precios y pasarelas; y el primer corte de #384 (no se cierra turno ni día con cuentas abiertas).
>
> **Migraciones nuevas: `0177`, `0178`, `0179`** (las tres con reversión en `servicio/migraciones/reversiones/`). **`0178` borra datos y no se puede deshacer: no se aplica en producción sin orden del dueño**, ni `0177` ni `0179`. Total: 103 migraciones.
>
> **Cambio de contrato:** un webhook de pasarela con firma ausente responde **403** (antes 401). OpenAPI 3.1: 466 operaciones; nueva `POST /cafeteria/cuentas/{id}/anular`; `GET/PUT /cafeteria/formato`.
>
> **Sin variables de entorno nuevas.** Verificación local (`scripts/verificar.sh --completo`, Node 24): backend 1255 pasadas y 1 omitida, front 319 pasadas, `next build` y contrato al día. `e2e_bodega_ciclo` sigue rojo (ya lo estaba en `0f47e33`).
>
> **Despliegue:** este corte está en `main` pero **no desplegado**; staging sigue en 0.17.0 hasta que el dueño lo ordene.

### Agregado
- **Formato y moneda configurables** (*Gestión › Seguridad y sistema › Formato y moneda*; migración `0179`, reversible): separador decimal y de miles, símbolo, código y decimales de la moneda, y posición del símbolo; y, para los archivos descargables (CSV), el separador de campos y el decimal. Dos ajustes listos (Chile e Internacional), ejemplo en vivo y rechazo de combinaciones que romperían las cifras (decimal igual a miles; separador de campos igual al decimal). Lo ven todos; lo cambian administración y gerencia; queda auditado. Cambiarlo **no modifica ningún monto guardado**. Sin configurar rige el chileno (`$1.234`, coma decimal, CSV con `;`). `GET/PUT /cafeteria/formato`; `/cafeteria/yo` entrega `formato`.
- **Un solo lector de números escritos por personas** (`leerNumero`/`aNumero`, con pruebas): «1.500» es 1500 y «1,5» es 1,5, también con la configuración inversa. Antes había 18 lectores distintos y un precio escrito «1.500» se guardaba como 1,5.

### Corregido (concilio de revisión; informe en `docs/auditoria/CONCILIO_REVISION_2026-12-29.md`)
- **Corte Z que no cuadraba consigo mismo** tras un retiro al cierre (esperado 3.000, contado 18.000, diferencia 0): un turno cerrado conserva el esperado contra el que se contó.
- **Una cuenta de crédito ya no se cobra en caja** (antes se podía cobrar y además facturar al cliente: doble cobro).
- **Dos pagos iguales sin referencia ya se registran ambos** (antes el segundo se descartaba en silencio como «repetición»).
- Seguridad: un `.xlsx` pequeño con un millón de filas bloqueaba el servidor 15–43 s (tope de filas y parseo en un hilo); el log de acceso de uvicorn imprimía celulares, RUN y códigos de OAuth (`access_log=False`); inyección de fórmulas en CSV en 3 exportaciones (ahora **todas** usan un único `escritor_csv`, y una prueba falla si alguien escribe CSV a mano).
- Un número fuera de rango o un texto con byte NUL responde 422, no 500.

### Cambiado
- Los CSV escriben los decimales con la coma elegida (antes, siempre punto: Excel en Chile los leía como texto o fecha), sin notación científica y sin separador de miles; los PDF usan la moneda configurada. El exportador de *Inteligencia interna* tenía una copia propia: ahora comparte el formato.

### Corregido
- **Salón: «Agregar mesa» suma al salón la siguiente mesa pendiente, en orden.** Antes cada *agregar* creaba una mesa nueva (y con ids altos, `M26`, la llamaba «Mesa 27»), aunque hubiera otras guardadas o sin ubicar. Ahora *agregar* pone en el plano la primera pendiente (Mesa 1, 2, 3…; las juntadas no cuentan) y **solo si no queda ninguna crea una nueva**, con el primer «Mesa N» libre. *Agregar varias* hace lo mismo en lote. La pantalla dice cuáles sumó y cuáles tuvo que crear. *Crear* (`asegurar`, Mesa 1…N de una vez) no cambia.
- **Salón: limpieza de mesas sobre la 11** (migración `0178`, **elimina datos y no se puede deshacer**): borra las «Mesa N» con N > 11 que no tengan cuentas, QR en uso ni historial; las que sí lo tienen se conservan guardadas fuera del salón. Fadwa parte con 8 mesas. **No se aplica sin orden del dueño.**
- **Salón: mesas con nombres repetidos** (Mesa 1–8 aparecían dos veces, entre «Mesas sin ubicar» y las guardadas). «Numerar en orden» solo renombraba las del plano y dejaba intactas las guardadas. Migración `0177` (reversible): renombra los duplicados (conserva la mesa activa y ubicada; las copias reciben el siguiente nombre libre; no borra mesas ni cierra cuentas) y crea un índice único por local que ignora mayúsculas y espacios de más. El servicio rechaza un nombre repetido y permite intercambiar nombres en un mismo guardado; «Numerar en orden» también renombra las de fuera del plano; el listado separa *Mesas sin ubicar* de *Mesas guardadas*; salón y caja devuelven cada mesa una sola vez. **La migración no se aplica en producción sin orden.**

### Agregado (#384, primer corte)
- **No se cierra el turno ni el día con cuentas abiertas** (con saldo, con consumo pendiente o vacías): el servicio responde 409 y nombra las cuentas. La pantalla de cierre (turno y día) las lista y lleva a **cobrarlas** o, si están vacías, a **anularlas**; al cobrarlas o anularlas, el cierre procede. Antes el día podía cerrarse con cuentas con saldo escribiendo una observación. Las cuentas de crédito y las virtuales no bloquean (no se cobran en caja). Pendiente para los siguientes cortes: cobros offline por hora de ocurrencia, reversas de otro turno y propinas; un cierre de turno guardado sin conexión se valida recién al sincronizar. Recorrido con navegador reproducible: `E2E_ACCIONES=e2e_cierre_cuentas scripts/e2e_local.sh --acciones`.

### Corregido (lote B1–B5 y C1–C5; sin publicar, verificado en local)
- **Anular una cuenta vacía** (`POST /cafeteria/cuentas/{id}/anular`, botón «Anular cuenta» en caja): una cuenta abierta sin consumo ni cobros se anula con motivo (mínimo 5 caracteres) y `Idempotency-Key`, queda auditada y **la mesa se puede abrir de nuevo**; la cuenta anulada ya no figura como abierta en caja ni en el salón. Antes, cancelar el único café dejaba la cuenta abierta en $0 y bloqueaba la mesa.
- **Cobro en caja con candado de un solo vuelo**: F8/F9 y el cobro por medio ya no envían dos veces con un doble clic o una doble pulsación.
- **Descartar una descongelación saca las porciones del stock** (baja automática, merma, en la ubicación donde estaba esa descongelación, no en la del lote con más saldo) y el saldo fraccionario ya no se trunca. Una baja manual posterior se acepta aunque la cantidad sea igual o menor: esas porciones son las que quedan. Solo se rechaza si se intenta sacar otra vez las ya descartadas (pedir más de lo disponible).
- **Conteo con faltante**: la merma sale primero de lo vencido y solo el resto de lo vigente.
- **Un solo precio vigente**: el último precio de compra REGISTRADO (`id` mayor) manda en costo de lotes, comparación de precios, alerta de margen, abastecimiento y radar, aunque el reloj del servidor haya retrocedido (costo gerencial −750, no −150).
- **Pasarelas — webhook**: con firma ausente o inválida responde **403** y ya no pisa «último webhook» (`ultimo_webhook_*`) de la pasarela; el rechazo queda en `pasarelas_auditoria`. **Cambio de contrato:** la firma ausente respondía 401 y ahora responde 403, igual que la inválida o la pasarela inactiva (contrato y OpenAPI actualizados). Lo mismo para el webhook de Getnet: una firma inválida solo deja registro en el log.
- **Login**: freno progresivo por IP y usuario (5/15/60 min), con la IP conocida del usuario exenta del bloqueo por usuario.
- Pruebas: la de avisos de custodia busca el aviso del retiro de $12.000 en vez de tomar el primero de la lista.

## [0.17.0] - 2026-12-29

### Agregado
- **Contrato de la API documentado y versionado** (`docs/api/`): `openapi.json` (OpenAPI **3.1**, 463 operaciones, 184 esquemas) con dominios por etiqueta, esquemas de seguridad reales (cookie de sesión, Bearer del borde, firma HMAC de webhooks), errores comunes y descripción de las operaciones de dinero y acceso; `REFERENCIA.md` (cada operación con parámetros y campos del cuerpo) y `VARIABLES.md` (las 118 variables de entorno que el servicio lee, con su valor por defecto; secretas marcadas). Todo se **genera desde el código** (`scripts/exportar_openapi.py`, `scripts/exportar_variables.py`) y `verificar.sh` falla si se desincroniza. `/docs` y `/openapi.json` siguen apagados en staging y producción; la administración de plataforma lee el contrato con sesión en `GET /contrato/openapi.json`. Manual de operación completo en `docs/manual/COMO_OPERA.md`.
- **Medición por petición**: cada petición registra cuántas consultas SQL hizo y cuánto tardó en la base (`consultas`, `db_ms` en el log JSON; cabecera `Server-Timing` con `MEDIR_RESPUESTA=1`). Herramientas: `scripts/auditoria_rendimiento.py` (cada GET, 7 usuarios), `scripts/auditoria_modelo.py` (catálogo de PostgreSQL) y `perf_mercado.py` ampliado. Informe: `docs/auditoria/AUDITORIA_RENDIMIENTO_Y_MODELO_2026-12-29.md`.
- **Cortes X/Z por día en `/efectivo`**: selector de día (hasta 92 días atrás) y de turno, con estados «cargando», «sin turnos» y de error. Nuevo E2E `scripts/e2e_efectivo.py`.
- **Permiso `ver_abastecimiento`** para compras, bodega y producción (lista de compra operativa), sin abrirles el resto de la inteligencia de mercado.
- **Proceso**: el gancho `pre-push` no repite `verificar.sh --completo` cuando ya dio verde para exactamente los mismos cambios (huella `patch-id`, 6 h, sobrevive a un rebase).

### Cambiado
- **Rendimiento del radar (150 productos): el número de consultas ya no crece con la carta.** Resumen 2.569 → 39; paridad 906 → 13; alertas de costo 1.812 → 31; matriz 327 → 29; temporada 336 → 38; predicción 514 → 59; primera sincronización del catálogo 13.410 → 610 (inserciones en lote). Dentro de Railway, donde cada consulta paga una ida y vuelta de red, el resumen baja de ~3 s a ~0,2 s (estimado con 1 ms de latencia).
- Las sesiones vencidas o revocadas hace más de 30 días se purgan al iniciar sesión (la tabla solo crecía).
- Caja y salón no consultan con la pestaña oculta. Bodega › Existencias: 10 filas por página y lista semanal plegable (1.636 → 1.167 px).

### Corregido
- Compras, bodega y producción veían la pestaña «Abastecimiento» pero la API les respondía `403`.
- `/efectivo` solo permitía cortar los turnos de hoy y no avisaba de errores.
- E2E: carrera de lectura del selector de órdenes en `e2e_bodega_ciclo`.

### Seguridad (pendiente de decisión)
- El club público (`/publico/club/mis-puntos` y `/consentimiento`) no pide autenticación: issue **#373**. Hallazgos de modelo e índices: #375, #376, #377, #379 (migraciones solo con orden del dueño).

### Agregado (otros frentes de esta versión)
- **Bodega**: carga masiva de arranque por CSV y estudio de 3 modos de carga (Excel Fadwa, grilla manual, OCR) (#349, #350); **Abastecimiento** pasa a *Bodega › Compras y pagos* (#365) con reportería «Salud de inventario» en Existencias (#366).
- **Cocina**: el KDS separa *Activos* del *Histórico* paginado (#351).
- **Integraciones seguras + outbox transaccional** (#364): migración `0176` (`integraciones_config`, `integraciones_outbox`, `integraciones_webhooks_log`); cliente con cifrado Fernet, anti-SSRF, circuit breaker y HMAC anti-replay; conectores Getnet / SII-DTE / Nubox / Google OAuth / eventos web; `GET /publico/eventos` con `Cache-Control` + ETag; panel en `/gestion` › Sistema › Integraciones (sin menú nuevo).

### Corregido (otros frentes de esta versión)
- **Exportador PNG Canvas 2D** (#362): atril y tríptico a escala real de papel (A6/A4/Carta y tríptico de 2 caras); lista de compra en presentaciones comerciales, agrupada por parada.
- **Lista de compra (PDF / Imprimir)** (#363): documento A4 aislado en iframe (sin chrome de `/gestion`), tablas ejecutivas por parada con checkbox, sin spam «Sin proveedor registrado (grupo)», filas que no se parten entre páginas; rubros ampliados (especialidad árabe, pastelería/producción, vega, supermercado) y WhatsApp limpio.
- **Subtotales y PDF fechado sobre pack comercial** (#367): recalcula subtotales con la presentación comercial real y fecha el PDF de la lista de compra.
- **Órdenes e ingreso a Bodega usan pack comercial** (#380): órdenes de compra (individual y lote) e «Ingresar comprados a Bodega» usan la cantidad del pack comercial (`cantidad_compra_base`, derivada en servidor con `enriquecer_item_compra`); sin proveedor registrado, el ingreso ahora suma al stock (lote + kardex `recepcion` + auditoría) en vez de registrar un conteo físico con `conteo_rapido`.
- **Caja: categorías homónimas Carta / Interludio** (#381, #382): en `/caja` las categorías homónimas (Salado, Fríos) se agrupan en un solo chip por nombre normalizado; todos los productos visibles; distintivo «Interludio»; el selector Carta|Interludio de #381 fue retirado en #382.

## [0.16.0] - 2026-12-28

### Agregado
- **Shell de navegación v2**: menú lateral colapsable con dos modos (*Operación en vivo*: Caja, Salón, Cocina y barra; *Gestión y estrategia*: Carta y menús, Bodega y compras, Inteligencia comercial, Finanzas, Seguridad y sistema), migas de pan, máximo 2 niveles y un *Laboratorio* plegado con los 5 módulos que aún operan en simulación. Un clic en un grupo entra a su primera hoja. Las pantallas se ordenan como hojas de planilla (Carta con 6 hojas y `?hoja=` en la URL, Bodega en el orden de trabajo, Cierre de caja en 4 hojas, Fuentes en 5, Cocina como Cocina | Barra | Vitrina). Apagar con `NEXT_PUBLIC_SHELL_V2=0`. Detalle en `docs/diseno/REDISENO_NAVEGACION.md`.
- **Resumen del día** como entrada de `/gestion` (venta contra el promedio de 7 días, quiebres, márgenes en riesgo, índice de precios contra el mercado, reputación y alertas del radar) en una pantalla de 1440×900.
- **Inteligencia comercial ampliada** (migraciones `0169` y `0170`, reversibles; **no se aplican en producción sin orden**):
  - **Valoración de competidores** (Google Places API oficial): puntaje y reseñas agregadas, ranking y variación; sin texto ni autores; retención de 30 días, tope diario de consultas y corte ante 401/403/429. Pestaña **Reputación** en Competencia. Requiere `GOOGLE_PLACES_API_KEY` y `GOOGLE_PLACE_ID_FADWA`. Places también aporta el sitio web de cada cafetería y registra su carta como fuente pendiente de aprobación.
  - **Métricas de publicaciones** (vistas, compartidos, guardados, duración, reel, colaboración) y rendimiento frente a lo habitual de la propia cuenta; **temas y sentimiento de comentarios** de la competencia (solo conteos); sentimiento con negación, palabra completa y emojis.
  - **Instagram de las cafeterías vía proveedor OSINT con llave** (`OSINTGRAM_EXPERIMENTAL_HABILITADO=1`, `HIKERAPI_KEY`): la cuenta se toma de OpenStreetMap, la fuente se registra pendiente de aprobación y se leen las publicaciones con sus métricas.
  - **Lectura de cartas que el HTML no entrega**: JSON público del propio sitio (AMA Café: 0 → 79 ítems), navegador sin cabeza aislado y OCR con Tesseract (lo leído por OCR queda siempre en revisión humana). En Railway: `RAILPACK_DEPLOY_APT_PACKAGES="chromium tesseract-ocr tesseract-ocr-spa"`.
  - **Alerta de margen** cuando sube el costo de un insumo, con el precio que recupera el margen y la mediana de la competencia (`GET /cafeteria/mercado/radar/alertas-costo`).
- **Comanda en papel de 80 mm** en Cocina (botón por ticket y `?autoimprimir=1`; para imprimir sin diálogo, Chrome con `--kiosk-printing`).
- **Proceso de calidad local**: `scripts/verificar.sh` (rápido ~20 s y `--completo` ~2 min) con gancho `.githooks/pre-push`; `scripts/perf_mercado.py` y `frontend/scripts/medir-carga.mjs` miden rendimiento; `frontend/scripts/linea-base-viewport.mjs` mide el alto de cada ruta. Reglas de trabajo en `AGENTS.md`.
- **Tríptico de eventos (Carta)** (T-72): modo unificado en el Estudio de impresión de `/carta` (`Atril de mesa (A4)` | `Tríptico de eventos (Carta)`); 2 caras Letter landscape con 3 paneles de `93.13mm`, márgenes seguros de `8mm` y guías de pliegue al `33.333%`/`66.666%` (Exterior `5|6|1`, Interior `2|3|4`); edición inline de menú/combos; impresión exacta de 2 páginas (`@page letter landscape`); config `triptico` dentro del mismo JSONB `plantilla_atril_qr.config` sin migración extra.
- **PNG del estudio con estilos reales**: `exportarAtrilPng` inlinea `getComputedStyle` + assets antes de rasterizar (2480×1754); click-to-edit monta `<input>`/`<textarea>` enfocado en el canvas con sync en vivo al inspector Texto.
- **Estudio Canva del atril QR** (T-71): editor visual 3 zonas en `/carta` (barra + rail Plantillas/Texto/Arte e IA/QR + canvas con edición inline); plantillas de campaña y temporada 1-clic; selectores de color de impresión; ornamentos SVG (sin emojis); subida de imagen + `POST /carta/plantilla-atril/generar-arte` (Gemini o fallback vectorial, tope 20/día); export PNG alta resolución; colores e imágenes en `plantilla_atril_qr.config` JSONB.
- **Atril QR doble cara editable** (T-70): `CartelMesaQr` replica el atril acrílico físico (`¿Qué pido?` / `¿Te gustó?`) en 1 página A4 landscape; plantilla persistida en `plantilla_atril_qr` (migración `0171`) vía `GET/PUT /carta/plantilla-atril`. URL de reseñas por defecto `https://maps.app.goo.gl/okmVQmArRjeGn5zV8?g_st=ac` (override `NEXT_PUBLIC_GOOGLE_REVIEWS_URL`).

### Cambiado
- Los avisos de quiebre y de mínimo de stock llevan directo a *Pedir* (y el de traslado a *Pasar a cocina*).
- **Rendimiento**: el cruce carta × competencia pasa de 36 s a 0,8 s (150 productos, 12 competidores) con caché en las funciones puras; `/gestion` baja de 264 a 47 KB de JavaScript (paneles con import dinámico); Competencia pinta cada respuesta al llegar; el ámbito (`/yo`) se pide una sola vez por pantalla.

### Corregido
- Error de hidratación de React `#418` en `/caja` (`BarraMovilCobro`).
- Bodega: un enlace con solo `?grupo=` caía siempre en «Qué tengo».
- Pruebas que dejaban `main` en rojo: guarda de roles (rutas 2FA), importación de carta (productos inactivos) y reversa de fidelización (dependía de los días de doble puntos).

## [0.15.0] - 2026-12-26

### Agregado
- **Inteligencia comercial (competencia): arquitectura escalable.** Jobs asíncronos (`202` + `GET /jobs/{id}`) para «Revisar ahora» y «Escanear OSINT»; sincronización concurrente por lotes con caché HTTP (`ETag` / `Last-Modified` / SHA-256 + TTL, migración `0167` reversible); recolector OSINT público real (RSS Google News / La Discusión / OpenGraph) con circuit-breaker; descubrimiento OSM que persiste coordenadas al instante; predicción con serie de ingresos reales y simulador estacional Chillán cuando no hay POS; matriz con filtro «solo cruce», orden por oportunidad y paginación; Leaflet con CSP que permite tiles OSM, `invalidateSize` y pines en vivo; fuentes sin URLs `captura.local`.
- `scripts/probar_lectura_voucher.py`: prueba la lectura del voucher de Getnet con tu propia clave del proveedor de visión sobre un archivo local (sin base de datos, sin guardar la imagen), para validar la lectura con un voucher real antes de activarla en un entorno.
- **Lectura automática del voucher de Getnet** (migración `0166`, reversible; **no se aplica en producción sin orden**; #311). Con el proveedor de visión ya configurado en la plataforma (`servicio.vision`, Google Gemini u otro compatible con OpenAI):
  - La cajera sube la foto o el PDF del voucher «CIERRE TERMINAL»: **se guarda siempre tal cual** (sin recortar ni censurar) y se lee. La IA **solo transcribe**: crédito, débito, prepago, total, anulaciones, propinas, vueltos, terminal y las dos fechas del período; lo que no se ve claro queda vacío.
  - Lo leído es una **sugerencia**: se rellena el formulario con los montos marcados y la persona los confirma antes de guardarlos; nada entra al cierre solo. Si la lectura está apagada o falla, la foto queda guardada y se avisa para digitar a mano.
  - **Validaciones nuevas**: la lectura avisa de inmediato si las partes no suman el total del voucher, y con el período que informa (cierre anterior → cierre actual) el sistema compara contra lo cobrado con tarjeta **en esa misma ventana**, no contra el turno (el voucher no cierra a medianoche), en monto y en cantidad de operaciones.
  - Cada lectura queda registrada (proveedor, modelo, quién, qué leyó) junto a la evidencia. Para activarla en un entorno hay que configurar `GEMINI_API_KEY` (o `VISION_PROVEEDOR=openai` con su clave); sin clave la función queda apagada limpiamente.
- **Fundación y otros terceros: productos con titular** (migración `0165`, reversible; **no se aplica en producción sin orden**; #310). Lo que se vende por cuenta de la Fundación se recauda en la caja pero **no es venta de Fadwa**:
  - Mantenedor de **titulares** (Fadwa, Fundación y los que se agreguen): nombre, propio o de un tercero, si lleva IVA y qué documento respalda la venta. Cada producto se asigna a uno desde «Gestión → Finanzas → Cierre de caja y propinas»; cada línea de venta **congela** el titular del momento (trigger: vale para el mostrador y la web).
  - El **cierre** separa lo de terceros solo: reparte cada cobro en proporción al valor de lo pedido (un pago mixto o con descuento queda bien dividido), por medio de pago. «Venta según caja» no lo suma dos veces (ya está en efectivo y tarjeta) y se informa la **venta propia de Fadwa**. Lo que se cobre fuera del POS se anota a mano en «Fundación: ventas fuera del POS».
  - **Liquidación mensual** por titular (por producto y por día, con neto e IVA si corresponde) y CSV, para rendirle.
  - Lo de terceros **sale de ventas, márgenes y catálogo** de la inteligencia comercial interna y también del Radar y del ciclo comercial (precios, ingeniería de menú, series por mes y categoría): no se proponen cambios de precio sobre lo que no es de Fadwa.
- **Cierre de caja estructurado y configurable** (migración `0161`, reversible; **no se aplica en producción sin orden**; especificación `specs/cierre-caja-getnet-fundacion-propinas.md`, issues #309 a #313). Reemplaza la planilla en papel del cierre:
  - **Cierre por bloques**: efectivo (fondo, ventas, esperado, contado, diferencia, retiro y lo que queda para mañana), tarjeta con el voucher de Getnet (crédito, débito, prepago, total, anulaciones, vueltos), transferencias, ventas de terceros (Fundación) y propinas. La «planilla» (inicio de caja, efectivo, Getnet, transferencia, Fundación, total, depósito, propinas, venta según caja) sale **calculada**.
  - **Validaciones automáticas**: el voucher debe sumar su propio total, coincidir con lo cobrado con tarjeta en el sistema (monto y cantidad; sugiere si la diferencia es igual a las propinas), apertura contra lo que dejó el turno anterior, propinas sin personas asignadas.
  - **Todo configurable desde un mantenedor** («Gestión → Finanzas → Cierre de caja y propinas»): los ítems del cierre (nombre, orden, visibilidad, naturaleza —venta propia, de terceros, propina—, función en las validaciones; se pueden crear nuevos) y, por documento (cierre, corte X, corte Z), el papel (térmica 80 mm, 58 mm o A4), las copias, el encabezado, el pie, las secciones y el nombre de cada campo.
  - **Correcciones sin pisar nada**: cada monto es una partida de solo inserción; corregir exige motivo y deja ambas versiones y la auditoría.
  - **Evidencia sin censura**: la foto o el PDF del voucher se guardan tal cual llegaron (huella SHA-256, solo inserción) y cada vez que alguien la mira queda anotado.
  - **Propinas**: se cuentan por turno (tarjeta y efectivo), se anota quiénes trabajaron el turno y se reparten al mes en partes iguales sin perder pesos; informe y CSV.
  - Se imprime desde `/caja` en el papel configurado. Probado con navegador (`scripts/e2e_cierre.py`).
  - **Pendiente**: la Fundación como productos propios con su titular (#310), la lectura automática del voucher (#311) y el PDF generado en el servidor.

### Corregido
- **Lectura del voucher probada con el voucher real de Getnet (#311).** (1) Con el esquema de salida estructurada de Gemini la lectura volvía casi vacía; se quitó y la lee bien (la forma la fijan las instrucciones y `normalizar` valida tipos). (2) La línea «TOTAL» bajo ANULACIONES es el neto de la jornada, no un dato de anulaciones: ya no se propone como anulaciones (se suma de sus partes). (3) La fuente de matriz de puntos confunde dígitos (8/6): si las partes no suman el total, se relee una vez sobre un recorte ampliado del papel y solo se acepta si ahora cuadra (con aviso de comparar con el papel); si no, queda la primera lectura con el aviso de incoherencia. `GEMINI_API_KEY` documentada en `.env.example`.
- Los enlaces directos a una pestaña de Gestión que depende del rol (por ejemplo `?pestana=cierre`) caían en otra pestaña porque se reubicaba antes de cargar los roles.
- **Descongelación no funcionaba en pantalla** (la prueba con navegador lo mostró; `scripts/e2e_bodega_complementos.py`): el front esperaba campos que el servicio no devuelve. Marcar un lote como «congelado» nunca habilitaba «Descongelar»; las porciones descongeladas no aparecían (no se podían marcar usadas o descartadas) y «Sugerir por FEFO» siempre decía «0 porciones». Además el campo mostraba 2 porciones y enviaba 1 si no se tocaba. Ahora el servicio entrega las descongelaciones vigentes por lote (`descongelaciones`, `estado_lote`) y la pantalla usa lo que el servicio sí devuelve y explica la propuesta («ya hay N descongeladas, conviene descongelar M más»).
- **Ciclo de compras de punta a punta** (probado con navegador: `scripts/e2e_bodega_ciclo.py`): pedir → orden → aprobar → recibir → facturar → pagar → contar y ajustar → temperatura. Lo que esa prueba encontró y se corrigió:
  - La factura no podía compararse con su orden: al recibirse completa, la orden dejaba de aparecer para facturar (la factura suele llegar después de la mercadería). `GET /ordenes?recibidas_dias=60` incluye las recibidas completas y «Órdenes y facturas» las ofrece; elegir la orden trae sus líneas a la factura.
  - El total de la factura figuraba como «opcional», pero sin él la factura quedaba «sin dato» en «Pagar» y no se podía cubrir con un pago. Ahora es obligatorio («con IVA»), con la suma de las líneas sin IVA como pista, y el vencimiento se explica («para saber cuándo pagar»).
  - La pantalla de otra persona no se enteraba de un ajuste o recepción hecha por alguien más: ahora el inventario se vuelve a leer al cambiar de vista.
- **Bodega**: «Insumos" y «Recetas y extras» las veía administración, pero solo gerencia puede guardarlas (daba «Tu rol no permite esta acción» después de llenar el formulario); ahora solo las ve gerencia. «Recibir compra» y «Contar stock» solo aparecen a quien puede registrarlas. «Qué tengo» muestra primero el inventario (la lista de compras bajaba el inventario fuera de la pantalla). «Pasar a cocina» muestra el resumen «Vas a pasar 400.000 g» antes de anotar, porque «400 envases de 1.000 g» y «400 g» se confundían.
- `scripts/demo_local.py` ya carga los datos de demo (la app crea la empresa al migrar y el script creía que ya estaba cargada).

### Cambiado
- **Compras más eficiente**: «Pedir» abre con «Pedir compra» (la configuración de mínimos queda plegada); «Órdenes y facturas» sigue el orden del trabajo (órdenes abiertas, nueva orden, factura, reclamos) y deja plegado lo ocasional (proveedores, cómo se le pide, XML del SII, pedidos a contabilidad).
- **Bodega, más simple de entender** (UX): pestañas con nombres llanos («Qué tengo», «Pasar a cocina», «Recibir compra», «Contar stock») y una línea de ayuda bajo cada una que explica para qué sirve. **Recibir compra** pasa de 12 campos por producto a 5 (producto, cuántos llegaron, cuánto trae cada uno, precio, vencimiento) con una vista previa en vivo («Entran 2.000 g · $24 por g»); rechazos, cuarentena, lote y lugar quedan en «Si algo llegó mal», que se abre solo si tiene datos; la orden o pedido se elige en un solo selector. **Contar** parte en la bodega, muestra la unidad junto a la cantidad y pide contar sin mirar el sistema. **Pasar a cocina** explica por qué hay que anotarlo.

### Agregado
- **Pestaña «Insumos» en Bodega** (gerencia y administración): antes no había forma de crear un insumo desde la pantalla (solo por API), y sin insumos no se podía recibir, contar ni armar recetas. Agrega uno con nombre, unidad (g, ml, u, porción) y costo de referencia opcional, o pega una lista; rechaza kilos y litros explicando que se cuenta en g y ml.
- **Margen por tamaño en el Radar y la ingeniería de menú** (#290): cada tamaño tiene su precio neto, su costo (su receta vigente; sin receta propia, la base) y su margen, y el producto pasa a ser el promedio de sus tamaños ponderado por lo vendido (partes iguales si aún no hay ventas). Antes usaban el precio y la receta base, que ya no son lo que se vende. Las propuestas de **precio** (mercado, promoción, caballo de batalla) se omiten en productos con tamaños, porque no hay un único precio que mover: se decide por tamaño. Los extras no entran todavía en el costo.
- **Pantalla «Recetas y extras» en Bodega** (gerencia y administración; #291): define la receta de cada tamaño y crea o edita extras (precio, productos donde se ofrecen, suma o reemplazo de insumos) sin pasar por la API. Las cantidades van en la unidad del insumo; guardar lo mismo no crea otra revisión.
- **Caja real conectada con el inventario por tamaño** (migración `0159`, reversible; **no se aplica en producción sin orden**). Antes el POS ignoraba el tamaño: un latte grande se cobraba al precio base y descontaba la misma receta que uno chico.
  - **Recetas por tamaño** (`receta_variante_lineas`, inmutable y numerada): lo que se descuenta del inventario al vender cada tamaño, en la unidad base del insumo (g, ml, u, porción). Cada línea usa la receta vigente cuando se creó, por el mostrador o por la web; un tamaño sin receta propia usa la receta base.
  - **La caja obliga a elegir el tamaño** y cobra el precio de ese tamaño; la cocina y la cuenta leen «Latte · Grande». La carta del POS trae los tamaños de cada producto. En `/caja` un producto con tamaños se despliega para elegir; cada tamaño es su propia línea del pedido.
  - `GET` y `PUT /cafeteria/productos/{id}/variantes/{variante}/receta`, y el importador de inventario acepta `variante` para cargar recetas por tamaño.
  - Probado de punta a punta (13 pruebas): 2 kg de café entran como 2.000 g a $24 por gramo y 12 L de leche como 12.000 ml; vender 1 grande y 2 chicos descuenta exactamente 63 g de café y 550 ml de leche con su costo; la receta queda congelada en la línea; la falta de stock no bloquea la venta y deja 7 g «sin lote»; sin traslado la cocina queda en negativo y la bodega inflada.
- **Extras y modificadores con precio e inventario** (migración `0160`, reversible; **no se aplica en producción sin orden**). Leche de avena, shot extra, para llevar:
  - Cada extra tiene precio y una receta propia, inmutable y numerada, en modo **suma** (+9 g de café) o **reemplaza** un insumo de la receta en la misma cantidad que lleva ese tamaño (avena: 150 ml en el chico, 250 ml en el grande, sin descontar leche).
  - La línea congela nombre, precio y revisión de cada extra; el precio de línea es tamaño + extras; la cocina lee «Latte · Grande + Leche de avena + Shot extra». Extra inactivo o no habilitado para el producto se rechaza.
  - `GET /cafeteria/modificadores` y `PUT /cafeteria/modificadores/{id}` (solo quien publica productos); la carta del POS trae los extras de cada producto y `/caja` los muestra como botones junto al tamaño.
  - Probado con base real (9 pruebas + API + front): 1 grande con avena y shot y 2 chicos con avena cobran $11.500 y descuentan 72 g de café, 550 ml de avena y 0 ml de leche, con su costo por lote.
- **Manual de puesta en marcha de la caja** (`docs/runbooks/puesta-en-marcha-caja.md`): unidades, carga inicial, rutina diaria (recepción, traslado a cocina, venta, cierre), controles semanales y los límites que aún tiene (margen por tamaño, sub-recetas, pantalla de extras).

### Corregido
- La prueba de reversión de migraciones ahora revierte también la `0158` y la `0159` en el orden inverso real; antes dejaba la `0158` registrada como aplicada sin su efecto.

## [0.14.0] - 2026-12-23

Ciclo comercial cerrado (decisiones accionables, panel de Chillán y captura rápida; migración `0157`), impacto en margen neto sin IVA y con sensibilidad, e ingeniería de menú (migración `0158`). Las migraciones `0157` y `0158` no se aplican en producción sin orden.

### Agregado
- **Ingeniería de menú** como quinto tipo de decisión comercial (migración `0158`, reversible; solo amplía el `CHECK` del tipo y **no se aplica en producción sin orden**). Con costo de receta y ventas propias del POS clasifica cada producto (regla de Kasavana-Smith: popular = al menos 70 % del reparto parejo; margen alto = sobre el promedio ponderado por unidades) en **estrella, caballo de batalla, puzzle o perro**, y propone solo lo accionable, máximo 2 por grupo:
  - **Caballos** (se venden mucho y dejan poco): un escalón de precio (múltiplo de $100, a lo más +10 %), con el rango de margen neto según cuánto baje la demanda; no se propone si ni con demanda sensible se paga, y no duplica una propuesta de precio basada en el mercado.
  - **Puzzles** (dejan mucho y se venden poco): empujarlos junto a un producto popular; el alza de ventas es un supuesto (15 %) visible en la evidencia.
  - **Perros** (venden poco y dejan poco): revisar, rehacer o retirar. No se inventa un monto: depende de merma y complejidad, que aún no se miden.
  - Sin al menos 4 productos con costo y 50 unidades vendidas en 30 días no propone nada.

### Corregido
- **«Requiere datos POS»** ya no se marca cuando solo falta un monto: una decisión con ventas reales pero sin monto único estimable (revisar un producto, o responder a una promoción rival) mostraba «Sin ventas POS aún», que era falso. Ahora dice que no hay un monto único y que el resumen explica de qué depende.

### Corregido (decisiones comerciales: el impacto es margen NETO y no se infla)
Auditoría de la Fase 2 (#280). Los montos que se le prometen a Gerencia estaban inflados y mezclaban ingresos con margen:
- **IVA:** el margen se calculaba como precio de carta (con IVA) menos costo, y el IVA entraba como ganancia. Ahora `_carta_y_ventas` usa el precio **neto** (`precio_neto_clp`) y el margen es neto menos costo de receta; el piso de costo también se compara en neto.
- **Ajuste de precio:** saltaba de una vez a la mediana del mercado (+40 % en un producto bajo) y suponía que nadie compraba menos. Ahora sube **un escalón** (a lo más +8 %, en múltiplos de $100, sin pasar la mediana) y muestra la **sensibilidad** de la demanda (RF-081): margen neto mensual si no cae la demanda, si cae 0,5 % o 1 % por cada 1 % de alza. Se guarda el escenario conservador y no se propone si ni con demanda sensible se paga. Caso de prueba: lo que antes prometía $100.000 al mes ahora son entre $5.048 y $16.800.
- **Combo en hora valle y reactivación del Club:** el «impacto» era un 15 % de la venta bruta y un 30 % del ticket bruto, es decir ingresos con IVA. Ahora es margen neto (neto × supuesto × margen neto de los productos) y los supuestos (15 % y 30 %) quedan a la vista en la evidencia.
- **Contraoferta a promoción rival:** el «impacto» era todo el margen que el producto ya deja, no el efecto de la decisión. Ahora se informa cuánto margen **se cede** por responder y cuántas ventas al mes hay que proteger para que se pague.
- **Pantalla:** «Margen neto estimado / mes (sin IVA)». El KPI deja de sumar ingresos con margen.
- **Prueba de zona horaria** del ciclo comercial: el contraste con UTC ahora es explícito y no depende de la zona de sesión de la base.

### Agregado
- **Ciclo comercial cerrado — Fase 2:** migración `0157_ciclo_comercial` (decisiones comerciales, bitácora de transiciones, panel curado de Chillán y canal de captura; reversible, **no se aplica en producción sin orden**). Motor que cruza Competencia + Recetas/Costos + Salón/RevPASH + Club Fadwa para proponer ajustes de precio, combos en hora valle, reactivación del Club y contraofertas a promociones, con impacto en CLP/mes solo cuando hay ventas POS reales. Panel de 9 cafeterías de Chillán con siembra idempotente, captura rápida por texto o foto/PDF (visión con vista previa) y CSV/URL. Subpestaña «Decisiones» por defecto en Competencia, con KPIs, aprobar/ejecutar/medir/descartar y exportación de audiencia Club. Las recomendaciones no cambian precios.

## [0.13.0] - 2026-12-23

Eliminar mesas creadas por error, aprobar o rechazar fuentes una a una con vista previa y contacto comercial público del competidor (migración `0156`, que no se aplica en producción sin orden).

### Agregado
- **Contacto comercial público del competidor** (IN-04, #201): migración `0156` (teléfono, correo comercial, sitio, fuente, fecha y conteo de datos descartados en `mi_competidor_perfil`; reversible, **no se aplica en producción sin orden**). Al leer el sitio aprobado de un negocio se guardan su teléfono (JSON-LD, enlace `tel:` o junto a «reservas»/«teléfono»), su correo comercial, dirección y horario; **lo que parece personal no se guarda**: los correos de gmail, hotmail, outlook, yahoo, etc. solo se cuentan para revisión humana. No pisa la dirección ni el horario que vienen de OpenStreetMap. Teléfonos chilenos normalizados (+56 9 XXXX XXXX, fijos con su código de área). Se ve en «Competencia» junto al historial de precios y en `GET .../competidores/{id}/informe`.

### Agregado
- **Aprobar o rechazar fuentes una a una, con vista previa** (#258): `GET /cafeteria/mercado/fuentes/{id}/vista-previa` muestra qué leería el colector de una fuente web (negocio, líneas con precio, precios de cafetería, comparables y 8 ejemplos) **sin guardar nada**, con la misma política que la recolección (HTTPS, anti-SSRF, robots.txt, tamaño y tiempo acotados); un sitio que no deja leer devuelve el motivo y no se evade. Solo para quien puede aprobar fuentes y queda auditado. En «Competencia» cada fuente por aprobar tiene «Ver qué leería», «Aprobar» y «Rechazar» (el rechazo la revoca y las semillas no se vuelven a registrar); «Aprobar todas» sigue disponible.

### Agregado
- **Eliminar mesas creadas por error** (salón): `DELETE /cafeteria/sucursales/{id}/salon/mesas/{mesa}` y `POST .../mesas/eliminar` (varias, todo o nada; permiso `configurar_estructura`, auditado). Antes solo existía «Quitar del plano», que dejaba la mesa activa en «Mesas sin ubicar» y en el listado de la caja, sin forma de borrarla. Solo se elimina lo que no tiene uso: con cuenta abierta, juntada o con historial (cuentas, QR usado, ciclo de mesa) responde 409, no borra nada y explica qué hacer (guardarla inactiva). En `/salon`: «Eliminar esta mesa», «Eliminar» en cada mesa sin ubicar, «Eliminar las N sin ubicar» y «Eliminar estas N mesas», con confirmación y sin cambios del plano pendientes.

## [0.12.0] - 2026-12-23

Radar Comercial (Fase 1), Salón y ciencia de datos (Fase 1), competencia estratégica (posición de mercado, cobertura y certificación de fuentes), estado visible de la vigilancia y del barrido, y vigilancia de mercado más robusta. Migraciones `0154_radar_comercial` (#245) y `0155_salon_ciclo_analitica` (#246), ambas con reversión; **no se aplican en producción sin orden explícita de C**. PRs incluidos: #245, #246, #262, #263, #270 y #272; sincronización `main` → `dev` en #271 y en `bd07db4`.

### Inteligencia Comercial — Radar Comercial, Fase 1 (#245)
- **Radar Comercial Fadwa — Fase 1:** migración `0154_radar_comercial` (catálogo canónico, sinónimos, emparejamientos con carta, historial inmutable `mi_precios_observados`, perfil público del competidor, alertas y corridas de vigilancia). Endpoints `/cafeteria/mercado/radar/*` (resumen, paridad ponderada por POS, oportunidades con costo de receta, promociones, surtido, emparejamientos con confirmación humana, historial por competidor, carga CSV de carta). Pestaña Competencia en `/gestion` con subpestañas Resumen / Paridad / Oportunidades / Promociones / Surtido / Fuentes / Emparejar; alta de `web_publica`, aprobar descubiertas, vigilancia a demanda y CSV. Normalización de tildes en descubrimiento (`cafetería` → `cafeteria`); extractor: «Torta de chocolate» ya no cae en «Chocolate caliente». Las recomendaciones no cambian precios.
- **Endpoints nuevos** bajo `/cafeteria/mercado/radar/`: `GET resumen`, `GET paridad`, `GET oportunidades`, `GET promociones`, `GET surtido`, `GET emparejamientos`, `POST emparejamientos/{id}/confirmar`, `GET competidores/{id}/historial` y `POST fuentes/{id}/carta-csv` (carga de carta por CSV).
- **Pantalla:** `/gestion?seccion=clientes&pestana=competencia` con subpestañas Resumen, Paridad, Oportunidades, Promociones, Surtido, Fuentes y Emparejar, dentro de la pestaña Competencia existente (sin ítems nuevos de menú).

#### Corregido en la revisión estricta de #245
- **`GET /cafeteria/mercado/vigilancia/estado` unificado:** quedaba definido dos veces (Radar y #262/#263) y una ruta tapaba a la otra. Ahora hay un solo contrato, el de #262/#263 más `ultima_corrida` del Radar.
- **Extractor:** «Desayuno americano» y «Sándwich americano» ya no caen en «Americano»; «Queque», «Tarta», «Panqueques» y «Waffle de chocolate» ya no caen en «Chocolate caliente».
- **Alta de fuente `web_publica` desde pantalla:** el front mandaba `Idempotency-Key` en `headers` en vez de `clave` y el backend respondía 400; ahora envía la clave de idempotencia correcta.
- **Historial de precios inmune a vueltas A → B → A:** si un precio subía y volvía al valor anterior, la deduplicación por hash descartaba la vuelta y la paridad quedaba pegada en el precio intermedio. Cada lectura queda registrada en `mi_precios_observados`.
- **Sugerencias de emparejamiento por palabra completa:** «Latte» se sugería como «Té / infusión» porque «te» está dentro de «latte»; ahora se compara por palabra completa.
- **Etiquetas limpias en castellano:** los estados técnicos (`pendiente`, `suspendida`) se muestran traducidos y desaparece de la pantalla el texto con variables de entorno como `(falta MERCADO_VIGILANCIA=1)`.

### Salón y Ciencia de Datos — Fase 1 (#246)
- **Salón y ciencia de datos — Fase 1**: migración `0155_salon_ciclo_analitica` (eventos de ciclo, snapshots/canal en cuentas, índice una cuenta abierta por mesa, `salon_parametros`, vistas `v_ds_*`); pedidos QR de mesa con apertura/snapshots; ciclo `cuenta_pedida`, traslado y unión de cuentas; RevPASH real, canales separados, recompra 30d, exportaciones CSV/JSON de visitas; plano `/salon` con estados finos, SLA, ciclo en 1 clic y modos de calor. Sin menú nuevo ni cambios a Inteligencia de Mercado.
- **Endpoints nuevos:** `POST /cafeteria/sucursales/{s}/salon/mesas/{mesa}/trasladar`, `POST .../salon/mesas/unir-cuentas`, `POST .../salon/mesas/{mesa}/cuenta-pedida`, `GET`/`PUT .../salon/parametros`, `GET .../salon/socios/{socio}`; exportaciones `GET /cafeteria/inteligencia/sucursales/{s}/salon/exportar-visitas.csv` y `.json`.

#### Corregido en la revisión estricta de #246
- **Unir cuentas y pedidos web:** rechaza con 409 si alguna cuenta tiene pedido QR pendiente de pago; si ya estaba pagado, `ver()` sigue `cuenta_unida_en_id` para no perder el seguimiento.
- **Unir cuentas y Club Fadwa:** rechaza con 409 canjes ya aplicados en orígenes y socios distintos entre cuentas (incluye destino sin socio y dos orígenes con socios distintos).
- **Trasladar/unir:** la mesa de origen queda `por_limpiar` (como dice el diálogo de `/salon`).
- **Liberación de mesa:** al marcar limpia se registra `tipo = 'liberacion'`; asocia `cuenta_id` solo si el último evento de limpieza/cierre de esa mesa es un cierre real. `v_ds_visita_salon` llena `liberacion_en` y `permanencia_hasta_liberacion_min`.
- **Parámetros de salón:** `PUT /parametros` valida `HH:MM` (00:00–23:59, cierre > apertura) con 422.
- **Plano `/salon`:** los 409 muestran `detail.detalle` del backend en vez del texto genérico de cuenta abierta.

### Competencia estratégica y estado de la vigilancia (#262, #263)
- **Posición de mercado y certificación de fuentes** (`GET /cafeteria/mercado/posicion`): por producto y tamaño equivalentes, un precio por competidor (el más reciente), mediana, mínimo y máximo, y dónde está Fadwa (sobre, bajo o en rango ±7 %), con solidez (3 o más competidores = sólida; 2 = baja; 1 = insuficiente) y hallazgos escritos. Deja fuera lo atípico (tortas enteras, bolsas de café). **Cobertura sincera:** cuántos negocios conocidos se ven y por qué falta el resto (sin web, solo red social o delivery, carta ilegible, por aprobar). **Certificación por fuente** (A, B, C, sin datos). Panel en «Competencia» de `/gestion`. Solo informativo: no cambia precios ni carta.
- **`specs/referencias/fuentes-cafeterias-chillan.csv`:** fuentes certificadas con el colector real (Fuente Alemana, Casa Chocolate, Cioccolata y Santa Fernanda: de 12 sitios probados, 4 entregan precios de cafetería) y las descartadas con su motivo. Las filas `registrar = si` se registran solas como fuentes pendientes; varias URLs de un mismo negocio comparten competidor para que no cuente doble.
- **Estado visible de la vigilancia y del barrido** (#259): `GET /cafeteria/mercado/vigilancia/estado` (última lectura, próxima franja, fuentes por estado, lecturas de 24 h, precios guardados y último aviso) y `GET /cafeteria/fidelizacion/vencimientos/estado` (si está encendido, próxima hora, último vencimiento y puntos vencidos aún sin descontar). Tarjetas en «Competencia» y «Fidelización» de `/gestion`; sin tablas nuevas, se arma con lo ya guardado.

### Corregido
- **Extractor:** tiendas con el nombre en un encabezado y el precio en la línea siguiente («From: $30.800», símbolo `$` y número en `<span>` distintos), tamaños de pastelería («12 porciones», «entera», «familiar»), café en bolsa separado del café de carta, catálogo de pastelería afinado (torta, pie, cheesecake, tiramisú, galleta, alfajor, muffin y berlín dejan de mezclarse), hasta 5 redirecciones.
- **URL de la fuente** (#268): solo el esquema y el dominio pasan a minúsculas; la ruta y los parámetros se conservan (una carta puede estar en `/Carta/Desayunos`), se quita el `/` final y la comprobación de duplicados no distingue mayúsculas.
- **Arranque de la vigilancia:** las fuentes certificadas del archivo se registran siempre al arrancar, aunque hoy ya hubiera lecturas; antes una versión nueva con fuentes nuevas esperaba a la próxima franja.
- **«Revisar ahora»** lee al instante las fuentes aprobadas y ya no espera el descubrimiento de mapas (podía tardar minutos y colgar la petición); el descubrimiento sigue en la primera franja del día.

### Robustez de la vigilancia (#272)
- **Un solo ciclo a la vez:** «Revisar ahora» y el hilo comparten un candado de PostgreSQL; una segunda revisión responde 409 («ya hay una revisión en curso») en vez de chocar con la primera.
- **Corridas colgadas:** una corrida «en curso» de más de 30 minutos (el contenedor se reinició a mitad de un ciclo) se cierra como fallida e interrumpida al iniciar la siguiente; el panel ya no la muestra «en curso» para siempre.
- **Retención (RF-085):** cada fuente tiene `retencion_dias` (90 por defecto) y nada lo aplicaba. Ahora, al terminar cada ciclo, se borra el texto de las observaciones vencidas y se conservan el hash, el enlace y los datos derivados (precio, producto), que son la historia. Idempotente.
- **Aviso por fuente:** la certificación muestra el último motivo por el que una fuente no entregó (por ejemplo «robots.txt no permite la consulta automática»), tomado de la última corrida.
- **`scripts/verificar_staging.py`:** comprueba sin credenciales que un ambiente desplegado tiene la versión esperada y que las rutas nuevas existen (401 y no 404). Sale con código 1 si algo falla.

### Calidad y sincronización
- Revisión estricta de #245 y #246 con los bloqueantes corregidos antes del merge y nueva verificación sin bloqueantes; CI (`harness` y `frontend`) en verde en los PR, en `main` y en `dev`.
- `main` → `dev`: #271 (merge `bda79ba`, tras #245 y #246) y `bd07db4` (tras #272). `main` (`2768c1c`) y `dev` (`bd07db4`) tienen el mismo contenido.
- Versión `0.12.0` alineada en `VERSION`, `frontend/package.json`, `frontend/package-lock.json`, README y esta sección (`tests/test_version.py`); tag anotado `v0.12.0` sobre `2768c1c`.

## [0.11.0] - 2026-12-23

Vigilancia de mercado automática y propia para cafeterías, Club Fadwa con vencimiento programado y actividad de competidores. Una migración (`0153`, solo un CHECK); no se aplica en producción sin orden.

### Corregido (#248, #249, #250, #256 y #260)
- **Descubrimiento de competidores** (#248): 12 s por servidor de mapas y 40 s como tope por categoría (antes 3 × 30 s dejaban el ciclo colgado en Railway); el mensaje distingue «tiempo de espera agotado».
- **Nombre del competidor** (#250): un sitio registrado por su dominio toma el nombre comercial de su propia página (`og:site_name`, JSON-LD o `<title>` sin «Carta»/«Menú»); nunca pisa un nombre puesto por una persona.
- **Pruebas HTTP** (#249) de `vigilancia/ejecutar`, `fuentes/aprobar-descubiertas`, `actividad` y `socios/exportar.csv`: permisos por rol, cuerpo inválido, cabeceras del CSV y datos enmascarados.
- **Reglas de puntos fijadas contra la referencia PHP** (#256): 1 punto por $100, punto = $5, canje en pesos mínimo 200, vigencia 12 meses; el rechazo bajo el mínimo se prueba en el flujo real del POS.
- **Versión** (#260): `0.11.0`.

### Corregido (fidelización, fidelidad con la referencia PHP)
- **Vencimiento a 12 meses de calendario:** el lote vencía a 360 días (30 × 12), unos 5 a 6 días antes; ahora usa meses de calendario como `DATE_ADD` del PHP.
- **Puntos vencidos ya no resucitan:** el canje creaba un «lote puente» con la diferencia entre el saldo y los lotes vigentes, que incluía lo vencido, y le daba 12 meses nuevos. Ahora lo vencido se descuenta con un movimiento inmutable `vencimiento` (migración `0153`, reversible) antes de validar el saldo; el puente solo cubre saldo migrado sin lotes.
- **Campañas por WhatsApp:** `GET /campanas/elegibles?canal=whatsapp` exige consentimiento explícito además de no estar en opt-out.

### Corregido (vigilancia de mercado, tras probarla contra cartas reales de Chillán)
- **Descubrimiento:** OpenStreetMap devolvía 502 y se contaba como error; ahora se prueban tres servidores públicos en orden, 429/502/503/504 dejan el descubrimiento *diferido*, hay 8 s de pausa entre categorías y el log dice qué falló. Facebook, Instagram, Google y los agregadores de delivery ya no se registran como fuente web (su `robots.txt` no deja leerlos).
- **Cuota:** las fuentes del sistema nacían con 100 ítems por día y una carta real trae 100 a 250, así que no se guardaba nada; ahora 400. El tamaño máximo de página sube de 512 KB a 2 MB (cartas con imágenes en línea).
- **Extractor:** una variante de un producto desconocido ya no hereda la confianza del anterior; catálogo ampliado (Nescafé, Express, goteado, brunch, berlín, cinnamon roll, churros, hot cakes y plurales); lo que no es de cafetería (platos de restaurante) queda como observación y **no genera señal**: sobre dos cartas reales, de 168 señales pendientes de revisión se pasó a 0, con 114 señales de cafetería de confianza suficiente.
- **`MERCADO_URLS_SEMILLA`:** sitios de cafeterías indicados por configuración, que quedan pendientes de aprobación. En Chillán, OpenStreetMap encontró 25 cafeterías y solo 1 con sitio web.

### Agregado
- **Actividad de competidores** (IN-01, IN-02 e IN-03; #198, #199, #200): `GET /cafeteria/mercado/competidores/{id}/actividad` con matriz día × hora en hora de Chile y los 3 mejores tramos (menos de 20 publicaciones: «muestra insuficiente»), top 10 de hashtags con variación contra el período anterior e interacción pública agregada. Solo fuentes aprobadas con fecha de publicación real (API oficial u OSINT); la web pública no entra, porque guarda la fecha de captura. No se guardan comentarios ni quién comenta (RF-085), por eso los temas de comentarios no se calculan y la respuesta lo dice. Vista en el informe por competidor. Sin migraciones; 5 pruebas de backend y 1 de front.
- **Pantallas de `/gestion` para la vigilancia de mercado y el Club**: en «Competencia», sección «Vigilancia automática» con «Revisar ahora» y aprobación en bloque de las fuentes que descubrió el sistema (con motivo); en «Fidelización», «Descargar socios (CSV)». Solo front; helpers con pruebas.
- **Fidelización: barrido de vencimientos programado, saldos sin puntos vencidos y CSV de socios** (sobre #240): `fidelizacion_tareas.py` corre `expirar_vencidos` (idempotente) al arrancar y cada día a las 03:30 de Chile con candado entre instancias; apagado por defecto (`FIDELIZACION_BARRIDO=1`, `FIDELIZACION_BARRIDO_HORA`). Mientras tanto, caja, ficha de cliente, salón e inteligencia muestran el saldo **vigente** (`saldo_vigente_sql`: descuenta en la lectura los lotes vencidos que aún no se barrieron). `GET /cafeteria/fidelizacion/socios/exportar.csv` (permiso `gestionar_fidelizacion`, auditado): puntos vigentes, por vencer a 30 días y consentimientos, con teléfono y RUN enmascarados a los últimos 4 y celdas neutralizadas contra inyección de fórmulas. Sin migraciones. 6 pruebas nuevas.
- **Vigilancia de mercado automática y propia para cafeterías** (SDD-14, RF-076 a RF-079; IN-05/IN-06 de #202 y #203): worker `sistema:vigilancia-mercado` que descubre competidores (OpenStreetMap) y registra sus sitios como fuentes pendientes; las aprueba una persona en bloque (`POST /cafeteria/mercado/fuentes/aprobar-descubiertas`; el worker nunca aprueba, por construcción). Corre en franjas fijas de hora de Chile (por defecto 09:00 y 16:00; `MERCADO_VIGILANCIA=1`, `MERCADO_HORARIOS`, `MERCADO_ZONA`, `MERCADO_CATEGORIAS`), se pone al día si un reinicio le hizo perder la franja y usa un candado de PostgreSQL entre instancias. `POST /cafeteria/mercado/vigilancia/ejecutar` lo dispara a demanda. **Extractor propio de cartas de cafetería** (`extractor_cafeteria.py`, sin LLM ni servicios de pago): JSON-LD y HTML con encabezados como categoría, equivalencias (Capuccino = Cappuccino = Capuchino), tamaños (chico, grande, 12 oz), combos, promociones y vigencia; sigue hasta 3 páginas de carta del mismo sitio (HTTPS, anti-SSRF y robots.txt). Cada observación nueva pasa a señal de precio automáticamente, por lo que la comparativa y las alertas ya reciben datos; un cambio de precio queda como observación y señal nuevas (historia). Sin migraciones. 19 pruebas nuevas.
- `POST /cafeteria/fidelizacion/vencimientos/procesar`: barrido de vencimientos de la empresa (para una tarea programada; pendiente de programar).
- **Operación en vivo del salón e Inteligencia de Salón** (#223): migración `0150` (responsable, comensales, Club, estado fino, historial); señales en `/salon` (minutos, alerta suave, insignia Club/Nuevo, resumen de ocupación); endpoints de asignación/estado; dashboard «Inteligencia de salón» en `/gestion` con KPIs p50/p90, zonas, mapa de calor, Club vs nuevos, equipo y exportación CSV/Excel.
- **Pasarelas de pago** (#222): pestaña en `/gestion`, migración `0149`, endpoints `/cafeteria/pasarelas` con credenciales cifradas y enmascaradas (Getnet, Webpay Plus, Mercado Pago, Khipu, Flow); webhook real en `/api/v1/public/webhooks/pasarelas/{proveedor}` (firma HMAC; nunca 404); `PASARELAS_SECRETO_MAESTRO` obligatorio fuera de pruebas/demo.
- **Barrera pago → QR** (#221): el código/QR de retiro y la comanda solo se liberan tras pago confirmado; `enviar_comanda` rechaza pedidos web impagos con 409; celular chileno `+56 9` obligatorio en el pedido web; aviso de «pedido listo» con enlace WhatsApp en caja.

## [0.10.1] - 2026-12-22

Orden de las vistas: se acaba el scroll interminable. Solo front; sin migraciones ni cambios en la API ni en el contrato.

### Cambiado
- **Tablas de todas las pantallas** (bodega, caja, carta, efectivo y gestión; 59 tablas): van dentro de un contenedor con altura máxima (62 % de la pantalla) y encabezado fijo, en vez de alargar la página.
- **Pestañas de `/bodega`**: tira compacta de botones redondeados (en celular, desplazable en horizontal) en lugar de una grilla de varias filas.
- **Paneles densos** (lista de compras de la semana, etc.): menos aire entre párrafos; la lista de pedidos de internet en la caja se acota a 40 % de la pantalla con su propio desplazamiento.
- **Inventario total** (`/bodega`): paginado de 15 en 15 con «Anterior / Siguiente» y rango visible; la tabla ocupa dos tercios del ancho y los lotes un tercio.

### Agregado
- `frontend/lib/paginar.js` y `frontend/lib/Paginacion.js` (paginación reutilizable) y `frontend/tests/paginar.test.mjs`.

## [0.10.0] - 2026-12-22

Inteligencia de mercado a la vista (issues #202, #203, #204, #205 y #206) e integración de las mejoras de usabilidad de otra persona (PR #215). Sin migraciones propias (la `0147` es del PR #215); sin cambios en el contrato público ni en el SDD v1.1.

### Agregado
- **Pestaña «Competencia»** en `/gestion` y cuatro consultas de solo lectura en `/cafeteria/mercado` (permiso `ver_inteligencia_mercado`; no recolectan, no escriben y no cambian precios ni carta):
  - **Estado de las fuentes** (`GET /fuentes/estado`, #206): por fuente, estado, licencia y vigencia, consumo de la cuota diaria, costo del mes contra el presupuesto, última recolección, bloqueos 401/403/429 de 30 días y avisos (aprobación pendiente, licencia por vencer o vencida, sin uso comercial, cuota o presupuesto al 80 %, última recolección fallida). Lo más grave primero.
  - **Comparativa de precios** (`GET /comparativa-precios`, #202): por producto y competidor, precio actual, anterior y variación; promociones vistas en los últimos 14 días; y, si se indica el local, la diferencia contra la carta de Fadwa («cobra 6,2 % menos»). Solo cuentan señales aprobadas; cada dato muestra fuente, fecha y confianza.
  - **Alertas de precio y promociones nuevas** (`GET /alertas-precios`, #204): cambios entre las dos últimas lecturas iguales o mayores a un umbral configurable, y ofertas vistas por primera vez, con competidor, producto, valor anterior y nuevo y enlace a la fuente.
  - **Informe por competidor** (`GET /competidores/{id}/informe`, #205): ficha, fuentes con su licencia y si sus datos están vigentes (marca los que no), precios, promociones, actividad, calidad y fecha de corte; exportable a planilla (`?formato=csv`, con las celdas protegidas contra fórmulas).
- **Descubrimiento por zona en pantalla** (#203): buscar negocios por zona y categoría desde `/gestion`; los negocios quedan registrados con su sitio como fuente **pendiente de aprobación**.
- Pruebas: servicio (`test_vistas_mercado.py`), HTTP (permisos, formato, exportable) y front (`competencia.test.mjs`).

### Integrado (PR #215, `mikhailjsb`)
- Usabilidad operativa y accesibilidad: caja con resumen fijo, contadores en tarjetas, buscador y filtro por estación; bodega con búsqueda y filtros y scroll horizontal; títulos `h1` y controles de al menos 32 px en las pantallas; el aviso de promociones sin política responde vacío y la clave de avisos ya no da 404 (los hallazgos de la revisión de interfaz del 22 de diciembre).
- Migración `0147_fk_empresa_negocio`: integridad referencial de `empresa_id` en tablas de negocio (antes sin clave foránea).

### Integrado (PR #216, `mikhailjsb`)
- Endurecimiento de la sesión y del servicio: cookie `SameSite=Lax`, verificación de origen (`Sec-Fetch-Site`) en las escrituras, pool de conexiones a PostgreSQL (nueva dependencia `psycopg-pool`) y sin cabecera `X-Powered-By`.

### Integrado (PR #217, `mikhailjsb`)
- Plano del salón al estilo Fadwa: plantilla de la Oficina N°14 con ambientes (entrada, interior, zona cultural, patio) y mobiliario del local; edición con íconos de lápiz y basurero al seleccionar una mesa, ambiente u objeto; en la caja, la carta agrupada por categoría y el plano ampliable.

### Pendiente de estas historias
IN-01 (horas de publicación), IN-02 (hashtags), IN-03 (interacción agregada) y IN-04 (contacto público) siguen abiertas: dependen de publicaciones de redes sociales, una fuente que exige aprobación y licencia comercial (RF-085) y hoy es solo experimental. La paginación del descubrimiento para zonas muy grandes tampoco está hecha.

## [0.9.0] - 2026-12-22

Plano del salón y pedidos de internet a la vista. Dos migraciones nuevas (`0145`, `0146`), ambas reversibles. Sin cambios en el contrato público ni en el SDD v1.1.

### Agregado
- **Plano del salón** (`/salon`, ADR-0026): el local dibujado a escala con su mobiliario fijo; cada mesa tiene posición, forma (cuadrada, redonda, rectangular), medidas, giro y asientos. Se **arrastran con mouse o dedo** (se alinean cada 10 cm y no salen del local), se avisa en rojo cuando una mesa se pisa con otra o con el mobiliario, y se puede mover con flechas. Ver el plano lo puede quien ve el local; cambiarlo, administración y gerencia.
- **Agregar una o varias mesas** (hasta 20 de una vez, en lugares libres), **numerarlas en orden** de lectura, y **guardar una mesa fuera del salón** (p. ej. durante un evento) sin perder su QR ni su historial.
- **Juntar y separar mesas:** elegir 2 o más (Mayús, o «Elegir varias al tocar» en pantalla táctil) y juntarlas en una que ocupa el rectángulo que las cubre y suma asientos; «Separar» las devuelve a su lugar. No se juntan mesas con cuenta abierta.
- **Distribuciones** guardadas («Normal», «Evento»…): foto de la posición y estado de cada mesa; «Aplicar» vuelve a ella con un clic y avisa si alguna mesa con cuenta abierta no se pudo guardar.
- **Plano en la caja:** las mesas se ven y se abren sobre el plano (con alternativa «Lista»).
- **Plano de la Oficina N°14** (Edificio Los Roques) como plantilla inicial: las medidas de cada equipo son las rotuladas en los planos de la cafetería; las posiciones son aproximadas y se corrigen arrastrando.
- **Pedidos de internet en la caja:** panel propio con código de retiro, nombre, estado y saldo (`GET …/pedidos-web`), y contador «Internet» en la barra (`web` en `…/estaciones/resumen`). Antes se mezclaban con los pedidos para llevar.
- Migraciones `0145_salon_plano_y_distribuciones` (columnas de posición en `mesas`, `planos_salon`, `distribuciones_salon`) y `0146_mesas_fusion`, con su reversión probada.

### Cambiado
- La caja y los contadores usan solo mesas activas; una mesa guardada fuera del salón no aparece.

## [0.8.0] - 2026-12-22

Primera carga de datos reales de inventario, contadores por estación y ajustes de ingreso y accesos. Sin cambios de contrato público ni de esquema de base de datos.

### Agregado
- **Contadores de pendientes por estación** (cocina, barra, vitrina) en la barra superior de todas las pantallas del local y en el monitor fijo de cocina (`/cocina?...&pantalla=1`): por estación, unidades por preparar y listas por entregar, con refresco cada 10 s; cada contador lleva a su estación y se tiñe de ámbar si hay algo por preparar. Servicio: `GET /cafeteria/sucursales/{id}/estaciones/resumen` (no cuenta canceladas ni otros locales; prueba en `test_operacion.py`).
- **Mantenedor de inventario:** `POST /cafeteria/sucursales/{id}/inventario/importar` carga insumos y recetas desde un archivo preparado por la persona (los datos NO van en el repositorio). Idempotente; no adivina (unidad inválida, repetidos, insumos o productos inexistentes se informan y quedan fuera); una receta nueva crea una versión del producto con el mismo precio y estación (RF-010) y queda vigente donde lo estaba la anterior; no cambia la unidad de un insumo existente. `scripts/cargar_inventario_real.py` lee los CSV locales, hace simulacro por defecto y envía con `--aplicar`. Prueba en `test_accesos.py`.

### Cambiado
- **Accesos:** usa la barra común (marca, pantallas, Mi cuenta, Salir); el formulario va en su propia tarjeta («Dar un acceso»); cada cuenta es una tarjeta con insignias (2 pasos, Google) y sus roles como etiquetas con «×» para quitar. Medido a 1440 y 390 px.

### Corregido
- El botón «Listo» de la cocina ya no se parte en dos líneas; los números de los contadores usan cifras alineadas (el «0» serif se leía como «o»).
- **Ingreso con Google sin 2FA activo:** el servidor ya dejaba entrar para enrolarse, pero `/` recibía 403 de `/cafeteria/yo` y volvía a mostrar el formulario de ingreso. Ahora consulta `GET /sesion` (`mfa_pendiente`) y va a «Mi cuenta» con los 3 pasos. Prueba nueva en `tests/cuenta.test.mjs`.


## [0.7.1] - 2026-12-22
Parche de experiencia de uso; sin cambios de API, contrato ni base de datos.
### Cambiado
- **Ingreso (`/login`) y «Mi cuenta»:** tarjeta con el logo de Fadwa, borde dorado y los colores del sitio; «Entrar con Google» pasa de enlace suelto a botón con separador; vínculo «← Volver al sitio de la cafetería».
- **«Mi cuenta» con 2FA obligatorio sin activar:** ya no ofrece «Ir a la caja» ni «Accesos» (el servidor responde 403 hasta activarlo); muestra 3 pasos numerados para enrolar el autenticador y «Salir».
- **Enlaces** del front con el verde de la marca (antes azul del navegador) y foco visible en dorado.

### Confirmado (no es un defecto)
- El súper administrador `admin` ingresa con usuario y clave (`POST /sesion` 200) pero queda en «Mi cuenta» hasta enrolar su 2FA; es el diseño de B-18. Verificado en Firefox contra staging.

## [0.7.0] - 2026-12-21

Agrupa lo acumulado desde `0.6.0` (las etiquetas `0.6.1` y `0.6.2` no tuvieron sección propia) y las novedades del 2026-12-21. El contrato público de la API sube a **`0.6.0`** (aditivo: código de retiro y QR del pedido).

### Agregado (pedido por internet: código de retiro y QR)
- **Código de retiro corto** (5 caracteres sin I, L, O, 0 ni 1, único por local) en cada pedido hecho por internet (`pedidos_publicos.codigo_retiro`, migración `0144`, reversible) y **QR** del código (`GET /api/v1/public/orders/{token}/pickup-qr`). El token largo sigue siendo el enlace privado de seguimiento. Contrato público `0.6.0`.
- **Caja:** campo «Retiro de pedido web» para escanear (lector USB) o teclear el código; abre la cuenta del pedido para entregarlo y cobrarlo (`GET /cafeteria/sucursales/{id}/pedidos-web/{codigo}`, solo de ese local; no expone el token).

### Versionado
- La versión vive en `VERSION` (fuente única); la leen la API (`GET /version`, metadatos de OpenAPI) y el frontend (`package.json`). `tests/test_version.py` impide que el README, el frontend o este archivo se desalineen. `fadwa-landing` adopta versionado propio (`VERSION`, `GET /health`) alineado con esta etapa.

### Agregado (2026-12-21: staging operable, accesos y costos)
- **Ingreso con Google en el front** (botón «Entrar con Google», ruta `/login` para el retorno del 302, paso del código de dos pasos) y **alta guiada del 2FA** en `/cuenta`. `POST /sesion` informa `segundo_factor_requerido` y el ingreso lleva directo a activarlo (ADR-0021).
- **Estructura inicial al arrancar** (`servicio/estructura.py`): empresa, unidad y primer local si faltan, con el RUT de `EMPRESA_RUT` (nunca inventado). **Accesos por local** (`servicio/accesos.py`, `GET/POST /accesos`, `/accesos/retirar`, pantalla `/accesos`) y súper administrador con todos los roles de cafetería (ADR-0022).
- **Mantenedor de carta y mesas:** `POST /cafeteria/sucursales/{id}/carta/importar` (idempotente, sin publicar) y `POST /cafeteria/sucursales/{id}/mesas/asegurar`; botones en `/carta`.
- **Cabeceras de seguridad** en landing (CSP estricta, HSTS, COOP/CORP…), front (HSTS) y API (CSP por defecto), con favicon real y lista de archivos servibles en la landing (ADR-0023).
- **Costos y precios, fase 1** (`servicio/costos/`): motor `Decimal` (margen ≠ markup, IVA recuperable, parámetros con vigencia, escenarios sin efecto), ETL de planillas con vista previa, auditoría de rentabilidad por producto y SDD en `specs/costos-inventario/`.
- **MER y MR** generados del esquema real (`docs/architecture/modelo-relacional.md`), diagramas actualizados (`docs/architecture/diagramas.md`) y runbook de staging (`docs/runbooks/staging-railway.md`).
- **Verificación en Firefox contra staging:** `scripts/e2e_firefox_staging.py` (54 PASS), `scripts/e2e_roles_firefox.py` (10 PASS), `scripts/capturas_pantallas.py` (16 de 16), más el dossier de aceptación (`scripts/dossier_aceptacion.py`) y el borrador del acta v1.1.

### Cambiado
- Diseño del front: ancho máximo y márgenes, campos y botones de la misma altura, pestañas en grilla, acciones de mantenedor en tarjetas. La pantalla de fidelización conserva su propia CSP.
- La landing nunca publica una carta vacía (`502`) ni reemplaza una carta visible por una vacía.

### Corregido
- El despliegue de staging fallaba al arrancar porque no existía la fila de la empresa (clave foránea de `membresias`).
- La CSP de la API pisaba la de `/admin/fidelizacion/`.
- Un envío del formulario de ingreso antes de cargar la página era un `GET` con la clave en la URL.
- `matriz de trazabilidad`: RF-032 citaba pruebas retiradas del registro de bodega aparte (reemplazado por el inventario por ubicación, ADR-0015).
- `README` y documentos de control con cifras desactualizadas (migraciones, pruebas).

### Agregado (inteligencia de negocio sobre fuentes abiertas)
- **OSINTgram experimental (RF-077)**: seguimiento comercial de cuentas de negocio vía HikerAPI, detrás de `OSINTGRAM_EXPERIMENTAL_HABILITADO` y `HIKERAPI_KEY`; solo métricas de publicación, sin ubicaciones ni personas.
- **Fuente `web_publica` (RF-077)**: lee cartas, promociones y catálogos abiertos respetando robots.txt y extrae líneas con precio. Migraciones `0142` y `0143`, reversibles.
- **Descubrimiento de competidores (RF-076)**: `POST /cafeteria/mercado/descubrir` busca negocios por categoría y zona en OpenStreetMap, sin límite de país o región; registra competidores y fuentes pendientes de aprobación.
- **Historias de usuario de inteligencia de negocio**: `docs/diseno/INTELIGENCIA_NEGOCIO_HISTORIAS.md` e issues IN-01 a IN-09.

### Agregado (cierre de integraciones, simuladas)
- **Conciliación Getnet (RF-041, SDD-02, SDD-11)**: lote sintético idempotente conciliado contra los pagos con tarjeta, diferencias con decisión humana, confirmación incierta pendiente sin duplicar el efecto, subtotal por turno. Migración `0138`. Modo real bloqueado hasta VT-03.
- **Documento de venta (RF-042, SDD-02, CP-02.04)**: un documento por pago (voucher, DTE simulado, transferencia sin tratamiento), sin duplicar, conciliación única del resultado incierto; no válido tributariamente. Migración `0139`. Bloqueado hasta VT-01.
- **Crédito empresarial: facturación mensual y cobranza (RF-014, RF-043, SDD-04)**: factura mensual por cliente y período, doble facturación rechazada, abonos de solo inserción, cuenta corriente y documentos simulados. Migración `0140`. Bloqueado hasta VT-02.
- **Contabilidad en Nubox y personal en Previred (RF-044, RF-045, SDD-16)**: lotes de exportación sin duplicar con reverso, turnos con historia, remuneraciones estimadas sin valor legal solo para gerencia. Migración `0141`. Bloqueado hasta VT-04.
- **Financiamiento empresarial (RF-005, SDD-18)** (`0128`), **simulación de precios (RF-081)** (`0129`), **experimentación comercial (RF-083)** (`0131`) y **memoria y aprendizaje (RF-084)** (`0132`), todos simulados y sin tocar carta ni precios.
- **Modelo de ramas**: solo `dev`, `qa` y `main`. La línea en memoria (#143 a #146) quedó archivada en las etiquetas `archivo/*`.

### Agregado
- **Colector autorizado de mercado (`api_oficial` / `manual`) y panel `/gestion → Mercado y eventos` completo (`RF-076`–`RF-078`, `RF-085`)**: nuevo módulo `servicio/cafeteria/colector_mercado.py` con protección SSRF (solo HTTPS público), parseo de Meta/Instagram Graph API comercial (`data[]`) y catálogos JSON públicos, bloqueo explícito de ejecución automática de `osintgram_experimental` por cumplimiento `RF-085`, endpoints `GET /cafeteria/mercado/observaciones`, `GET /cafeteria/mercado/senales` y `POST /cafeteria/mercado/fuentes/{id}/sincronizar`, y formularios completos en `frontend/app/gestion/mercado.js` (71 pruebas front PASS).
- **Paneles operativos completos en `/gestion` para integraciones simuladas (`frontend/app/gestion/`)**: nuevas pestañas **Getnet y DTE (sim.)** (`RF-041` / `RF-042`), **Crédito empresas (sim.)** (`RF-014` / `RF-043`) y **Nubox y personal (sim.)** (`RF-044` / `RF-045`) con aviso explícito de modo simulación, validaciones en `frontend/lib/gestion.js` y **26/26 rutas** verificadas contra OpenAPI (**70 pruebas PASS** en `frontend/tests/`).
- **Integraciones externas simuladas (migraciones `0138`–`0141`)**: conciliación Getnet (`RF-041`), documentos de venta (`RF-042`), crédito empresarial y facturación mensual (`RF-014`/`RF-043`), contabilidad Nubox (`RF-044`) y personal/Previred (`RF-045`); modo real bloqueado por configuración hasta evidencia VT-01..VT-04.
- **Carta comercial pública (contrato `0.5.0`)**: categorías comerciales (`subtitle`/`note`/`extra`/`position`), presentación de producto (`description`/`note`/`orden`/`externo_id`), variantes congeladas en la revisión publicada y `station` (estación de preparación). Migración `0137` reversible.
- **Importador idempotente** del snapshot real `database/seeds/carta/fadwa-menu-snapshot-2026-12-18.json` (7 categorías, 137 ítems, 11 variantes) vía `python -m servicio.importar_carta`; carga en borrador operativo **sin** autopublicar (RF-010).

### Corregido
- **Respaldo/restauración PG 16 ↔ dumps pg_dump 17+**: sanitiza `SET transaction_timeout` en dump y restore (`servicio/cafeteria/respaldo.py`).
- **Aislamiento de `test_importacion_productos`**: base desechable obligatoria con `DATABASE_URL_TEST` (v1-issue-11).

### Seguridad
- **Rate limit directo por IP y monitoreo de abuso en `/api/v1/public/*`** (`servicio/public/limite.py`, ADR-0020): presupuestos independientes de lectura (`PUBLIC_READ_RATE_MAX`, default 180/min) y envío de pedidos (`PUBLIC_ORDERS_RATE_MAX`, default 60/min) con respuesta `429 limite_tasa` + `Retry-After`, registro estructurado de eventos de abuso (`qr_invalido`, `pin_incorrecto`, `mesa_bloqueada`, `mesa_ocupada`, `qr_cerrado`, `limite_tasa`) sin exponer secretos y alerta `alerta_abuso_publico` al superar `PUBLIC_ABUSE_ALERT_UMBRAL`.
- Prueba dedicada de rechazo de **QR de otra sucursal** (`test_qr_de_otra_sucursal_se_rechaza_y_cada_sucursal_opera_aislada`, RF-050 + RF-052).

### Documentación y evidencia
- Incorporado el checklist de auditoría `docs/auditoria/PROMPT_EXPERTO_VERIFICACION_SDD.md` (actualizado al estado `v0.6.0`) e indexado junto con `docs/fase-0/` en `docs/README.md`.
- Incorporadas las corridas locales E2E (`e2e_vivo_*`, `e2e_carta_*`, `e2e_public_20261218T130739Z.json`, `e2e_roles_20261218T130755Z.json`) y actualizado `EVIDENCE_INDEX.md` con todas las ejecuciones de `2026-12-16` a `2026-12-18` (incluida la corrida `v0.6.0` de 401 PASS).

## [0.6.0] - 2026-12-18

### Agregado
- **Frontend administrativo y operativo completo (`frontend/`)**: nueva pantalla **`/gestion`** (Ventas y márgenes SDD-12 + estadísticas D-14 con descarga CSV, Fidelización y puntos con opt-out, Financiamiento empresarial, Competidores/fuentes/tendencias/eventos locales/experimentos/memoria y Salud de integraciones); conciliación bancaria segregada en **`/efectivo`**; pestaña **Descongelación por porciones** en **`/bodega`**; pestañas **Ciclo de vida / discontinuación** y **Simulación de precios y promociones** en **`/carta`**. 69 pruebas unitarias en `frontend/tests/` (46/46 rutas front↔back verificadas).
- **Custodia y conciliación bancaria de depósitos (RF-074, SDD-11, CA-11.01)**: conciliación segregada por Finanzas/Gerencia contra cartola bancaria con registro de excepciones y bloqueo de auto-conciliación. Ruta `POST /cafeteria/custodia/depositos/{deposito_id}/conciliar`, permiso `conciliar_depositos` y migración `0135` reversible.
- **Fidelización ledger de puntos y migración reconciliada (RF-051, SDD-13, CA-13.01)**: acumulación y reversa idempotentes por referencia de venta, canjes concurrentes con `FOR UPDATE` sin sobregiro, exclusión estricta por opt-out de campañas y ensayo de migración bloqueado ante discrepancias. Rutas `/cafeteria/fidelizacion/...` y migración `0136` reversible.
- **Respaldo y restauración verificada (RF-062, CP-06.05, CA-19.07)**: utilidad `servicio/cafeteria/respaldo.py`, runbook `docs/runbooks/respaldo-restauracion.md` y prueba automatizada `pg_dump` → `psql` que concilia ventas, pagos, kardex, turnos y cierres diarios.
- **Enrutamiento público multisucursal (RF-052, SDD-17, CA-17.02)**: parámetro opcional `?branch=<sucursal_id>` en `/api/v1/public/catalog|categories|availability|orders` para operar múltiples sucursales con cartas publicadas independientes.
- **Inteligencia de mercado y gobernanza de fuentes e IA (RF-076..RF-080, RF-085, SDD-14, CA-14.01..05 y CA-14.10)**: competidores y fuentes comerciales con segregación de aprobación, recolección OSINT con deduplicación, cuotas y manejo 429/401/403, normalización de señales sin inferir precios ausentes, análisis de tendencias sin doble conteo de locales, eventos locales con punto de equilibrio vs aforo y cancelación con revisión, y defensa contra prompt injection / vista POS de solo lectura. Rutas `/cafeteria/mercado/...` y migración `0134` reversible.
- **Inteligencia comercial interna y estadísticas D-14 (RF-075, RF-053, SDD-12, CA-12.01)**: métricas de unidades netas, margen histórico congelado, quiebre de stock vs disponible sin ventas, separación de cobranza diferida, exportación CSV con cobertura y estadísticas D-14 por día/semana/mes/hora/tipo sin descuentos ni devoluciones. Rutas `/cafeteria/inteligencia/...`.
- **Ciclo de vida del catálogo y discontinuación (RF-073, SDD-10, CA-10.01)**: evaluación de inactividad en ventana configurable (propuesta inicial 90 días), bloqueo por recetas vigentes u órdenes abiertas, archivo lógico diferenciando SKU temporal vs discontinuado sin borrado y reactivación autorizada. Rutas `/cafeteria/catalogo/ciclo-vida/...` y migración `0133` reversible.
- **Promociones y merma (RF-082, SDD-14, CA-14.07)**: política de margen mínimo aprobada por Gerencia, propuestas de descuento/combo sobre lotes aptos próximos a vencer con merma evitable y canibalización, aprobación segregada sin mutar carta. Rutas `/cafeteria/promociones/...` y migración `0130` reversible.
- **Financiamiento empresarial (RF-005, SDD-18), simulación de precios (RF-081, SDD-14), experimentación comercial (RF-083, SDD-14) y memoria y aprendizaje (RF-084, SDD-14)**: migraciones `0128`, `0129`, `0131` y `0132` reversibles en `dev`.
- **Operabilidad de integraciones (RF-063, SDD-19, CA-19.08)**: los fallos de un consumidor de la bandeja de salida quedan registrados con ámbito, operación e intentos (solo la clase del error, sin carga ni mensaje), al tercer intento sale un aviso a administración y gerencia, y una persona autorizada reintenta. Rutas `/cafeteria/operabilidad/...`, permisos `ver_operabilidad` y `reintentar_integracion`, runbook `docs/runbooks/operabilidad-integraciones.md` y migración `0127` reversible.
- **Descongelación por porciones (RF-071, SDD-08, CA-08.01)**: condición de guardado de cada lote y descongelación de porciones sin crear stock, con vencimiento efectivo, propuesta por FEFO y aprobación humana. Rutas `/cafeteria/descongelacion/...`, permiso `descongelar` (producción, bodega, administración). Simulada hasta que haya protocolo sanitario aprobado (VT-07). Migración `0126` con su reversión.

### Seguridad
- **Token de QR de mesa opaco** (ADR-0020, enmienda 2026-12-18): deja de ser un cuerpo legible firmado (`empresa|sucursal|mesa|época|exp`) y pasa a ser un string aleatorio de 256 bits (`secrets.token_urlsafe(32)`). La base guarda solo su HMAC (`mesas_qr.token_hash`) y la expiración (`expira_en`); la migración `0124` agrega ambas columnas. **Los QR ya impresos dejan de valer: hay que emitirlos de nuevo.**
- La respuesta pública `POST /orders` ya no devuelve `mesaId` (contrato `0.4.1-qr-opaco`).
- Ids internos nuevos con UUID4 completo (128 bits) en lugar de 48 a 64 bits truncados. Los ids existentes no cambian; los patrones `DOC-…` aceptan de 12 a 32 hex.

### Documentación
- README reescrito y actualizado a `0.6.0`: estado real, `/gestion`, 60 migraciones, pruebas (`401 PASS` backend / `69 PASS` front) y guía de integración (`docs/runbooks/integracion-ecosistema.md`).
- Runbooks nuevos: `docs/runbooks/operabilidad-integraciones.md`, `docs/runbooks/respaldo-restauracion.md` y `docs/runbooks/integracion-ecosistema.md`.
- Índices actualizados: `docs/README.md`, `docs/runbooks/README.md` y `evidence/README.md`.

### Pruebas
- Harness del backend: **401 PASS, 0 FAIL, 0 SKIPPED** (`evidence/runs/20261218T154805Z_78438ca6.json`).
- Frontend: **69 PASS, 0 FAIL** (`node --test tests/*.test.mjs`) + **46/46 rutas** front↔back verificadas.
- Landing (`fadwa-landing`): **50 PASS, 1 SKIPPED, 0 FAIL**.
- Estado de los requisitos implementables SDD v1.1: **TESTED**; ninguno **ACCEPTED** hasta la firma del Acta v1.1 de Gerencia.

## [0.5.0] - 2026-12-17

### Agregado
- **Carta y QR** (`/carta`, gerencia y administración): cambiar precio por local con versión nueva y receta copiada, ver qué difiere de la carta pública, publicar la carta con motivo, emitir/rotar el QR y PIN de cada mesa y cerrar o abrir sus pedidos por QR (RF-010, RF-050).
- Endpoints internos: `POST /cafeteria/sucursales/{s}/productos/{p}/precio`, `GET /cafeteria/sucursales/{s}/carta-publica`, `GET /cafeteria/sucursales/{s}/mesas-qr`. Emitir un QR devuelve además `enlace` y `qr_svg` si `ORIGEN_LANDING` está definido.
- **Comprobante interno imprimible** en caja (ancho de ticket, no tributario; RF-042 sigue bloqueado por VT-01).
- **Monitor fijo de cocina** (`/cocina?estacion=<cocina|barra|vitrina>&pantalla=1`): letra grande, sin menú, pantalla encendida.
- Hoja imprimible de **QR y PIN por mesa** (`scripts/qr_mesas.py`, `docs/qr-mesas-demo.html`, ignorada por git).
- `scripts/codigo_totp.py` (código 2FA de la demo), `scripts/e2e_carta.py` (E2E con Chrome visible, 12/12).
- Documentación: `docs/manual/Manual-de-usuario-Fadwa.{html,pdf}`, guía de prueba simplificada, mapa de direcciones y accesos en `docs/runbooks/demo-local.md`.
- `demo_local.py` acepta `DEMO_BASE` y `DEMO_PORT` para una demo aislada.

### Corregido
- La barra superior desbordaba en celular (390 px) en Caja, Cocina y Carta y QR.

### Pruebas
- Harness del backend: 254 PASS, 0 FAIL (244 base + 10 nuevas). Front: 64 pruebas.
- Estado de los requisitos: TESTED; ninguno ACCEPTED (falta la revisión de Gerencia).

## [0.4.x] - 2026-12-16
- API pública `/api/v1/public`, carta publicada por revisiones, pedidos públicos, QR de mesa firmado con PIN (ver `docs/bitacora/2026-12-16.md`).
