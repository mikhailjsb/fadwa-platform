# Runbook · staging en Railway

Ambiente de pruebas con datos sintéticos. Proyecto `fadwa-cafe`, ambiente `staging`. **No toca** `www.cafeteriafadwa.com`, DNS ni producción.
Los secretos viven en el `.env` de la carpeta de trabajo y en las variables de Railway; nunca en el repositorio.

## URLs de staging

| Qué | URL |
|---|---|
| Plataforma (equipo) | `https://front-staging-28cd086c.up.railway.app/login` |
| Landing (clientes) | `https://web-staging-91bf4c90.up.railway.app/` |
| API | `https://platform-staging-921a6837.up.railway.app` |

La landing enlaza a la plataforma desde el pie (`frontend/index.html`); con dominio propio hay que actualizar ese enlace. `cafeteriafadwa.com` aún es el sitio antiguo.

## Servicios

| Servicio | Contenido | Se despliega desde |
|---|---|---|
| `platform` | API FastAPI (`servicio/`); migra en el pre-deploy (`python -m servicio.migrar`) | raíz de `fadwa-platform` |
| `front` | Next.js 16 (`frontend/`); `PORT=3000`, `BACKEND_URL` hacia `platform` | carpeta `frontend/` |
| `web` | `fadwa-landing`; `MENU_SOURCE=platform`, `ORDERS_ENABLED=1` | raíz de `fadwa-landing` |
| `Postgres` | PostgreSQL 16 | gestionado |
| `club` | sistema de puntos | sin desplegar |

## Desplegar desde `main`

```bash
rm -rf /tmp/fadwa-deploy && mkdir /tmp/fadwa-deploy
git -C fadwa-platform archive main | tar -x -C /tmp/fadwa-deploy
(cd /tmp/fadwa-deploy            && railway up --service platform --environment staging --ci -m "staging: main <sha>")
(cd /tmp/fadwa-deploy/frontend   && railway up --service front    --environment staging --ci -m "staging: front <sha>")
git -C repos/fadwa-landing archive main | tar -x -C /tmp/landing-deploy
(cd /tmp/landing-deploy          && railway up --service web      --environment staging --ci -m "staging: landing <sha>")
```

Se despliega una copia limpia (`git archive`), no la carpeta de trabajo. Si el pre-deploy o el healthcheck fallan, Railway conserva la versión anterior: revisar `railway logs --service platform --deployment <id>`.

## Variables (solo nombres)

- **`platform`:** `DATABASE_URL`, `SERVICIO_HOST`, `MIGRAR_AL_ARRANCAR=0`, `COOKIE_SEGURA=1`, `ORIGEN_FRONT` (orígenes del front y de la landing, separados por coma, sin barra final), `FRONT_URL`, `ADMIN_USUARIO`, `ADMIN_CLAVE`, `ADMIN_EMAIL`, `SUPER_ADMIN_USUARIO`, `SUPER_ADMIN_EMAIL`, `EMPRESA_ID`, `EMPRESA_NOMBRE`, `EMPRESA_RUT`, `EMPRESA_ES_SINTETICA`, `PUBLIC_SUCURSAL_ID`, `PUBLIC_API_TOKEN`, `MESA_QR_SECRET`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`.
- **`front`:** `BACKEND_URL`, `PORT`.
- **`web`:** `PLATFORM_PUBLIC_URL`, `PUBLIC_API_TOKEN` (el mismo de `platform`), `MENU_SOURCE`, `ORDERS_ENABLED`.

`EMPRESA_RUT` es obligatorio para que el arranque cree la empresa (la tabla exige RUT único). En staging hoy es sintético; reemplazarlo por el real.

## Google (ingreso)

Cliente OAuth «Aplicación web». URI de redirección exacto, sin barra final: `https://<front>/api/auth/google/callback`, igual a `GOOGLE_REDIRECT_URI`. Solo entra un correo ya vinculado a un usuario (`ADMIN_EMAIL` lo vincula al administrador al arrancar; después, `POST /usuarios/{id}/email`). Con rol privilegiado se pide además el código de dos pasos.

## Cuentas de staging

| Cuenta | Para qué | 2FA |
|---|---|---|
| `admin` (súper administrador, correo de Google vinculado) | La usa la persona responsable | Debe enrolar **su** Google Authenticator en `/cuenta` |
| `caja`, `cocina`, `bodega` | Ingreso simple por rol | No aplica |
| `qa-e2e` | Automatización de pruebas (administrador con todos los roles) | Secreto en `/tmp`, fuera del repositorio |

Las credenciales están en el `.env` local (`STAGING_ADMIN_*`, `STAGING_USR_*`, `STAGING_QA_*`).

### Resetear el 2FA de una cuenta
Con sesión de esa cuenta: `DELETE /cuenta/2fa` con `{"clave": "<clave actual>"}`. Después la persona vuelve a entrar con usuario y clave y se enrola en `/cuenta`. Nadie más debe generar ni ver el secreto de una cuenta real.

## Verificación después de desplegar

```bash
curl -s https://<api>/readiness                      # {"estado":"listo","migraciones":67,...}
curl -s -o /dev/null -w '%{http_code}' https://<api>/accesos   # 401 (existe y exige sesión)
python scripts/e2e_firefox_staging.py                # recorrido completo en Firefox visible
python scripts/capturas_pantallas.py                 # márgenes, desborde y alineación
python scripts/e2e_roles_firefox.py                  # ingreso por rol y primer ingreso
```

Variables de entorno de los scripts: ver el docstring de cada uno (`FADWA_E2E_*`, `STAGING_QA_*`, `FADWA_E2E_TOTP_ARCHIVO`).

## Problemas conocidos

- **Google rechaza el navegador («no es seguro»):** es política de Google contra la automatización; usar un Firefox normal.
- **Cierre de bases temporales falla de forma intermitente en las pruebas locales:** conceder `pg_signal_backend` al rol de pruebas.
- **Arranque de la API falla con `empresas` sin la empresa:** definir `EMPRESA_RUT` (ver arriba).
- **Una pantalla muestra «Tu rol no permite esta acción»:** casi siempre falta activar el 2FA de la cuenta (el ingreso ya lleva a `/cuenta`), o la cuenta no tiene accesos (`/accesos`).
