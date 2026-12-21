# ADR-0021 — Ingreso: usuario y clave, Google y alta guiada del segundo factor

Estado: implementado y verificado en staging (sin ACCEPTED hasta el acta v1.1)
Fecha: 2026-12-21
Relacionado: RF-060 (segundo factor), SEC-A02, SEC-A05, `servicio/google_oidc.py`, ADR-0020
Decide: responsable de desarrollo

## Contexto
La API ya tenía ingreso con usuario y clave + TOTP y un adaptador de Google, pero el front no tenía botón de Google, la API redirigía a `/login` (ruta inexistente) y un rol privilegiado sin 2FA solo alcanzaba su sesión y su cuenta, de modo que veía «Tu rol no permite esta acción» sin saber que faltaba activar el factor. Además un envío del formulario antes de cargar el JavaScript era un `GET` nativo con la clave en la URL.

## Decisión
1. **Google** ingresa solo a un correo ya vinculado a una cuenta (sin aprovisionamiento). Un rol con privilegio pide además el código de dos pasos (`/login?paso=totp_google`). Los retornos de error (`cuenta_sin_vinculo`, `mfa_requerido`, `google_vencido`, `acceso_denegado`, `google_fallo`) tienen pantalla y mensaje propios; un código desconocido no se refleja en la página.
2. **`POST /sesion` informa `segundo_factor_requerido`** (rol privilegiado o con membresía que lo exige, y sin factor activo). El front lleva directo a `/cuenta?requerido=1` con la explicación.
3. **El secreto del factor lo conoce solo quien se enrola.** `/cuenta` muestra el QR de `GET /cuenta/2fa/qr`; el reset (`DELETE /cuenta/2fa`) exige la clave actual. Para automatizar pruebas existe una cuenta de QA separada con su propio factor.
4. **El botón «Ingresar» está desactivado hasta que la página carga**; así una clave nunca viaja en la URL.
5. Se agrega la pantalla `/accesos` y `servicio/accesos.py` (ver ADR-0022).

## Consecuencias
- Google bloquea los navegadores controlados por automatización: se prueba en un Firefox normal; el resto se automatiza con Playwright.
- Cada código TOTP se acepta una sola vez (SA-TOTP-01); las pruebas automáticas esperan al siguiente intervalo.

## Verificación
`scripts/e2e_roles_firefox.py` (10 PASS), `scripts/e2e_firefox_staging.py` secciones C–E, `frontend/tests/google.test.mjs`, `cuenta.test.mjs`, `test_api.py::test_el_ingreso_avisa_si_el_rol_exige_activar_el_segundo_factor`. Google verificado en Firefox real con la cuenta de la cafetería hasta `/caja`.
