# Cierre de sesión · 2026-12-22 · Cafetería Fadwa (`fadwa-platform`)

**Fecha:** martes 22 de diciembre de 2026 (hora de Chile, UTC-3).
**Repositorio:** [`mikhailjsb/fadwa-platform`](https://github.com/mikhailjsb/fadwa-platform).
**Versión en `main` al cierre:** `0.10.1` (`VERSION`); `main` en `0016fb22`, posterior al merge del PR #220 (`ef7e1f31`).
**Motivo:** Cristóbal pidió «hacer update de todo, documentar de forma detallada y empujar a GitHub» y luego cerrar la jornada dejando **todas las tareas y discusiones pendientes como issues en el backlog**.

Este documento consolida lo entregado hoy, el estado vivo de staging, las decisiones de negocio y diseño confirmadas y el backlog priorizado con enlaces directos.

---

## 1. Resumen ejecutivo

Durante la jornada se integraron en `main` cuatro cambios de la plataforma (usabilidad, seguridad, y dos iteraciones del plano del salón), se revisó el estado de Railway staging y se definieron con Cristóbal tres líneas de trabajo nuevas: **pedidos web con pago primero**, **panel de pasarelas de pago** y **métricas e inteligencia de salón**. Al cierre, esas líneas y el hardening de producción quedaron registrados como issues de backlog (#221 a #224).

| PR | Commit en `main` | Tema | Estado |
|---|---|---|---|
| [#215](https://github.com/mikhailjsb/fadwa-platform/pull/215) | [`d76114e2`](https://github.com/mikhailjsb/fadwa-platform/commit/d76114e2b941b0662af0382e02b6a87650147d93) | UX operativa y accesibilidad en `/caja`, `/bodega` y `/carta`; migración `0147_fk_empresa_negocio` | Mergeado (12:39) |
| [#216](https://github.com/mikhailjsb/fadwa-platform/pull/216) | [`113d599a`](https://github.com/mikhailjsb/fadwa-platform/commit/113d599a7755f94a54cb7f03c206ca939c30909b) | Endurecimiento: cookie `SameSite=Lax`, CSRF por `Sec-Fetch-Site`, pool `psycopg_pool`, sin `X-Powered-By`, anti-SSRF | Mergeado (13:04) |
| [#217](https://github.com/mikhailjsb/fadwa-platform/pull/217) | [`3bc7c898`](https://github.com/mikhailjsb/fadwa-platform/commit/3bc7c89835403f7599a2bded207325518efafdc4) | Rediseño de `/salon` con la plantilla de la Oficina 14 y acordeón/plano ampliable en `/caja` | Mergeado (13:23) |
| [#219](https://github.com/mikhailjsb/fadwa-platform/pull/219) | [`13c4c587`](https://github.com/mikhailjsb/fadwa-platform/commit/13c4c587f2cda55e877080b3cf1034ef32b36b53) | Catálogo 2D estilo plano, edición completa de objetos y arreglo del borrado | Mergeado (13:45) |
| [#220](https://github.com/mikhailjsb/fadwa-platform/pull/220) | [`ef7e1f31`](https://github.com/mikhailjsb/fadwa-platform/commit/ef7e1f31b1dbc8014a927e4b3e7964103bb85191) | Plano real cultural de Fadwa: catálogo «Tradición y cultura» y orden de la Oficina 14 | Mergeado (14:13) |
| [#218](https://github.com/mikhailjsb/fadwa-platform/pull/218) | — | Plantilla Oficina 14 sin solapes y mensaje 422 claro | **Abierto**, anterior a #219/#220 |

Horas de merge en hora de Chile.

Además, en `main` quedaron la versión `0.10.0` (pestaña «Competencia» en `/gestion`, issues #202 a #206) y la `0.10.1` (tablas acotadas con encabezado fijo, pestañas compactas de `/bodega` y paginación del inventario).

---

## 2. Trabajo entregado hoy (detalle)

### 2.1 PR #215 · Usabilidad operativa, accesibilidad y FK de empresa (`d76114e2`)
- **`/caja`:** resumen fijo, contadores en tarjetas, buscador y filtro por estación.
- **`/bodega`:** búsqueda y filtros, scroll horizontal en tablas; corrige el desborde de la tabla de inventario detectado en la revisión de interfaz de la mañana.
- **`/carta`:** títulos `h1` y controles de al menos 32 px, igual que en el resto de las pantallas.
- Avisos: las promociones sin política responden vacío y la clave de avisos push ya no responde 404.
- **Migración `0147_fk_empresa_negocio`:** agrega integridad referencial de `empresa_id` en las tablas de negocio que antes no tenían clave foránea.

### 2.2 PR #216 · Endurecimiento de seguridad y resiliencia (`113d599a`)
- Cookie de sesión con `SameSite=Lax`.
- Verificación de origen en escrituras mediante `Sec-Fetch-Site` (defensa CSRF).
- Pool de conexiones a PostgreSQL (`psycopg_pool`, dependencia nueva `psycopg-pool`).
- Se elimina la cabecera `X-Powered-By`.
- Protección anti-SSRF en las salidas HTTP del servicio.
- Pruebas en `servicio/tests/test_endurecimiento_seguridad.py` y `frontend/tests/seguridad.test.mjs`.

### 2.3 PR #217 · Plano del salón al estilo Fadwa (`3bc7c898`)
- `/salon` rediseñado con la plantilla de la **Oficina N°14** (Edificio Los Roques, Chillán): ambientes de entrada, interior, zona cultural y patio, y mobiliario del local.
- Edición con íconos de **lápiz** y **basurero** al seleccionar mesa, ambiente u objeto.
- En `/caja`, carta agrupada por categoría y plano ampliable (acordeón).

### 2.4 PR #219 · Salón 2D: realismo, edición completa y borrado fiable (`13c4c587`)
- **Catálogo 2D vista superior** por categorías: mesas con sillas, espacios/zonas, operación de cafetería y decoración/arquitectura, con SVG (mesón, vitrina curva, espresso, café turco, plantas, sofá, alfombra, puerta con arco, quitasol, etc.).
- **Edición completa:** mover, redimensionar (panel y tirador de esquina con paso de 10 cm), color de la paleta Fadwa, giro 15°/90°, renombrar y eliminar.
- **Correcciones visuales:** etiquetas de objetos angostos sin cortes, nombre de zona fuera del borde superior, y zonas, alfombras, puertas y ventanales sin choques falsos con mesas.
- **Borrado corregido:** el basurero elimina de inmediato (sin `confirm` bloqueante), con `stopPropagation`, además de «Quitar del plano» y `Supr`/`Backspace`.
- Verificación informada en el PR: frontend 117 PASS y build OK; harness 598 PASS, 1 omitida.

### 2.5 PR #220 · Plano real cultural de Fadwa (`ef7e1f31`)
- Nueva categoría **«Tradición y cultura»** en la galería «Agregar»: estación de café turco (arena, cezve y tacitas), vitrina de dulces árabes (0,90 × 1,80 m), vajillero cultural, alfombra kilim, banca con cojines kilim/tatreez, mesa baja árabe, rincón cultural/taller, farol árabe, olivo en terracota y estación de té/samovar.
- Plantilla **«Ordenar plano real Fadwa (Oficina 14)»** (6,20 × 11,40 m) con cinco zonas (rincón cultural, salón de atención, barra, barista/cocina y trastienda), y plantilla opcional **«Proyección expansión (Of. 13 + 14 / Patio)»** (13,22 × 7,69 m).
- Botón **«Ordenar salón Fadwa»**: ubica zonas, mobiliario cultural y mesas reales sin colisiones, conservando `mesa_id` y nombre.
- El commit `f8988b10` corrigió la coordenada fuera de rango de una prueba en `servicio/cafeteria/tests/test_accesos.py` y ajustes menores de revisión.
- **Estado al cierre:** checks `frontend` y `harness` en verde sobre `f8988b10`; fusionado a `main` a las 14:13 (hora de Chile) como `ef7e1f31`, y `dev` sincronizado después (`4fb91d28`). Falta confirmar su despliegue en staging: los archivos JavaScript servidos por `/salon` todavía no mostraban el botón «Ordenar salón Fadwa» ni el samovar. Las métricas de salón (#223) parten desde esta base.

### 2.6 PR #218 · Plantilla Oficina 14 sin solapes (abierto)
Abierto antes de #219 y #220, que rehacen el orden de la misma plantilla. Antes de fusionarlo hay que revisar si quedó reemplazado por #220 o si aporta algo que convenga rescatar.

---

## 3. Estado vivo en Railway staging

Proyecto `fadwa-cafe`, ambiente `staging`. Verificado al cierre (22-12-2026, ~14:15 hora de Chile):

| Servicio | Contenido | Estado observado |
|---|---|---|
| `platform` | API FastAPI (`servicio/`), migra en pre-deploy | `GET /readiness` → `{"estado":"listo","migraciones":71,"perimetro":"simulado"}`; `GET /version` → `0.10.0` |
| `front` | Next.js (`frontend/`) | `/salon` responde HTTP 200 |
| `web` | Landing `fadwa-landing` | Portada responde HTTP 200 |
| `Postgres` | PostgreSQL 16 | 71 migraciones aplicadas, última `0147_fk_empresa_negocio` |
| `club` | Sistema de puntos | Sin desplegar (ver alerta) |
| `web-volume` | Volumen con SQLite legacy | Sin uso por `web` (ver alerta) |

**Observaciones**
- Staging informa versión `0.10.0`; `main` está en `0.10.1` e incluye #219 y #220. `/salon` respondió 200 (hubo un 502 transitorio durante la revisión). En los archivos JavaScript servidos por `/salon` aparece «Alfombra / kilim», pero no el botón «Ordenar salón Fadwa» ni el samovar del PR #220, así que el front de staging parece anterior a #220. Conviene redesplegar `platform` y `front` desde `main` y repetir la verificación.
- **Alerta `club`:** no desplegar `club` en staging contra la base de `platform`, porque ambos usan tablas `usuarios`/`sesiones` y colisionan. Antes de retirar el `club` productivo hay que respaldar y migrar sus saldos.
- **Alerta `web-volume`:** contiene un SQLite legacy que `web` ya no usa; respaldar y retirar.

| Qué | URL |
|---|---|
| Plataforma (equipo) | https://front-staging-28cd086c.up.railway.app/login |
| Salón | https://front-staging-28cd086c.up.railway.app/salon |
| Landing (clientes) | https://web-staging-91bf4c90.up.railway.app/ |
| API | https://platform-staging-921a6837.up.railway.app |

**Producción:** no existe todavía. `https://www.cafeteriafadwa.com/` sigue siendo el sitio antiguo; el paso a la nueva plataforma requiere dominio propio en Railway, cambio de DNS y la decisión de corte (B-14).

---

## 4. Decisiones de negocio y diseño consolidadas

1. **Identidad visual:** se usa la **paleta original de `cafeteriafadwa.com`**; no se introducen colores nuevos ajenos a la marca.
2. **Sin códigos internos en la interfaz:** ningún texto visible al usuario muestra `RF-NN` (ni otros códigos internos como VT/SDD), regla ya blindada con prueba estática (PR #213 y #214).
3. **Menú sin crecer:** las funciones nuevas van como **pestañas dentro de pantallas existentes** (p. ej. `/gestion`), no como ítems nuevos de menú.
4. **Pedidos web · barrera «pago primero»:** Cristóbal confirmó «primero dinero, pago confirmado por las pasarelas seguras». El pedido entra a `/cocina` y el cliente recibe el QR de retiro **solo** cuando el pago está `pagado` por la pasarela.
5. **Pedidos web · datos del cliente:** se pide **nombre + celular chileno (`+56 9…`)**; no se pide RUT (salvo Factura o Club) ni GPS. Al quedar `listo`, se avisa al celular del cliente.
6. **Pasarelas de pago:** hoy no existe panel de configuración; se acordó proponerlo como pestaña «Pasarelas de pago» en `/gestion`. Falta que Cristóbal indique con qué pasarela partir.
7. **Salón con identidad cultural:** los objetos y el orden del plano deben salir de la tradición y cultura de Fadwa (`@fadwacafecultura`) y de los **planos reales de la Oficina 14** y la **proyección de ampliación 13 + 14**. Los PDF de planos contienen datos de propietarios y no se versionan.
8. **Datos de operación de mesas:** se consideran valiosos el tiempo por etapa, cliente nuevo vs. fidelizado, permanencia, responsable de la mesa, estado fino y comensales; se presentarán en dos capas (operación en vivo en `/salon` y dashboard en `/gestion`).
9. **Llegada/Salida y datos editables** siguen las reglas previas de la plataforma del hotel; no aplican cambios nuevos hoy en Fadwa.

---

## 5. Backlog priorizado

### 5.1 Issues creados al cierre de hoy

| Prioridad | Issue | Tema | Depende de |
|---|---|---|---|
| P0 | [#224](https://github.com/mikhailjsb/fadwa-platform/issues/224) | Hardening de base de datos, retiro de servicios legacy y cutover a `www.cafeteriafadwa.com` | Decisiones de Gerencia (B-07, B-13, B-14, B-16, B-17, B-19, B-20) |
| P1 | [#221](https://github.com/mikhailjsb/fadwa-platform/issues/221) | Barrera pago primero, captura de celular (`+56 9`) y aviso de pedido listo | #222 (confirmación de pago por pasarela) |
| P1 | [#222](https://github.com/mikhailjsb/fadwa-platform/issues/222) | Panel de configuración de pasarelas de pago seguras en `/gestion` | Elección de pasarela y credenciales reales |
| P2 | [#223](https://github.com/mikhailjsb/fadwa-platform/issues/223) | Operación en vivo de mesas en `/salon` y dashboard «Inteligencia de Salón» en `/gestion` | PR #220 integrado |

### 5.2 Trabajo técnico abierto en PRs

| PR | Pendiente |
|---|---|
| [#220](https://github.com/mikhailjsb/fadwa-platform/pull/220) | Ya en `main` y `dev`; falta desplegar y verificar `/salon` en staging |
| [#218](https://github.com/mikhailjsb/fadwa-platform/pull/218) | Determinar si quedó reemplazado por #220; cerrar o rescatar lo útil |

### 5.3 Bloqueos de Gerencia (`docs/control/BLOCKERS.md`)

| ID | Bloqueo | Estado |
|---|---|---|
| B-07 | Validaciones externas VT-01 a VT-07 sin credenciales/evidencia real | Abierto |
| B-09 | Objetivos de recuperación RTO/RPO | Parcial |
| B-10 | Permiso `project` para el tablero Project 2 | Abierto |
| B-11 | Conflicto de numeración RF-071/RF-074 | Abierto |
| B-13 | Parámetros de ADR-0020 (vigencia QR, cuenta abierta, PIN rotativo) | Abierto |
| B-14 | Decisión de corte productivo y conexión a `www.cafeteriafadwa.com` | Abierto |
| B-16 | Firma del Acta v1.1 y decisión sobre Adenda v1.2 | Abierto |
| B-17 | RUT real de la empresa en `EMPRESA_RUT` | Abierto |
| B-18 | Enrolar el 2FA real del súper administrador | Abierto |
| B-19 | Preguntas de Gerencia del módulo de costos | Abierto |
| B-20 | Decisiones para completar carga de inventario y recetas | Abierto |

### 5.4 Otros issues abiertos previos
- Inteligencia de mercado: #198 a #201 (IN-01 a IN-04) dependen de una fuente de redes sociales con aprobación y licencia comercial; #202 a #206 ya tienen vista en `/gestion`.
- Integraciones reales: #10, #24 a #28 (dependen de evidencia de proveedores, B-07).
- Adenda v1.2 sin aprobar: #52, #53 y #54.

---

## 6. Ramas al cierre

- `main`: `0016fb22` («Front: paneles más compactos y lista de pedidos de internet acotada», subido por otra sesión después del merge del PR #220 `ef7e1f31`; versión `0.10.1`). El commit de este documento se aplicó encima.
- `dev`: `4fb91d28` («Sincroniza dev con main (PR #220)»). Antes de eso `dev` tenía commits de merge ausentes en `main`, pero sin diferencias de contenido. Al publicar este documento se vuelve a sincronizar `dev` con `main` mediante merge (sin force-push).

## 7. No se tocó
`www.cafeteriafadwa.com`, DNS, variables de Railway, bases de datos, Getnet u otras pasarelas, y la copia local de Windows en OneDrive.
