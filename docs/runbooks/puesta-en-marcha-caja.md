# Puesta en marcha de la caja (venta conectada con inventario, bodega y recetas)

Qué tiene que ser cierto para que cada venta descuente lo que de verdad se usó, en la unidad correcta y con su costo. Todo lo de abajo está
probado de punta a punta en `servicio/cafeteria/tests/test_caja_real_inventario.py`.

## 1. Cómo se miden las cosas

| Dónde | Unidad | Ejemplo |
|---|---|---|
| **Insumo y receta** | siempre la **unidad base**: `g`, `ml`, `u` o `porcion` | café 18 g; leche 150 ml; vaso 1 u; kuchen 1 porción |
| **Compra y recepción** | la **unidad de compra** que trae el proveedor, más un `factor` | 2 kg de café con factor 1000 entran como 2.000 g |
| **Costo** | por unidad de compra al recibir; el sistema lo lleva a **costo por unidad base** | $24.000 por kg = $24 por g; $1.200 por litro = $1,2 por ml |

El stock se muestra en kg y L cuando corresponde (la bodega escribe y lee «1,5 L» como 1.500 ml). **Una torta de 10 porciones** se recibe como 1 con
factor 10 y se vende por porción.

## 2. Carga inicial (una sola vez)
1. **Insumos** con su unidad base y costo de referencia: `POST /cafeteria/sucursales/{id}/inventario/importar`.
2. **Recetas base** de cada producto, en la misma carga (`recetas`).
3. **Tamaños**: cada producto con tamaños (chico, grande) tiene **una receta por tamaño**, completa y explícita. En la misma carga, con el campo `variante`
   (por ejemplo `{"producto": "Latte", "variante": "Grande", "lineas": [...]}`), o por `PUT /cafeteria/productos/{id}/variantes/{variante}/receta`.
   Un tamaño sin receta propia descuenta la receta base del producto.
4. **Conteo físico inicial** de cada insumo: es el saldo de partida. Sin él, todo el stock arranca en cero.

> **Importante:** si un producto tiene tamaños, la caja **obliga a elegir uno**. Antes se cobraba el precio base sin avisar.

## 3. Rutina de cada día
1. **Recepción** de mercadería cuando llega (unidad de compra + factor + costo). Entra a la **bodega**.
2. **Traslado bodega → cocina** de lo que se usará hoy. **Es obligatorio para que la cuenta cuadre**: la venta descuenta de la cocina.
3. **Vender.** El descuento ocurre **al cobrar**, por unidad vendida, con la receta del tamaño que se vendió, lote por lote (el que vence primero sale primero).
4. **Cierre**: corte de caja, y revisar el kardex del día.

### Qué pasa si falta stock o se olvida el traslado
La venta **nunca se bloquea** (decisión D-04): se cobra igual y el descuento queda visible.
- **Cocina en negativo** y **bodega inflada**: no se pasó mercadería a la cocina. Anotar el traslado después y las dos ubicaciones cuadran.
- Movimientos **«sin lote»**: se vendió más de lo que había registrado. No se pierde el costo (se usa el último precio de compra), pero hay una diferencia que
  explicar en el conteo físico.
- El sistema genera un aviso cuando se vende un insumo que no alcanzaba.

## 4. Controles semanales
- Kardex por insumo: saldo, entradas y salidas, y costo.
- Insumos con saldo negativo o con movimientos «sin lote».
- Conteo físico de los insumos de mayor valor (café, leche, pastelería) contra el saldo del sistema; las diferencias se ajustan con autorización.
- Mermas registradas contra lo que se tiró.

## Extras (leche de avena, shot extra, para llevar)
Un extra tiene un **precio extra** y, si corresponde, una **receta propia** con dos modos:
- **suma**: agrega un insumo en cantidad absoluta (shot extra: +9 g de café).
- **reemplaza**: cambia un insumo de la receta por otro **en la misma cantidad que lleva ese tamaño** (proporción 1 = igual; 0,5 = la mitad). Así «leche de avena»
  descuenta 150 ml en el chico y 250 ml en el grande, y no descuenta leche.
Se definen por producto (a qué productos se ofrecen) con `PUT /cafeteria/modificadores/{id}`. En `/caja` aparecen como botones en el producto; el precio de la
línea es tamaño + extras, y la cocina lee «Latte · Grande + Leche de avena». Lo pedido queda **congelado** en la línea: si después cambia el precio o la receta del
extra, las ventas ya hechas no cambian. Un extra desactivado o no habilitado para el producto se rechaza.

## 5. Lo que todavía NO cubre
Son límites reales, no detalles:
1. **Extras con receta propia**: ya cobran y descuentan (ver sección de extras) y se definen en Bodega → «Recetas y extras», igual que la receta de cada tamaño.
   Un «sin azúcar» sin receta propia solo cobra (o se escribe en la observación).
2. **Margen por tamaño**: el Radar y la ingeniería de menú ya calculan costo y margen de cada tamaño; el producto es el promedio ponderado por lo vendido.
   Las propuestas de precio no se hacen para productos con tamaños (se decide por tamaño). Los **extras** todavía no entran en el costo.
3. **Sub-recetas** (por ejemplo el café ya preparado o una masa): hoy cada receta lleva sus insumos directos.
4. **Mermas de preparación** (lo que se pierde al cortar o moler): la receta es la cantidad que va en el producto, no la que se compra.
5. Un **pedido de la web** descuenta por tamaño igual que el mostrador (probado). Como en la caja, si falta stock el pedido igual entra (D-04) y la diferencia queda a la vista.

## 6. Producción
- La migración `0159` (`receta_variante_lineas`) es reversible y **no se aplica en producción sin orden expresa**.
- Antes de la primera venta real: una jornada de prueba en staging con la receta de los 10 productos que más se venden, comparando el saldo del sistema con un conteo físico.
