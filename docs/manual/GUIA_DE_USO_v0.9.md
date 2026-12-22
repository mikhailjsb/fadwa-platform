# Guía de uso · Plataforma Fadwa (versión 0.9)

Para quién: el equipo de la cafetería (caja, cocina, bodega) y administración. Esta guía reemplaza lo que el manual en PDF (versión 0.5, demo) dice sobre ingreso, caja, pedidos de internet y mesas. Está escrita para el ambiente de pruebas (staging); cuando exista producción, solo cambian las direcciones.

## 1. Direcciones

| Qué | Dirección |
|---|---|
| Plataforma del equipo | `https://front-staging-28cd086c.up.railway.app/login` |
| Sitio de la cafetería (clientes) | `https://web-staging-91bf4c90.up.railway.app/` |

Desde el pie del sitio hay un botón «Equipo Fadwa · Ingresar a la plataforma». `cafeteriafadwa.com` sigue siendo el sitio antiguo.

## 2. Ingresar

1. Entra con **usuario y clave**, o con **Entrar con Google** si tu cuenta está vinculada.
2. **Roles de administración, gerencia y finanzas** exigen verificación en dos pasos. La primera vez, la plataforma te lleva a «Mi cuenta»: abre Google Authenticator, pulsa «Activar verificación en dos pasos», escanea el QR y escribe el código de 6 dígitos. **El QR es solo tuyo: no lo fotografíes ni lo compartas.**
3. Desde entonces: usuario y clave (o Google) y el código de 6 dígitos de la app.
4. Caja, cocina y bodega entran solo con usuario y clave.

Si Google te devuelve a la pantalla de ingreso con un mensaje, léelo: dice si falta vincular tu correo o activar la verificación.

## 3. La barra superior (en todas las pantallas)

- **Menú**: solo ves las pantallas de tu rol.
- **Contadores**: `Cocina n · Barra n · Vitrina n · Internet n`. Es lo que falta por preparar en cada estación; se actualiza solo cada 10 segundos. Un contador **ámbar** significa que hay algo pendiente. «Internet» cuenta los pedidos hechos por la web que siguen abiertos. Tocar un contador te lleva a esa estación o a los pedidos de internet.

## 4. Caja

1. **Abrir una cuenta**: elige una mesa en el **Plano** (o en la **Lista**) y se abre su cuenta; para llevar, usa «Sin mesa».
2. **Pedidos de internet**: arriba de las mesas está el panel «Pedidos de internet». Cada uno muestra su **código de 5 caracteres**, el nombre, el estado (en preparación, listo) y lo que falta cobrar. Toca uno para abrir su cuenta, entregarlo y cobrarlo.
3. **Retiro con código o QR**: el cliente muestra el QR o dicta su código. Escríbelo (o escanéalo con el lector USB) en «Retiro de pedido web»: mayúsculas o minúsculas, con o sin guion. Encuentra el pedido de **este local**.
4. **Enviar a cocina**, **cobrar** y **turno de caja** funcionan como siempre.

Buenas prácticas: cierra la cuenta de una mesa antes de moverla o juntarla (el sistema no te dejará hacerlo con la cuenta abierta).

## 5. Cocina, barra y vitrina

- Elige tu estación arriba. Cada ticket muestra la mesa o el nombre del pedido y los minutos de espera (rojo si se demora).
- **Listo** cuando lo preparaste; **Entregado** cuando salió.
- **Monitor fijo**: abre `/cocina?estacion=barra&pantalla=1` (o `cocina`, `vitrina`) en la pantalla del mesón: letra grande, sin menú, no se apaga.

## 6. Salón: el plano de las mesas

Quién cambia el plano: **administración y gerencia**. Todos los demás lo ven.

### Primera vez
1. Menú **Salón** → «Usar el plano de la Oficina N°14» (trae el mobiliario con las medidas de los planos).
2. **Editar plano** → arrastra cada mobiliario si hace falta (activa «Mover también el mobiliario fijo»): las medidas son las de los planos, **las posiciones son aproximadas**.

