# ADR-0024 — Código de retiro corto y QR del pedido por internet

Estado: implementado y verificado (sin ACCEPTED hasta el acta v1.1)
Fecha: 2026-12-21
Relacionado: ADR-0019 (API pública), ADR-0020 (QR de mesa), RF-050, contrato público `0.6.0`
Decide: responsable de desarrollo (a pedido del equipo operativo)

## Contexto
Un pedido hecho por internet devolvía solo `orderToken`, un token opaco de 192 bits (32 caracteres) que sirve para seguir el pedido. La pantalla de confirmación se lo mostraba al cliente como «código» y la caja no tenía cómo buscar un pedido: nadie puede dictar ni teclear 32 caracteres en el mostrador para retirar o hacer check-in.

## Decisión
1. **Cada pedido recibe además un código de retiro corto**: 5 caracteres de un alfabeto de 31 sin I, L, O, 0 ni 1 (28,6 millones de combinaciones), único por empresa y local (índice único parcial; si hay colisión se sortea otro, hasta 12 veces). Se guarda en `pedidos_publicos.codigo_retiro` (migración `0144`, reversible). Los pedidos anteriores quedan sin código y se siguen por su enlace.
2. **El token largo sigue siendo el enlace privado de seguimiento** y el único secreto del cliente. El código corto **no** da acceso al seguimiento ni a datos del pedido: solo permite al personal, ya autenticado y dentro de su local, encontrarlo.
3. **QR del código** (`GET /api/v1/public/orders/{token}/pickup-qr`, SVG, solo con el token del pedido). El QR contiene únicamente el código; un lector USB actúa como teclado y escribe el código en el campo de la caja.
4. **Mostrador:** `GET /cafeteria/sucursales/{id}/pedidos-web/{codigo}` (permiso `ver` en ese local; otro local = 404). Acepta mayúsculas o minúsculas, espacios, guiones y el prefijo `FADWA:`. Devuelve código, cuenta, nombre, estado, total, por cobrar y productos; nunca el token. La caja abre la cuenta del pedido para entregar y cobrar con los flujos existentes.
5. **Contrato público `0.6.0`**, aditivo: `pickupCode` en la respuesta del pedido y en el seguimiento (nulo en pedidos antiguos) y la ruta del QR. La landing reenvía el QR con la credencial de servicio (`/api/pedidos/<token>/qr`) y muestra el código en grande separado por espacios y el QR; ya no le pide al cliente guardar el token.

## Alternativas descartadas
- **Número correlativo diario** («Pedido 42»): se teclea fácil pero es adivinable y se confunde entre locales y días.
- **QR con el token largo:** daría acceso al seguimiento a quien vea la pantalla del mostrador; el código corto separa el permiso de retiro del de seguimiento.

## Consecuencias
- Un cliente puede retirar dictando 5 caracteres o mostrando un QR; el personal no maneja el token.
- El código es corto a propósito: su seguridad es el ámbito (solo personal autenticado del local) y que el pedido se paga al retirarlo, no el secreto.
- Pendiente: lector por cámara en la caja y marcar la entrega con un solo gesto desde el resultado de la búsqueda.

## Verificación
`servicio/public/tests/test_pedidos_publicos.py` (formato, unicidad, reintento idempotente, colisión, QR y permisos, búsqueda y aislamiento entre locales, reversión de la migración), `frontend/tests/retiro.test.mjs`, `fadwa-landing/tests/test_orders.py` y `test_pedido_ui.py`.
