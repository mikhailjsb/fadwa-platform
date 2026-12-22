# Diagramas del sistema (actualizado 2026-12-22 · v0.10.0)

Todos los diagramas describen lo que está **implementado y desplegado en staging**; lo planificado va rotulado como tal. Complementan
[`README.md`](README.md) (capas y módulos) y [`modelo-relacional.md`](modelo-relacional.md) (MER y MR generados del esquema real).

## 1. Despliegue (Railway, ambiente `staging`)

```mermaid
flowchart LR
    Persona([Persona: caja, cocina, bodega, gestión]) --> Front
    Cliente([Cliente]) --> Web
    subgraph Railway["Railway · proyecto fadwa-cafe · ambiente staging"]
        Web["web · fadwa-landing<br/>borde público sin estado"]
        Front["front · Next.js 16<br/>pantallas operativas"]
        API["platform · FastAPI<br/>reglas, permisos, auditoría"]
        PG[("Postgres 16<br/>154 tablas · 71 migraciones")]
        Club["club · sistema de puntos<br/>(sin desplegar)"]
    end
    Web -->|"Bearer · carta y pedidos"| API
    Front -->|"/api proxy · cookie de sesión"| API
    API --> PG
    Google[Google OAuth] <-.->|"redirect /api/auth/google/callback"| Front
    GitHub[GitHub main · dev · qa] -->|"git archive + railway up"| Railway
```

Flujo de trabajo: directo en `main`; `dev` y `qa` se avanzan a `main`. Se valida en local (harness, E2E) y se despliega desde `main`.

## 2. Ingreso: usuario y clave, y Google

```mermaid
sequenceDiagram
    autonumber
    participant N as Navegador
    participant F as Front
    participant A as API
    participant G as Google
    N->>F: Abrir /
    F->>A: GET /auth/google/estado
    A-->>F: configurado true o false
    Note over F: El botón «Ingresar» queda desactivado hasta que la página carga
    alt Usuario y clave
        N->>A: POST /sesion (usuario, clave)
        A-->>N: 200 con cookie · o 401 codigo_totp_requerido
        N->>A: POST /sesion (usuario, clave, totp)
        A-->>N: 200 + segundo_factor_requerido
        Note over N: Si falta activar el 2FA va directo a /cuenta?requerido=1
    else Entrar con Google
        N->>A: GET /auth/google
        A-->>N: 302 a accounts.google.com (state + cookie de transacción)
        N->>G: elegir cuenta y consentir
        G-->>N: 302 a /api/auth/google/callback?code&state
        N->>A: GET callback
        A->>G: intercambia el code y verifica el id_token
        alt correo vinculado y 2FA activo
            A-->>N: 302 a /login?paso=totp_google
            N->>A: POST /auth/google/totp (codigo)
            A-->>N: 200 con cookie · entra a su pantalla
        else sin vínculo, sin 2FA o state vencido
            A-->>N: 302 a /login?error=cuenta_sin_vinculo, mfa_requerido o google_vencido
        end
    end
```

Google bloquea los navegadores controlados por automatización: el ingreso con Google se prueba en un Firefox normal.

## 3. Primer ingreso de un rol con privilegio (alta del 2FA)

```mermaid
flowchart TD
    A["Ingresa con usuario y clave"] --> B{"¿Rol privilegiado<br/>sin 2FA activo?"}
    B -- no --> P["Pantalla de su rol"]
    B -- sí --> C["/cuenta?requerido=1<br/>explica por qué"]
    C --> D["POST /cuenta/2fa<br/>secreto pendiente"]
    D --> E["GET /cuenta/2fa/qr<br/>QR para Google Authenticator"]
    E --> F["Persona escribe el código de 6 dígitos"]
    F --> G["POST /cuenta/2fa/activar"]
    G --> H["2FA activo: ya puede operar"]
    X["Sin 2FA el servicio solo deja ver<br/>sesión y /cuenta (comun.py)"] -.-> B
```

El secreto lo ve solo quien se enrola: nadie más conoce el factor de una cuenta real. Para automatizar pruebas existe una cuenta de QA separada.

## 4. Quién puede qué: cuentas, accesos y estructura

