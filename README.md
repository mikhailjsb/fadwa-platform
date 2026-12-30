# Fadwa Platform

[![CI](https://github.com/mikhailjsb/fadwa-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/mikhailjsb/fadwa-platform/actions/workflows/ci.yml)
![versión](https://img.shields.io/badge/versi%C3%B3n-0.18.1%20pre--release-b69143)
![contrato](https://img.shields.io/badge/OpenAPI%20p%C3%BAblico-0.6.0-0f766e)
![python](https://img.shields.io/badge/Python-3.12%2B-1f6f70)
![nextjs](https://img.shields.io/badge/Next.js-16-111827)
![postgres](https://img.shields.io/badge/PostgreSQL-16-336791)
![tests](https://img.shields.io/badge/pruebas-598%20backend%20%7C%20112%20front%20%7C%2078%20landing%20%7C%2054%20E2E%20Firefox-15803d)

Plataforma integral de operación, control interno, abastecimiento y gestión estratégica para **Cafetería Fadwa**. Unifica el núcleo transaccional (**FastAPI + PostgreSQL 16**), el frontend operativo y administrativo (**Next.js 16**, con caja *offline-first*) y el contrato público versionado (**OpenAPI 0.6.0**) consumido por la landing pública [`fadwa-landing`](https://github.com/cafeteriafadwadev/fadwa-landing).

> **Estado actual (`v0.18.1`, corte 2026-12-30; publicado en `main`, sin desplegar):**
> - **Código y pruebas:** **1.263 PASS** en la suite de backend (`0 FAIL`, 1 omitida; `scripts/verificar.sh --completo`), **319 PASS** + `next build` en el frontend, **78 OK** en `fadwa-landing`, **54 PASS** en el recorrido E2E en Firefox contra staging, **10 PASS** en ingreso por rol y **16 de 16** vistas con diseño verificado (márgenes, desborde y alineación a 1920 y 390 px).
> - **Despliegue:** **staging en Railway** con API, front y landing desplegados desde `main` ([`docs/runbooks/staging-railway.md`](docs/runbooks/staging-railway.md)). La landing de staging sirve la carta publicada de la plataforma (137 productos) con pedidos habilitados. `www.cafeteriafadwa.com` sigue sin conectarse (decisión de corte B-14, de Gerencia).
> - **Ingreso:** usuario y clave, y **Google**; los roles con privilegio exigen verificación en dos pasos y se enrolan guiados desde `/cuenta`.
> - **Gobernanza SDD v1.1:** todos los RF implementables están en `TESTED` y los 6 RF externos (`RF-014`, `RF-041`–`RF-045`) en `TESTED en simulación` hasta cerrar `VT-01`–`VT-04`. Ningún requisito pasa a `ACCEPTED` hasta la firma del Acta v1.1 de Gerencia ([borrador y hoja de decisiones](docs/control/ACTA_v1.1_BORRADOR_Y_DECISIONES.md)).
> - **Novedades de `v0.18.1`:** **el precio es un dato de la base** (el importador de carta ya no revierte precios vigentes; el snapshot se alineó con producción) y **métricas que no mienten con datos viejos** (mesas y turnos abiertos por días fuera de los promedios y avisados, cobertura de costos sin ventas en vez de «100 %», recomendaciones con muestra mínima). Sin migraciones ni cambio de contrato público.
> - **Novedades de `v0.18.0`:** **formato y moneda configurables** y un solo lector de números («1.500» es 1500), **concilio de revisión** (corte Z que cuadra, crédito que no se cobra en caja, CSV sin inyección de fórmulas, `.xlsx` acotado), **salón** con mesas de nombre único y «Agregar» en orden, **anular cuenta vacía**, descongelación descartada que baja stock, un solo precio vigente, webhooks de pasarela con 403 y freno de logins, y **#384 primer corte: no se cierra turno ni día con cuentas abiertas**. Migraciones `0177`–`0179` (reversibles; **`0178` borra datos; ninguna se aplica en producción sin orden**). Detalle: [`CHANGELOG.md`](CHANGELOG.md) y [`docs/releases/v0.18.0.md`](docs/releases/v0.18.0.md).
> - **Novedades de `v0.17.0`:** **contrato de la API documentado** (`docs/api/`: OpenAPI 3.1 con las 463 operaciones, referencia legible y las 118 variables de entorno, todo generado desde el código y verificado en cada push; manual de operación en [`docs/manual/COMO_OPERA.md`](docs/manual/COMO_OPERA.md)), **radar sin N+1** (el resumen pasó de 2.569 a 39 consultas SQL con 150 productos) y **medición por petición** en el log, **cortes X/Z por día** en `/efectivo`, auditoría de rendimiento y modelo ([`docs/auditoria/`](docs/auditoria/AUDITORIA_RENDIMIENTO_Y_MODELO_2026-12-29.md)). Sin migraciones nuevas propias; pendiente de decisión del dueño: #373 (club público sin autenticación) e índices del modelo (#375).
> - **Novedades de `v0.16.0`:** **shell nuevo** (menú lateral colapsable con *Operación en vivo* y *Gestión y estrategia*, migas, hojas tipo planilla y *Laboratorio* para lo que aún es simulación), **Resumen del día** como entrada de Gestión, **inteligencia comercial ampliada** (valoración de competidores con Google Places, métricas de reels y comentarios agregados, Instagram vía proveedor OSINT, lectura de cartas con JavaScript e imágenes, alerta de margen cuando sube un costo), **comanda en papel** para cocina y **rendimiento** (el cruce carta × competencia pasó de 36 s a 0,8 s; `/gestion` baja 82 % de JavaScript). Migraciones nuevas `0169` y `0170` (reversibles; **no se aplican en producción sin orden**). Puerta de calidad local: `scripts/verificar.sh`.
> - **Novedades de `v0.15.0`:** **cierre de caja estructurado y configurable** (conceptos, plantillas de impresión térmica/A4, evidencia sin censura, propinas del mes), **Fundación como titular de venta** separada de la venta propia, **lectura automática del voucher de Getnet** con validaciones (probada con un voucher real) y competencia con jobs asíncronos.
> - **Novedades de `v0.10.0`:** pestaña **Competencia** en `/gestion` (estado de las fuentes y sus cuotas, comparativa de precios contra la carta, alertas de cambio de precio, informe exportable por competidor y descubrimiento por zona); usabilidad y accesibilidad de la caja y la bodega (PR #215).
> - **Novedades de `v0.9.0`:** **plano del salón** (ubicar las mesas en el plano de la Oficina N°14, arrastrarlas, agregar una o varias, **juntar y separar** mesas, guardar distribuciones «Normal»/«Evento» y volver a ellas con un clic; el plano también se usa en la caja); **pedidos de internet** con contador «Internet» en la barra y un panel propio en la caja con su código de retiro.
> - **Novedades de `v0.8.0`:** contadores de pendientes por estación (cocina, barra, vitrina) en la barra de todas las pantallas; mantenedor de inventario (`POST …/inventario/importar`) con la primera carga de datos reales (158 insumos y 6 recetas; el resto espera decisiones, B-20); ingreso con Google que lleva a activar el 2FA; Accesos y acceso del equipo desde la landing rediseñados.
> - **Novedades de la etapa anterior (`v0.7.0`):** estructura inicial al arrancar, accesos por local, mantenedor de carta y mesas, cabeceras de seguridad en los tres servicios, motor de costos y precios con auditoría de rentabilidad, y MER/MR generados del esquema real ([`docs/architecture/diagramas.md`](docs/architecture/diagramas.md), [`docs/architecture/modelo-relacional.md`](docs/architecture/modelo-relacional.md)).

---

## Tabla de contenidos

1. [Arquitectura general del ecosistema](#1-arquitectura-general-del-ecosistema)
2. [Flujo operativo de punta a punta (QR → Cocina → Inventario → Caja)](#2-flujo-operativo-de-punta-a-punta)
3. [Funcionalidades por módulo y matriz de roles](#3-funcionalidades-por-módulo-y-matriz-de-roles)
4. [Seguridad, aislamiento multiempresa y defensa anti-abuso](#4-seguridad-aislamiento-multiempresa-y-defensa-anti-abuso)
5. [Integración del ecosistema y topología de despliegue](#5-integración-del-ecosistema-y-topología-de-despliegue)
6. [Inicio rápido y pruebas locales](#6-inicio-rápido-y-pruebas-locales)
7. [Estructura del repositorio y documentación](#7-estructura-del-repositorio-y-documentación)

---

## 1. Arquitectura general del ecosistema

`fadwa-platform` adopta un **monolito modular** sobre FastAPI y PostgreSQL 16 con fronteras explícitas: la landing pública jamás toca la base de datos ni conoce costos, recetas o stock; el frontend operativo trabaja vía sesión autenticada (`HttpOnly` + 2FA TOTP) y soporta operación sin conexión en caja; las tablas de evidencia son *append-only* y toda integración externa queda desacoplada por adaptadores y *outbox*.

```mermaid
flowchart TB
    subgraph Actores["Actores"]
        CLI["Cliente en mesa (QR + PIN) o Mostrador"]
        OP["Operación local (Caja · Cocina/Barra · Bodega · Compras · Supervisor)"]
        DIR["Dirección y control (Administración · Finanzas · Gerencia · Auditoría)"]
    end

    subgraph Canales["Capa de Presentación y Borde"]
        LAND["fadwa-landing (Borde público sin estado · OpenAPI 0.6.0 · Rate limit borde)"]
        FRONT["frontend/ Next.js 16 (/caja offline-first · /cocina KDS · /carta · /bodega · /efectivo · /gestion)"]
    end

    subgraph Platform["fadwa-platform · API FastAPI (servicio/)"]
        MW["Middlewares: Logs JSON · X-Request-ID · CORS/Origin · X-Ocurrido-En · Cabeceras seguras"]
        PUB["API Pública (/api/v1/public/*) · Bearer · Rate limit IP · QR opaco HMAC · Monitor abuso"]
        IAM["Acceso y Perímetro · Cookie sid · 2FA TOTP · 9 roles · Ámbito empresa/sucursal"]
        subgraph Dominio["Módulos de Dominio (servicio/cafeteria/)"]
            D1["Ventas, KDS y Turnos (operacion · caja · custodia · sin_conexion)"]
            D2["Carta, QR y Precios (public/proyeccion · ciclo_vida · simulacion · promociones · importar_carta)"]
            D3["Bodega y Compras (lotes FEFO · abastecimiento · inventario · descongelacion · correcciones · encargos · pagos)"]
            D4["Inteligencia y Dirección (inteligencia_interna · mercado OSINT · experimentacion · memoria · financiamiento)"]
            D5["Fidelización y Continuidad (fidelizacion_ledger · operabilidad · respaldo · avisos · push VAPID)"]
            D6["Integraciones Simuladas (conciliacion_getnet · documentos_venta · credito · contabilidad · personal)"]
        end
    end

    subgraph Persistencia["Persistencia y Externos"]
        PG[("PostgreSQL 16 · 46 migraciones del núcleo (0101..0146) · 154 tablas · Append-only + Outbox")]
        EXT["Terceros (Simulados hasta VT-01..VT-05): SII · Getnet · Nubox · Previred · sistema_puntos · Web Push"]
    end

    CLI --> LAND
    OP --> FRONT
    DIR --> FRONT
    LAND -->|"HTTPS · Bearer · Idempotency-Key · ?branch="| MW
    FRONT -->|"HTTPS · Cookie sid · TOTP · Idempotency-Key"| MW
    MW --> PUB
    MW --> IAM
    PUB --> D1
    PUB --> D2
    IAM --> Dominio
    Dominio --> PG
    D5 -.->|"Web Push / Reintentos"| EXT
    D6 -.->|"Modo simulado (VT-01..04)"| EXT
```

> Referencia profunda por módulo e invariantes de base de datos: [`docs/architecture/README.md`](docs/architecture/README.md).

---

## 2. Flujo operativo de punta a punta

Un pedido público o de salón atraviesa **carta versionada inmutable**, **validación criptográfica del QR/PIN**, **comanda en cocina**, **descuento FEFO por receta congelada** y **cobro/arqueo/custodia**, sin duplicar órdenes ni inventario ante reintentos o cortes de red.

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Administración / Gerencia
    actor Cliente as Cliente en Mesa
    participant Landing as fadwa-landing (Borde)
    participant API as fadwa-platform (API)
    participant DB as PostgreSQL 16
    actor Cocina as Producción (/cocina KDS)
    actor Caja as Caja (/caja)

    Admin->>API: Publica carta (RF-010) y emite QR + PIN de Mesa M1
    API->>DB: Congela revisión de carta/variantes y guarda solo HMAC(token) y HMAC(PIN)
    API-->>Admin: Devuelve enlace ?m=<token-256b> y PIN (una sola vez)

    Cliente->>Landing: Escanea QR (?m=...) y elige productos/variantes
    Landing->>API: GET /api/v1/public/catalog?branch=CENTRO (Bearer + ETag)
    API-->>Landing: Carta publicada 0.6.0 (sin costo, stock, receta ni PII)

    Cliente->>Landing: Confirma pedido + PIN de 4 dígitos
    Landing->>API: POST /api/v1/public/orders (Bearer + Idempotency-Key + mesaToken + mesaPin)
    API->>API: Verifica rate limit IP y monitor de abuso (429 limite_tasa)
    API->>DB: Busca por token_hash HMAC, valida sucursal, vigencia, canal, bloqueo y PIN
    API->>DB: Abre cuenta (precio revisión congelada) + Comanda + Unidades de consumo
    API-->>Landing: 202 Accepted (orderToken opaco + total · sin mesaId)
    Landing-->>Cliente: Seguimiento en vivo (#pedido=<orderToken>)

    Cocina->>API: Marca unidad "Preparada" y luego "Entregada"
    API->>DB: Salida FEFO de insumos según receta congelada (única por unidad de consumo)
    Cliente->>Landing: GET /api/pedidos/<orderToken> -> "Listo" / "Entregado"

    Caja->>API: Cobra cuenta (efectivo/tarjeta · soporta offline con X-Ocurrido-En)
    API->>DB: Registra pago idempotente, liquida cuenta y actualiza turno/custodia
    Note over Caja,DB: Al cierre: arqueo, retiro a custodia, depósito y conciliación bancaria segregada (RF-074)
```

---

## 3. Funcionalidades por módulo y matriz de roles

### 3.1 Mapa funcional de la plataforma

```mermaid
flowchart LR
    subgraph Operacion["Operación diaria"]
        M1["/caja · Mesas, cobros, comprobante interno, turnos y cola offline 72h (RF-010..015, RF-040, RF-062)"]
        M2["/cocina · Monitor KDS por estación barra/cocina/vitrina + salida FEFO (RF-020)"]
        M3["/carta · Precios versionados, publicación, QR/PIN, importar carta, crear mesas, ciclo de vida RF-073, simulación RF-081 y promociones RF-082"]
    end

    subgraph Cuenta["Cuenta y administración de accesos"]
        C1["/login · usuario y clave, Entrar con Google y retorno del 302"]
        C2["/cuenta · alta guiada de la verificación en dos pasos (QR + código)"]
        C3["/accesos · roles por local para cada cuenta (administración de plataforma)"]
    end

    subgraph Abastecimiento["Abastecimiento y Tesorería"]
        M4["/bodega · Lotes FEFO, cuarentena, bodega/cocina INV, descongelación RF-071, temperaturas, XML DTE, reclamos, encargos RF-076 y precios Chillán RF-075"]
        M5["/efectivo · Retiros de caja, custodia, depósitos con comprobante y conciliación bancaria segregada RF-074"]
    end

    subgraph Gestion["Centro /gestion (8 pestañas)"]
        G1["Ventas y márgenes (SDD-12 + D-14 CSV)"]
        G2["Fidelización y puntos (RF-051 ledger + opt-out)"]
        G3["Financiamiento empresarial (RF-005)"]
        G4["Mercado, competidores, OSINT y eventos (RF-076..085)"]
        G5["Getnet y DTE simulados (RF-041, RF-042)"]
        G6["Crédito empresas simulado (RF-014, RF-043)"]
        G7["Nubox y personal simulados (RF-044, RF-045)"]
        G8["Salud de integraciones y reintentos (RF-063)"]
    end

    Cuenta --> Operacion
    Operacion --> Abastecimiento
    Abastecimiento --> Gestion
```

### 3.1.1 Ingreso, accesos y mantenedores (novedad)

- **Ingreso:** usuario y clave, o **Google** (solo entra un correo ya vinculado a una cuenta). Si el rol exige 2FA y aún no está activo, el ingreso lleva directo a `/cuenta` con la explicación; sin 2FA el servicio solo deja ver la sesión y la cuenta. El botón «Ingresar» queda desactivado hasta que la página carga, para que una clave nunca viaje en la URL.
- **Accesos por local:** `GET/POST /accesos` y `/accesos/retirar` (administración de plataforma). Un acceso es un rol en un local, o en todos. Nadie administra cuentas de rango igual o superior ni sus propios accesos; el súper administrador recibe todos los roles de cafetería al arrancar. Todo cambio queda auditado.
- **Estructura inicial:** al arrancar se crean la empresa, la unidad de negocio y el primer local si faltan (el RUT viene de `EMPRESA_RUT`; nunca se inventa). Antes ningún arranque lo hacía y el núcleo de la cafetería quedaba vacío.
- **Mantenedor de la carta y las mesas:** importar la carta vigente a un local (idempotente, sin publicarla) y crear Mesa 1…N sin tocar las existentes. Publicar sigue siendo un paso aparte.
- **Pedido por internet con código de retiro y QR:** cada pedido recibe un código corto de 5 caracteres sin letras ambiguas (p. ej. `K7QM2`) y un QR de ese código; la landing los muestra en grande en lugar del token largo, y la caja tiene un campo para escanear (lector USB) o teclear el código y abrir el pedido para entregarlo y cobrarlo. El token largo sigue siendo el enlace privado de seguimiento (ADR-0024, contrato `0.6.0`).
- **Costos y precios (fase 1):** motor de reglas (margen distinto de markup, IVA recuperable, parámetros con vigencia), ETL de planillas con vista previa y auditoría de rentabilidad por producto. Aún sin persistencia ni panel (fase 2): [`specs/costos-inventario/`](specs/costos-inventario/).

### 3.2 Roles, pantallas y exigencia de 2FA (TOTP)

| Rol | 2FA TOTP | Pantallas habilitadas | Responsabilidades principales |
|---|---|---|---|
| **Caja** (`caja`) | No | `/caja`, `/bodega` | Abrir/cobrar cuentas, comprobante interno, turnos (incluso sin internet), cerrar/abrir canal QR de mesas y entregar retiros |
| **Producción** (`produccion`) | No | `/cocina`, `/bodega` | Operar KDS por estación (`?estacion=cocina\|barra\|vitrina&pantalla=1`), solicitar compras y descongelar porciones |
| **Bodega** (`bodega`) | No | `/bodega` | Recepciones con cuarentena, traslados bodega↔cocina, conteos, temperaturas sanitarias y descongelación |
| **Compras** (`compras`) | **Sí** | `/bodega`, `/efectivo` | Recibir encargos autorizados (sin auto-aprobar), gestionar custodia de retiros y registrar depósitos |
| **Supervisor** (`supervisor`) | **Sí** | `/bodega` | Correcciones auditadas a la baja en recepciones/facturas (RF-091 / D-02) y reportes diarios/mensuales |
| **Administración** (`administracion`) | **Sí** | `/caja`, `/carta`, `/bodega`, `/efectivo`, `/gestion` | Publicar carta, emitir/rotar QR, aprobar compras/cuarentenas/ajustes, cerrar día, operar `/gestion` y reintentar integraciones |
| **Finanzas** (`finanzas`) | **Sí** | `/caja`, `/bodega`, `/efectivo`, `/gestion` | Reversar pagos, conciliar depósitos bancarios (segregado), gestionar financiamiento, crédito, Getnet/DTE y contabilidad |
| **Gerencia** (`gerencia`) | **Sí** | Todas | Gobierno completo: reabrir días cerrados, aprobar políticas de margen/promociones, remuneraciones estimadas (RF-045) y dirección |
| **Auditoría** (`auditoria`) | No | `/gestion` (solo lectura) | Revisión de trazabilidad, inteligencia, métricas y auditoría sin capacidad de mutación |

---

## 4. Seguridad, aislamiento multiempresa y defensa anti-abuso

```mermaid
flowchart LR
    IN["Tráfico entrante"] --> SEC["X-Request-ID · Logs JSON sin secretos · Cabeceras seguras (nosniff, DENY, HSTS)"]
    SEC --> TIPO{"Superficie"}
    TIPO -->|"API Pública"| B1["Bearer constante (PUBLIC_API_TOKEN)"]
    B1 --> B2["Rate limit directo IP (180 lecturas/min · 60 pedidos/min -> 429 + Retry-After)"]
    B2 --> B3["QR opaco 256 bits (token_hash HMAC) + PIN HMAC + Bloqueo 5 fallos / 10 min"]
    B3 --> B4["Monitor abuso (abuso_publico -> alerta_abuso_publico ERROR) · Sin costo/stock/PII"]

    TIPO -->|"API Interna"| I1["Origin/CORS estricto en mutaciones"]
    I1 --> I2["Cookie sid HttpOnly + FrenoDeLogins + 2FA TOTP en 5 roles"]
    I2 --> I3["FK compuestas (empresa_id, sucursal_id) · Recurso ajeno -> 404"]
    I3 --> I4["Tablas append-only (kardex, auditoría, temperaturas, versiones) + Idempotency-Key"]
```

Controles destacados (detalle completo en [`docs/security/README.md`](docs/security/README.md) y [`ADR-0020`](docs/adr/ADR-0020-qr-mesa-firmado-y-pin.md)):
- **QR de mesa opaco (256 bits):** no contiene `empresa_id`, `sucursal_id` ni `mesa_id`; la base solo almacena su HMAC (`mesas_qr.token_hash`). Un QR rotado, vencido, inventado o de otra sucursal responde `422 qr_invalido`.
- **Doble defensa anti-abuso:** rate limit por IP en el borde (`fadwa-landing`) **y** rate limit directo por IP en `fadwa-platform` (`PUBLIC_READ_RATE_MAX`, `PUBLIC_ORDERS_RATE_MAX`) + bloqueo por mesa tras 5 PIN erróneos + alertas estructuradas `alerta_abuso_publico`.
- **IDs robustos:** todos los identificadores nuevos usan UUID4 completo (128 bits) y `orderToken` usa 192 bits aleatorios.

---

## 5. Integración del ecosistema y topología de despliegue

```mermaid
flowchart LR
    subgraph GitHub["GitHub (CI/CD)"]
        DEV["dev"] --> QA["qa"] --> MAIN["main"]
        MAIN --> CI["GitHub Actions: ci/harness (PG16 · 598 PASS) + ci/frontend (112 PASS + next build)"]
    end

    subgraph Railway["Railway (faithful-flexibility / production)"]
        PRE["preDeployCommand: python -m servicio.migrar (67 migraciones en total)"] --> API["fadwa-platform API (:PORT · /readiness)"]
        API <--> PG[("PostgreSQL 16")]
    end

    subgraph Ecosistema["Servicios conectados"]
        LAND["fadwa-landing (contrato 0.6.0 · MENU_SOURCE=platform · ORDERS_ENABLED=1)"]
        FE["Frontend Operativo Next.js (BACKEND_URL -> API)"]
        PTS["sistema_puntos / legado (migración reconciliada RF-051 · VT-05)"]
    end

    MAIN -->|"Auto-deploy verificado"| PRE
    LAND -->|"Bearer + HTTPS"| API
    FE -->|"Cookie sid + HTTPS"| API
    PTS -.->|"Ensayo reconciliado (VT-05)"| API
```

### Estado de cada integración

| Integración / Servicio | Estado actual | Qué falta para producción abierta |
|---|---|---|
| **`fadwa-platform` API (Railway)** | **Desplegada y verde en staging** (readiness 67 migraciones); producción (`faithful-flexibility / production`) sin cambios | Verificar variables finales en Railway ([`docs/despliegue-railway.md`](docs/despliegue-railway.md)), importar carta real (`python -m servicio.importar_carta`) y reemitir QR de mesas |
| **Frontend operativo (`frontend/`)** | **Desplegado en staging y verificado** (`112 PASS` + `next build`; E2E en Firefox 54 PASS) | Desplegarlo en el ambiente productivo con `BACKEND_URL` y `ORIGEN_FRONT` (B-14) |
| **`fadwa-landing` (contrato `0.6.0`: variantes y código de retiro)** | **Publicada en GitHub (`main`) y desplegada en staging** (`78 OK`; carta de la plataforma con 137 productos, pedidos habilitados, cabeceras de seguridad y favicon) | Conectar `www.cafeteriafadwa.com` y activar `MENU_SOURCE=platform` + `ORDERS_ENABLED=1` en producción (B-14, decisión de Gerencia) |
| **Fidelización (`sistema_puntos`)** | **Motor ledger y ensayo listos** (`RF-051` TESTED) | Export real para ejecutar migración productiva (**VT-05**) |
| **SII, Getnet, Nubox y Previred** | **Implementados y probados en modo simulado** (`RF-014`, `RF-041`–`RF-045` + UI `/gestion`) | Credenciales/contratos reales (**VT-01** a **VT-04**) |

Guías paso a paso: [`docs/runbooks/integracion-ecosistema.md`](docs/runbooks/integracion-ecosistema.md) y [`docs/despliegue-railway.md`](docs/despliegue-railway.md).

---

## 6. Inicio rápido y pruebas locales

Requisitos: **Python 3.12+**, **Node 22+**, **PostgreSQL 16** local (p. ej. Docker en `127.0.0.1:5433`).

```bash
# 1. Instalar dependencias
pip install -r requirements-dev.txt
cd frontend && npm install && cd ..

# 2. Configurar entorno local (copiar plantilla sin commitear secretos)
cp .env.example .env

# 3. Levantar API con base de demo sintética (http://127.0.0.1:8000)
python scripts/demo_local.py

# 4. Levantar frontend operativo (http://127.0.0.1:3002)
cd frontend && BACKEND_URL=http://127.0.0.1:8000 npm run dev -- -p 3002
```

### Ejecutar suites de verificación

```bash
# Harness completo backend (598 pruebas sobre PostgreSQL 16 desechable; guarda evidencia en evidence/runs/)
DATABASE_URL_TEST="postgresql://plataforma:plataforma@127.0.0.1:5433/postgres" python scripts/harness.py

# Pruebas unitarias y compilación de producción del frontend (81 pruebas + next build)
cd frontend && npm test && npx next build

# E2E real contra fadwa-landing (público + 104/104 roles)
DATABASE_URL_TEST="postgresql://plataforma:plataforma@127.0.0.1:5433/postgres" python scripts/e2e_public.py --landing ../repos/fadwa-landing
DATABASE_URL_TEST="postgresql://plataforma:plataforma@127.0.0.1:5433/postgres" python scripts/e2e_roles.py --landing ../repos/fadwa-landing
```

### Verificación visual en Firefox contra staging

```bash
# Recorrido completo en una ventana visible: landing, carta, ingreso, Google (hasta su pantalla), cuenta, accesos y cafetería.
# Registra cada request y respuesta en evidence/runs/e2e_firefox_<fecha>.json. Variables: ver el docstring del script.
python scripts/e2e_firefox_staging.py
python scripts/e2e_roles_firefox.py          # ingreso simple por rol (caja, cocina, bodega) y primer ingreso de un administrador
python scripts/capturas_pantallas.py         # 8 pantallas × 2 anchos: márgenes, desborde y alineación
python scripts/generar_modelo_relacional.py  # MER y MR desde el esquema real
python scripts/dossier_aceptacion.py         # estado de aceptación por requisito
```

Usuarios de demo, TOTP y hoja imprimible de QR: [`docs/runbooks/demo-local.md`](docs/runbooks/demo-local.md) y **[Manual de usuario (PDF, versión 0.5)](docs/manual/Manual-de-usuario-Fadwa.pdf)**; la guía vigente es **[Guía de uso 0.9](docs/manual/GUIA_DE_USO_v0.9.md)**.

---

## 7. Estructura del repositorio y documentación

```text
fadwa-platform/
├── servicio/                  # API FastAPI: core/, cafeteria/, public/, costos/ (motor, ETL, auditoría), accesos.py, estructura.py, migraciones/ (0101..0143 + reversiones/)
├── frontend/                  # App Next.js 16 (/caja, /cocina, /carta, /bodega, /efectivo, /gestion, /accesos, /cuenta, /login) + tests/
├── contracts/                 # Contrato OpenAPI canónico público (public-api.yaml · 0.6.0)
├── database/seeds/carta/      # Snapshot versionado de carta real para importador idempotente
├── scripts/                   # harness.py, demo_local.py, e2e_*.py (incl. Firefox), capturas_pantallas.py, generar_modelo_relacional.py, dossier_aceptacion.py, qr_mesas.py
├── tests/ y backend/          # Pruebas unitarias puras sin BD y verificación de forma de contrato
├── evidence/                  # Corridas JSON del harness y E2E + capturas verificadas
├── docs/
│   ├── architecture/          # Arquitectura, diagramas (despliegue, ingreso, accesos, carta, costos) y MER/MR
│   ├── security/              # Seguridad, anti-abuso, 2FA y QR opaco
│   ├── adr/                   # Registros de decisiones de arquitectura (ADR-0019 a ADR-0024)
│   ├── runbooks/              # Demo local, integración ecosistema, respaldo/restauración, operabilidad
│   ├── control/               # BLOCKERS, RISK_REGISTER, TEST_PLAN, LEARNING_LOG, REUSE_MATRIX
│   ├── diseno/                # Documentos de diseño por requisito (RF-001, RF-002, RF-070, RF-085)
│   ├── auditoria/             # Checklist experto de verificación SDD ↔ código ↔ evidencia
│   ├── manual/                # Manual de usuario (PDF y HTML)
│   ├── bitacora/ y fase-0/    # Historial diario y diagnóstico inicial
│   └── despliegue-railway.md  # Variables y procedimiento de despliegue en Railway
└── specs/                     # Decisiones de negocio (D-01..D-14), referencias y SDD de costos e inventario (specs/costos-inventario/)
```

### Documentos canónicos en la raíz

| Documento | Propósito |
|---|---|
| [`REQUIREMENTS_TRACEABILITY_MATRIX.csv`](REQUIREMENTS_TRACEABILITY_MATRIX.csv) | Fuente canónica de trazabilidad SDD v1.1 (requisito → código → prueba → evidencia → estado) |
| [`IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md) | Estado real por requisito e incremento |
| [`DECISION_LOG.md`](DECISION_LOG.md) | Decisiones técnicas y registro de revisión técnica |
| [`EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md) | Índice cronológico de todas las corridas del harness y E2E |
| [`CHANGELOG.md`](CHANGELOG.md) | Historial de cambios por versión |
| [`SECURITY.md`](SECURITY.md) | Política de divulgación de seguridad |
| [`AGENTS.md`](AGENTS.md) | Reglas de gobernanza y límites del repositorio |
| [`docs/README.md`](docs/README.md) | Índice completo de toda la carpeta `docs/` |
| [`docs/architecture/diagramas.md`](docs/architecture/diagramas.md) | Diagramas actualizados: despliegue, ingreso, 2FA, accesos, carta, costos y verificación |
| [`docs/architecture/modelo-relacional.md`](docs/architecture/modelo-relacional.md) | MER y MR generados del esquema real, con verificación de integridad |
| [`docs/runbooks/staging-railway.md`](docs/runbooks/staging-railway.md) | Despliegue, variables, cuentas y verificación de staging |
| [`specs/costos-inventario/`](specs/costos-inventario/) | SDD de costos, recetas, precios e inventario (constitución, spec, plan, tareas, modelo, reglas, calidad) |
| [`docs/bitacora/2026-12-21.md`](docs/bitacora/2026-12-21.md) | Cierre de jornada: estado, pendientes y cómo retomar |
| [`docs/bitacora/2026-12-22.md`](docs/bitacora/2026-12-22.md) | Ingreso del administrador, acceso desde la landing, URLs y diseño (v0.7.1) |
