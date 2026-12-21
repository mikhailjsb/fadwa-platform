# ADR-0023 — Cabeceras de seguridad centralizadas y carta vacía como fallo de la fuente

Estado: implementado y verificado en staging
Fecha: 2026-12-21
Relacionado: ADR-0019, ADR-0020, SECURITY.md
Decide: responsable de desarrollo

## Contexto
Medido contra staging, la landing no enviaba ninguna cabecera de seguridad, el front no tenía HSTS y la API no tenía CSP. `/favicon.ico` respondía 404 en JSON. Además `carta.html` llega con los productos dibujados y luego reemplazaba todo con lo que respondiera `/api/menu`: una fuente con carta vacía (p. ej. una plataforma sin carta publicada) respondía 200 y la página mostraba «0 sabores».

## Decisión
1. **Un solo punto de salida** por servicio: la landing agrega las cabeceras en `end_headers` (`backend/seguridad.py`); la API en el middleware `cabeceras_seguras` (la CSP restrictiva es solo un valor por defecto: una pantalla con su propia CSP la conserva); el front en `next.config.mjs`. Ninguna ruta puede salir sin ellas.
2. **CSP estricta sin `unsafe-inline` en la landing**: se eliminan los estilos y scripts en línea y una prueba lo verifica sobre cada página. El front conserva `'unsafe-inline'` en scripts porque Next.js lo exige sin nonces (mejora pendiente).
3. **Solo se sirven extensiones permitidas**, nunca archivos ocultos ni fuera de `frontend/`; las rutas bloqueadas se comparan decodificadas y sin distinguir mayúsculas.
4. **Carta sin productos = fallo de la fuente (502)** y el cliente nunca reemplaza lo que ya muestra por una carta vacía. El menú Interludio puede estar vacío a propósito.
5. `/favicon.ico` real y declarado con ruta absoluta en todas las páginas.

## Verificación
`fadwa-landing/tests/test_seguridad.py` (18), `servicio/cafeteria/tests/test_api.py` (cabeceras y CSP de la pantalla de fidelización), Chrome real (0 violaciones de CSP; con una fuente vacía el código original dejaba 0 productos y el corregido conserva los 138) y `e2e_firefox_staging.py` secciones A, B e I.