```mermaid
erDiagram
    empresas ||--o{ unidades_negocio : tiene
    unidades_negocio ||--o{ sucursales : agrupa
    empresas ||--o{ membresias : ambito
    sucursales ||--o{ membresias : "local (o NULL = todos)"
    usuarios ||--o{ membresias : "rol en el local"
    usuarios ||--o{ sesiones : abre
    empresas ||--o{ mesas : "por local"
    sucursales ||--o{ mesas : contiene
    membresias {
        text rol "caja produccion bodega administracion finanzas gerencia auditoria compras supervisor"
        text sucursal_id "NULL = toda la empresa"
    }
    usuarios {
        text rol "super_admin administrador admin_plataforma caja"
        bool totp_activado
        text email "vínculo con Google"
    }
```

```mermaid
flowchart LR
    Arranque["Arranque de la API"] --> E["estructura.asegurar_estructura_inicial<br/>empresa · unidad · local (solo si no hay ninguno)<br/>RUT desde EMPRESA_RUT, nunca inventado"]
    E --> S["accesos.asegurar_acceso_super_admin<br/>9 roles de cafetería en toda la empresa"]
    Admin([Administración de plataforma]) -->|"POST /accesos · /accesos/retirar"| M[("membresias")]
    S --> M
```

- Jerarquía de cuentas (`roles.puede_gestionar`): nadie administra una cuenta de rango igual o superior ni sus propios accesos; el súper administrador es único.
- Roles con 2FA obligatorio: administración, gerencia, finanzas, compras y supervisor, y toda cuenta privilegiada.
- Cambios de acceso: auditados (`acceso-concedido`, `acceso-retirado`).

## 5. Carta: de la importación a la landing

```mermaid
flowchart LR
    Snap["Snapshot versionado<br/>database/seeds/carta/"] -->|"POST /cafeteria/sucursales/{id}/carta/importar<br/>(configurar_estructura · idempotente)"| Op["Carta operativa del local<br/>productos · versiones de precio · variantes"]
    Op --> Caja["Caja y cocina<br/>ven la carta al instante"]
    Op -->|"POST /cafeteria/catalogo/publicar<br/>(publicar_catalogo_publico · con motivo)"| Rev["Revisión publicada"]
    Rev -->|"GET /api/v1/public/catalog · Bearer"| Land["Landing: /api/menu"]
    Land --> Pagina["carta.html"]
    Land -. "carta vacía = 502, nunca 200 vacío" .-> Pagina
```

La importación no publica. Un cambio de precio rige en caja al instante y en la web solo al publicar. La landing nunca reemplaza una carta visible por una vacía.

## 5.1 Pedido por internet: código de retiro y QR

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant L as Landing
    participant A as API
    participant M as Mostrador (caja)
    C->>L: Confirma el pedido
    L->>A: POST /api/v1/public/orders (Bearer, Idempotency-Key)
    A-->>L: orderToken (enlace privado) + pickupCode (5 caracteres)
    L-->>C: Código K 7 Q M 2 en grande + QR + estado del pedido
    L->>A: GET /orders/{token}/pickup-qr
    A-->>L: SVG del código
    C->>M: Muestra el QR o dicta el código
    M->>A: GET /cafeteria/sucursales/{local}/pedidos-web/{codigo}
    A-->>M: Pedido de ese local (sin token) · por cobrar · productos
    Note over M: La caja abre la cuenta del pedido para entregar y cobrar
```

- El **token largo** es el único secreto del cliente (seguimiento); el **código corto** solo lo usa el personal autenticado de ese local.
- Alfabeto del código: sin I, L, O, 0 ni 1; único por local.

## 5.2 Inventario real y contadores por estación

```mermaid
flowchart LR
    Local["Archivos locales de la cafetería<br/>(datos/, fuera del repositorio)"] --> Script["scripts/cargar_inventario_real.py<br/>simulacro por defecto · reglas conservadoras"]
    Script -->|"--aplicar · HTTPS · cuenta con permisos"| Imp["POST …/inventario/importar<br/>configurar_estructura + publicar_producto"]
    Imp --> Ins[("insumos<br/>unidad inmutable")]
    Imp --> Rec[("producto_versiones + receta_lineas<br/>versión nueva, mismo precio y estación")]
    Imp --> Inf["Informe: creados, sin cambio y rechazados con motivo"]
    Inf -. "decide una persona (B-20)" .-> Local
    Caja["Caja envía a cocina"] --> U[("unidades_consumo<br/>enviada · preparada")]
    U --> Res["GET …/estaciones/resumen"]
    Res --> Barra["Barra superior de todas las pantallas<br/>Cocina n · Barra n · Vitrina n"]
