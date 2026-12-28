# Vigilancia de mercado (competencia, rubro cafetería)

Qué hace: dos veces al día (hora de Chile) descubre cafeterías de la zona, lee su carta pública y guarda precios y promociones con historia. No hay captura manual.

## Activar
Variables del servicio `platform` (Railway):

| Variable | Valor | Efecto |
|---|---|---|
| `MERCADO_VIGILANCIA` | `1` | Enciende el hilo (apagado por defecto) |
| `MERCADO_HORARIOS` | `09:00,16:00` | Franjas, hora de Chile; acepta una o más |
| `MERCADO_ZONA` | `Chillán` | Zona para el descubrimiento |
| `MERCADO_URLS_SEMILLA` | `https://a.cl/carta,https://b.cl` | Sitios de cafeterías a vigilar, además de los descubiertos. Quedan pendientes de aprobación |
| `MERCADO_CATEGORIAS` | `cafeteria,panaderia,pasteleria,tienda_cafe` | Categorías a descubrir (una vez al día, en la primera franja) |

Requiere `TAREAS_DE_FONDO` distinto de `0`. Si el servicio se reinicia y se perdió la última franja, se pone al día al arrancar.

## Flujo y gobernanza
1. El sistema descubre y registra fuentes **pendientes** (`registrado_por = sistema:vigilancia-mercado`).
2. Una persona con `aprobar_fuente_mercado` las revisa y aprueba (`POST /cafeteria/mercado/fuentes/aprobar-descubiertas`, con motivo; opcionalmente solo algunas).
3. En cada franja se leen las fuentes `aprobadas`, vigentes y con uso comercial. Sin aprobar, no se recolecta (CA-14.01).
4. Cada ítem nuevo se guarda como observación y pasa a **señal** de precio (`mi_senales`), que alimenta la comparativa y las alertas.

Límites que se mantienen (RF-085): HTTPS, anti-SSRF, `robots.txt`, tamaño y tiempo acotados, 401/403 suspende, 429 difiere, sin proxys ni evasión de controles, sin datos de personas. Un fallo de una fuente no detiene a las demás ni al POS.

## Calidad de los datos
- Sin tamaño reconocido, el precio **no** entra al benchmark equivalente (CA-14.03).
- Producto fuera del rubro o sin nombre reconocible: confianza 0,5 y queda en revisión.
- Páginas que se arman con JavaScript: si la carta se pinta desde un JSON público del mismo sitio (p. ej. `fetch('/api/menu')`), el colector lo descubre en los scripts de la página y lo lee, con la misma política (HTTPS, anti-SSRF, robots.txt; máx. 4 scripts y 3 rutas; se descartan rutas privadas: admin, cuenta, pedido, pago). Probado con AMA Café: 0 → 79 ítems (#266). Si la página no entrega nada ni así, se usa un **navegador sin cabeza** (`lectores_carta.renderizar_html`: sin perfil, solo puede resolver el host de la fuente, 25 s máx.) y, como última instancia, **OCR con Tesseract** sobre las imágenes de la carta (en memoria; todo lo leído queda con confianza ≤ 0,6, o sea en revisión humana). Ambos se activan solos si el binario existe (`MERCADO_RENDER=0` / `MERCADO_OCR=0` los apagan; `MERCADO_NAVEGADOR` fija la ruta). En Railway: `RAILPACK_DEPLOY_APT_PACKAGES="chromium tesseract-ocr tesseract-ocr-spa"`. Una fuente que sigue sin ítems queda registrada en el log como «sin ítems ni con navegador ni con OCR».

## Operación
- Disparo a demanda: `POST /cafeteria/mercado/vigilancia/ejecutar` (`{"descubrir": true|false}`).
- Estado: `GET /cafeteria/mercado/vigilancia/estado` (última lectura, próxima franja, fuentes por estado, lecturas de 24 h; también en Competencia → Fuentes).
- Estado de las fuentes: pestaña Competencia de `/gestion` o `GET /cafeteria/mercado/fuentes/estado`.
- Radar (paridad, oportunidades, surtido, emparejamientos, CSV): subpestañas de Competencia o `/cafeteria/mercado/radar/...`.

## Límite conocido del descubrimiento (probado en Chillán, 2026-12-23)
OpenStreetMap encontró 25 cafeterías en Chillán y solo 1 con sitio web (una página de Facebook, que `robots.txt` no deja leer). El descubrimiento abierto da **nombres y ubicación**, no cartas. Para tener precios hace falta indicar los sitios: `MERCADO_URLS_SEMILLA` (carta propia de cada cafetería) o una fuente `api_oficial` / `osintgram_experimental` aprobada para sus cuentas sociales. Facebook, Instagram y los agregadores de delivery no se registran como fuente web.
Entre categorías hay una pausa de 8 s: el servidor público de mapas devuelve 429/502 si se le consulta seguido, y se prueban tres servidores en orden.

## Instagram de las cafeterías (proveedor OSINT con llave, #267)
Variables: `OSINTGRAM_EXPERIMENTAL_HABILITADO=1` y `HIKERAPI_KEY`. Flujo, sin captura manual:
1. El descubrimiento toma la cuenta de Instagram que el propio negocio publica en OpenStreetMap (`contact:instagram`) y la guarda como `cuenta_profesional`.
2. En cada ciclo, el sistema registra la fuente `osintgram_experimental` de cada competidor con cuenta (`registrar_fuentes_sociales`), **pendiente** de aprobación humana (`aprobar-descubiertas`).
3. Aprobada, cada franja resuelve la cuenta (`/v1/user/by/username`) y lee sus últimas publicaciones (`/v1/user/medias/chunk`): vistas, compartidos, guardados, duración, si es reel y si fue colaboración (sin nombrar con quién). Un 401/403/429 detiene o difiere, sin evadir.
4. Con ≥ 8 publicaciones con vistas, Competencia → Reputación compara cada una con lo habitual de su cuenta.
Nota: los endpoints de HikerAPI se implementaron según su documentación y se probaron con respuestas simuladas; la primera corrida con la llave real debe revisarse.