### Ubicar y mover mesas
- **Arrastra** una mesa con el mouse o el dedo; se alinea sola cada 10 cm y no sale del local.
- **Tócala** para cambiar nombre, forma (cuadrada, redonda, rectangular), asientos, medidas y giro; las flechas la mueven de a 10 cm.
- **En rojo**: se pisa con otra mesa o con el mobiliario. Muévela hasta que se ponga normal.
- **+ Agregar mesa** crea una; **Agregar varias** crea hasta 20 en lugares libres. **Numerar en orden** las nombra Mesa 1, 2, 3… de arriba abajo y de izquierda a derecha.
- **Guardar** aplica todo a la caja. **Descartar** deshace lo que no guardaste.

### Juntar y separar mesas (grupos, eventos)
1. Con **Mayús** (o marcando «Elegir varias al tocar» en tablet) elige 2 o más mesas.
2. «Juntar en una sola mesa»: queda una que ocupa el rectángulo de todas y suma los asientos (máximo 4 m por lado).
3. Para deshacer: elige la mesa unida y pulsa **Separar**.
4. Solo se juntan mesas **sin cuenta abierta**. Juntar las cuentas no existe todavía.

### Cambiar el salón para un evento y volver
1. Con el salón como lo usas normalmente: en **Distribuciones** escribe «Normal» y **Guardar**.
2. Arma el salón del evento (mueve, junta, guarda fuera las mesas que sobran) y guárdalo como «Evento».
3. Para cambiar: elige la distribución y **Aplicar**. El sistema te avisa si alguna mesa no se pudo guardar por tener una cuenta abierta.
4. **Guardar una mesa fuera del salón** no la borra: su QR y su historial se conservan, y la caja deja de mostrarla hasta que la pongas de nuevo.

Orden de trabajo recomendado: primero **Guardar** los cambios del plano; recién después juntar, separar o guardar/aplicar distribuciones (los botones se bloquean si hay cambios sin guardar).

## 7. Bodega e inventario

- **Inventario total** lista los insumos. Todo figura **«Agotado»** hasta que se haga un **conteo físico** en la pestaña **Contar**: las planillas no traen las existencias de hoy.
- Hoy hay cargados 158 insumos y 6 recetas reales; el resto espera decisiones de administración (equivalencias de bolsa o caja a gramos, nombres únicos de insumos repetidos, cantidades faltantes). Ver `docs/control/BLOCKERS.md`, B-20.
- Cargar datos nuevos desde las planillas lo hace quien administra el sistema (`docs/runbooks/carga-inventario.md`): hace un simulacro, informa qué se puede cargar y qué no, y no inventa datos.

## 8. Accesos (administración de plataforma)

Menú **Accesos**: da o quita roles por local. Una tarjeta por cuenta, con sus roles como etiquetas (la «×» quita el acceso). Los roles que exigen verificación en dos pasos lo indican al elegirlos.

## 9. Errores frecuentes

| Qué ves | Qué significa | Qué hacer |
|---|---|---|
| Quedas en «Mi cuenta» tras ingresar | Tu rol exige verificación en dos pasos y aún no la activaste | Actívala en esa pantalla |
| «Tiene una cuenta abierta» al juntar, separar o guardar una mesa | Esa mesa tiene una cuenta sin cerrar | Cobra o cancela la cuenta y vuelve a intentar |
| Mesa en rojo en el plano | Se pisa con otra mesa o con mobiliario | Muévela |
| «Queda fuera del local» | Una mesa se salió del plano | Arrástrala adentro o amplía las medidas del local |
| «Guarda los cambios antes de…» | Hay cambios sin guardar en el plano | Pulsa Guardar primero |
| Todo el inventario «Agotado» | Aún no hay conteo físico | Contar en la pestaña Contar |
| «No hay un pedido con ese código en este local» | El código no es de este local o está mal escrito | Revisa el código; sin I, L, O, 0 ni 1 |

## 10. Qué cambió respecto de la versión anterior

Ver el [CHANGELOG](../../CHANGELOG.md) (0.7.0 a 0.9.0) y el [ADR-0026](../adr/ADR-0026-plano-del-salon-mesas-movibles-y-distribuciones.md).
