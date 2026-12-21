# ADR-0022 — Estructura inicial al arrancar y accesos por local

Estado: implementado y verificado en staging
Fecha: 2026-12-21
Relacionado: RF-001, RF-002, RF-060, `docs/architecture/modelo-relacional.md`
Decide: responsable de desarrollo

## Contexto
Nada en el código creaba la empresa, la unidad de negocio ni el local (solo pruebas y `demo_local.py`) ni asignaba roles (`membresias`). En un despliegue nuevo las cuentas existían (`usuarios.empresa_id` es texto sin clave foránea) pero el núcleo de la cafetería (`membresias`, `sucursales`, `insumos`…, que sí referencian `empresas`) quedaba vacío: se podía iniciar sesión y no usar nada. El primer despliegue de staging con esta versión falló en el arranque por la clave foránea hacia `empresas`.

## Decisión
1. **`servicio/estructura.py`** crea, si faltan y de forma idempotente, la empresa, la unidad `CAFETERIA` y el primer local. El RUT es obligatorio y único en el esquema, por eso viene de `EMPRESA_RUT` y **nunca se inventa**; sin él se omite con aviso. El local inicial solo se crea si la empresa no tiene ninguno.
2. **`servicio/accesos.py`**: el súper administrador recibe los 9 roles de cafetería con `sucursal_id` nulo (toda la empresa) en cada arranque. La administración de plataforma asigna y retira roles por local (`GET/POST /accesos`, `/accesos/retirar`).
3. **Jerarquía:** nadie administra una cuenta de rango igual o superior ni sus propios accesos; el súper administrador es único y no se asigna por la API. Cada cambio queda auditado.
4. El arranque nunca se rompe por falta de estructura: el acceso del súper administrador no hace nada si la empresa no existe.

## Consecuencias
Pendiente (fase 2): FK de `usuarios` y de 10 tablas de negocio hacia `empresas` (migración reversible) y mantenedor de locales (hoy solo se crea el inicial).

## Verificación
`servicio/cafeteria/tests/test_accesos.py` (7 pruebas con PostgreSQL real), `scripts/e2e_firefox_staging.py` secciones G–H.