```

Lo ambiguo (unidad sin equivalencia, nombres distintos, líneas sin cantidad) nunca se carga a medias; las existencias quedan en cero hasta un conteo físico.

## 5.3 Plano del salón

```mermaid
flowchart LR
    Pl["Planos de la cafetería<br/>(medidas rotuladas, carpeta local)"] --> Plantilla["Plantilla Oficina N°14<br/>mobiliario fijo en cm"]
    Plantilla --> P[("planos_salon")]
    Ed["Editar plano<br/>arrastrar · agregar · numerar · juntar"] -->|"PUT …/salon/mesas · POST …/mesas/lote · fusionar · separar"| M[("mesas<br/>pos_x pos_y forma giro asientos activa<br/>fusion_de · fusionada_en")]
    Ed -->|"POST …/salon/distribuciones"| D[("distribuciones_salon<br/>Normal · Evento")]
    D -->|"aplicar"| M
    M --> V["Plano de solo lectura<br/>/salon y caja"]
    M --> L["Lista de mesas de la caja<br/>solo activas"]
    R["Cuenta abierta"] -. "bloquea guardar, juntar y separar" .-> Ed
```

Una mesa guardada fuera del salón conserva su QR, cuentas e historial. Juntar crea una mesa nueva que cubre a las elegidas; separar la guarda y reactiva las originales.

## 6. Costos y precios: lo implementado y lo planificado

```mermaid
flowchart LR
    X["Planillas .xlsx / .csv"] --> ETL["servicio/costos/etl.py<br/>valida, normaliza, vista previa<br/>faltante ≠ cero · ejemplos fuera"]
    ETL --> M["servicio/costos/motor.py<br/>Decimal · margen ≠ markup · IVA recuperable<br/>parámetros con vigencia · escenarios sin efecto"]
    M --> AUD["servicio/costos/auditoria.py<br/>¿gana o pierde cada producto?"]
    ETL -. "fase 2 (planificada)" .-> DB[("etl_importaciones · parametros_financieros<br/>costos_producto · escenarios")]
    DB -. "fase 2" .-> Panel["Panel: parámetros editables,<br/>permisos y auditoría"]
    AUD --> R["Resultado en memoria<br/>nada confidencial se guarda ni se sube"]
```

Hoy estas piezas son funciones puras sin persistencia; las entidades de la fase 2 aún no existen en la base (ver `modelo-relacional.md`).

## 7. Cabeceras de seguridad por servicio

| Servicio | Dónde se aplican | Garantía |
|---|---|---|
| Landing | `backend/seguridad.py` → `end_headers` | Toda respuesta (página, JSON, 404, error, HEAD, POST) lleva CSP estricta sin `unsafe-inline`, `nosniff`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, COOP/CORP y HSTS sobre https |
| Front | `frontend/next.config.mjs` | CSP, `nosniff`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, COOP y HSTS en producción |
| API | middleware `cabeceras_seguras` | `nosniff`, `X-Frame-Options`, `Referrer-Policy`, CSP `default-src 'none'` por defecto (una pantalla con su propia CSP la conserva), `Permissions-Policy`, COOP y HSTS con subdominios |

Cada garantía tiene prueba automática; el E2E en Firefox las comprueba contra staging.

## 8. Cómo se verifica

```mermaid
flowchart TB
    L["Local"] --> H["harness.py · 598 PASS<br/>PostgreSQL desechable"]
    L --> FT["Front · 110 PASS + next build"]
    L --> LT["Landing · 78 OK"]
    S["Staging"] --> E1["e2e_firefox_staging.py · 54 PASS<br/>Firefox visible, cada request registrado"]
    S --> E2["e2e_roles_firefox.py · 10 PASS<br/>ingreso por rol y primer ingreso"]
    S --> E3["capturas_pantallas.py · 16 de 16<br/>márgenes, desborde y alineación a 1920 y 390 px"]
    G["Google real"] --> M["Firefox normal: cuenta de la cafetería → 2FA → /caja"]
```
