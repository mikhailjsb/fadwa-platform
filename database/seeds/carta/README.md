# Semilla de carta comercial (snapshot real)

`fadwa-menu-snapshot-2026-12-28.json` es la captura fechada de producción
(`cafeteriafadwa.com/admin`): **Carta principal** (7 categorías, 137 activos /
143 filas) + **Menú Interludio** (7 categorías, 92 activos).

El importador por defecto usa este archivo. La migración
`0173_menus_interludio_y_notas.sql` sincroniza el mismo contenido de forma
idempotente en empresas que ya tienen carta.

Importación idempotente (borrador, **sin** publicar a la API pública):

```bash
python -m servicio.importar_carta \
  --empresa "$EMPRESA_ID" --sucursal CENTRO --migrar \
  --informe evidence/runs/cotejo-carta-2026-12-28.json
```

La API pública filtra con `?menu=carta|interludio` (default `carta`).
La publicación a `/api/v1/public/catalog` sigue el flujo de aprobación humana
(`POST /cafeteria/catalogo/publicar`).

`fadwa-menu-snapshot-2026-12-18.json` queda como referencia histórica
(solo carta, 137 activos).
