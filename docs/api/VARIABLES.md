# Variables de entorno (generado)

> Generado por `scripts/exportar_variables.py` leyendo `servicio/` con `ast`: es lo que el código **realmente** lee. No editar a mano. 🔐 = secreta: solo en el servidor, nunca en el repo, en un log ni en el front. `NEXT_PUBLIC_*` son del front y sí viajan al navegador (ver `frontend/`).

**118 variables.** El .env de ejemplo (`.env.example`) trae solo las de uso habitual.

## Base de datos

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `DATABASE_URL` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py`, `servicio/importar_carta.py` |

## Sesión, cookies y CORS

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `ADMIN_CLAVE` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `ADMIN_EMAIL` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `ADMIN_USUARIO` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `COOKIE_SAMESITE` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `COOKIE_SEGURA` |  | `0` | `servicio/configuracion.py` |
| `FRONT_URL` |  | `http://localhost:3000` | `servicio/configuracion.py` |
| `GOOGLE_CLIENT_ID` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `GOOGLE_CLIENT_SECRET` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `GOOGLE_REDIRECT_URI` |  | `http://localhost:8080/auth/google/callback` | `servicio/configuracion.py` |
| `MFA_ESTRICTO` |  | sin valor (apagada o vacía) | `servicio/rutas/comun.py` |
| `ORIGEN_FRONT` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `ORIGEN_LANDING` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `SESSION_HORAS` |  | `12` | `servicio/configuracion.py` |
| `SUPER_ADMIN_EMAIL` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `SUPER_ADMIN_USUARIO` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |

## API pública y borde

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `EDGE_SHARED_SECRET` | 🔐 | sin valor (apagada o vacía) | `servicio/public/eventos_seguridad.py`, `servicio/public/rutas.py` |
| `MESA_QR_SECRET` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `PUBLICO_MAX_POR_MINUTO` |  | `6` | `servicio/configuracion.py` |
| `PUBLIC_ABUSE_ALERT_UMBRAL` |  | `10` | `servicio/configuracion.py` |
| `PUBLIC_API_TOKEN` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py`, `servicio/rutas/comun.py` |
| `PUBLIC_AUTOBAN_ACTIVO` |  | `1` | `servicio/public/eventos_seguridad.py` |
| `PUBLIC_AUTOBAN_PUNTAJE` |  | `12` | `servicio/public/eventos_seguridad.py` |
| `PUBLIC_GEO_PAISES_PERMITIDOS` |  | sin valor (apagada o vacía) | `servicio/public/eventos_seguridad.py` |
| `PUBLIC_ORDERS_IP_HORA` |  | sin valor (apagada o vacía) | `servicio/public/limite.py` |
| `PUBLIC_ORDERS_IP_MAX` |  | `10` | `servicio/configuracion.py`, `servicio/public/limite.py` |
| `PUBLIC_ORDERS_MESA_MAX` |  | sin valor (apagada o vacía) | `servicio/public/limite.py` |
| `PUBLIC_ORDERS_PHONE_MAX` |  | sin valor (apagada o vacía) | `servicio/public/limite.py` |
| `PUBLIC_ORDERS_RATE_MAX` |  | `60` | `servicio/configuracion.py` |
| `PUBLIC_ORIGIN` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `PUBLIC_QR_EXPIRA_MINUTOS` |  | `20` | `servicio/public/eventos_seguridad.py`, `servicio/public/pedidos.py` |
| `PUBLIC_QR_MAX_ABIERTOS_SUCURSAL` |  | `30` | `servicio/public/eventos_seguridad.py` |
| `PUBLIC_QR_MAX_MONTO_CLP` |  | `150000` | `servicio/public/eventos_seguridad.py`, `servicio/public/pedidos.py` |
| `PUBLIC_READ_RATE_MAX` |  | `180` | `servicio/configuracion.py` |
| `PUBLIC_SUCURSAL_ID` |  | `CENTRO` | `servicio/configuracion.py` |
| `RECAPTCHA_SECRET_KEY` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |

## Empresa

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `EMPRESA_ES_SINTETICA` |  | `0` | `servicio/cafeteria/pasarelas.py`, `servicio/configuracion.py`, `servicio/integraciones/cliente_seguro.py` |
| `EMPRESA_ID` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `EMPRESA_NOMBRE` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `EMPRESA_RUT` |  | sin valor (apagada o vacía) | `servicio/configuracion.py`, `servicio/facturas_proveedor.py` |
| `EMPRESA_TITULAR` |  | `0` | `servicio/configuracion.py` |

## Pasarelas e integraciones

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `GETNET_REAL_HABILITADO` |  | sin valor (apagada o vacía) | `servicio/cafeteria/rutas_conciliacion_getnet.py` |
| `GETNET_WEBHOOK_SECRET` | 🔐 | sin valor (apagada o vacía) | `servicio/integraciones/rutas.py` |
| `INTEGRACIONES_MASTER_KEY` | 🔐 | sin valor (apagada o vacía) | `servicio/integraciones/cliente_seguro.py` |
| `NUBOX_INTEGRACION_APROBADA` |  | sin valor (apagada o vacía) | `servicio/cafeteria/contabilidad_simulada.py` |
| `PASARELAS_SECRETO_MAESTRO` | 🔐 | sin valor (apagada o vacía) | `servicio/cafeteria/pasarelas.py`, `servicio/integraciones/cliente_seguro.py` |

## Notificaciones

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `AVISOS_INTERVALO_SEGUNDOS` |  | `60` | `servicio/configuracion.py` |
| `AVISO_CORREO_DESTINO` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `AVISO_WHATSAPP_DESTINO` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `AVISO_WHATSAPP_IDIOMA` |  | `es` | `servicio/configuracion.py` |
| `AVISO_WHATSAPP_PLANTILLA` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `SECURITY_ALERT_WEBHOOK_URL` |  | sin valor (apagada o vacía) | `servicio/public/eventos_seguridad.py` |
| `SMTP_CLAVE` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `SMTP_HOST` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `SMTP_PUERTO` |  | `587` | `servicio/configuracion.py` |
| `SMTP_REMITENTE` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `SMTP_USUARIO` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `VAPID_PRIVATE_KEY` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `VAPID_SUBJECT` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `WHATSAPP_ACCESS_TOKEN` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `WHATSAPP_APP_SECRET` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `WHATSAPP_PHONE_NUMBER_ID` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `WHATSAPP_VERIFY_TOKEN` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |

## Visión y modelos de IA

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `AGENTE_GUION_JSON` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `GEMINI_API_KEY` | 🔐 | sin valor (apagada o vacía) | `servicio/cafeteria/arte_atril.py`, `servicio/cafeteria/ocr_documentos_bodega.py`, `servicio/configuracion.py` |
| `GEMINI_IMAGEN_MODELO` |  | `gemini-2.0-flash-preview-image-generation` | `servicio/cafeteria/arte_atril.py` |
| `GEMINI_MODELO` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `MODELO_API_KEY` | 🔐 | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `MODELO_BASE_URL` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `MODELO_NOMBRE` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `MODELO_PROVEEDOR` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `VISION_TIEMPO_MAXIMO` |  | sin valor (apagada o vacía) | `servicio/vision.py` |

## Inteligencia comercial

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `GOOGLE_PLACES_API_KEY` | 🔐 | vacío | `servicio/cafeteria/valoracion_competencia.py`, `servicio/cafeteria/vigilancia_mercado.py` |
| `GOOGLE_PLACE_ID_FADWA` |  | sin valor (apagada o vacía) | `servicio/cafeteria/valoracion_competencia.py` |
| `HIKERAPI_KEY` | 🔐 | sin valor (apagada o vacía) | `servicio/cafeteria/colector_mercado.py`, `servicio/cafeteria/vigilancia_mercado.py` |
| `INTELIGENCIA_AUTO_ACTIVA` |  | `1` | `servicio/cafeteria/scheduler_inteligencia.py` |
| `INTELIGENCIA_AUTO_HORAS` |  | calculado | `servicio/cafeteria/scheduler_inteligencia.py` |
| `MERCADO_CATEGORIAS` |  | vacío | `servicio/cafeteria/vigilancia_mercado.py` |
| `MERCADO_HORARIOS` |  | sin valor (apagada o vacía) | `servicio/cafeteria/vigilancia_mercado.py` |
| `MERCADO_NAVEGADOR` |  | sin valor (apagada o vacía) | `servicio/cafeteria/lectores_carta.py` |
| `MERCADO_OCR` |  | sin valor (apagada o vacía) | `servicio/cafeteria/lectores_carta.py` |
| `MERCADO_RENDER` |  | sin valor (apagada o vacía) | `servicio/cafeteria/lectores_carta.py` |
| `MERCADO_URLS_SEMILLA` |  | vacío | `servicio/cafeteria/vigilancia_mercado.py` |
| `MERCADO_VIGILANCIA` |  | sin valor (apagada o vacía) | `servicio/cafeteria/vigilancia_mercado.py` |
| `MERCADO_ZONA` |  | `Chillán` | `servicio/cafeteria/vigilancia_mercado.py` |
| `OSINTGRAM_EXPERIMENTAL_HABILITADO` |  | sin valor (apagada o vacía) | `servicio/cafeteria/colector_mercado.py`, `servicio/cafeteria/vigilancia_mercado.py` |

## Procesos de fondo y despliegue

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `APP_ENV` |  | sin valor (apagada o vacía) | `servicio/cafeteria/pasarelas.py`, `servicio/integraciones/cliente_seguro.py` |
| `FIDELIZACION_BARRIDO` |  | sin valor (apagada o vacía) | `servicio/cafeteria/fidelizacion_tareas.py` |
| `FIDELIZACION_BARRIDO_HORA` |  | calculado | `servicio/cafeteria/fidelizacion_tareas.py` |
| `FIDELIZACION_TOKEN_SERVICIO` | 🔐 | vacío | `servicio/rutas/fidelizacion.py` |
| `INVENTARIO_DOCUMENTAL` |  | `0` | `servicio/configuracion.py` |
| `MIGRAR_AL_ARRANCAR` |  | `1` | `servicio/configuracion.py` |
| `PORT` |  | `8080` | `servicio/configuracion.py` |
| `RAILWAY_ENVIRONMENT` |  | sin valor (apagada o vacía) | `servicio/rutas/comun.py` |
| `RAILWAY_SERVICE_WEB_URL` |  | sin valor (apagada o vacía) | `servicio/configuracion.py` |
| `SERVICIO_HOST` |  | `127.0.0.1` | `servicio/configuracion.py` |
| `SERVICIO_PUERTO` |  | `8080` | `servicio/configuracion.py` |
| `TAREAS_DE_FONDO` |  | `1` | `servicio/configuracion.py` |
| `VERCEL` |  | vacío | `servicio/configuracion.py` |

## Otras

| Variable | | Por defecto | Se lee en |
|---|---|---|---|
| `ALERTA_RECHAZOS_UMBRAL` |  | `20` | `servicio/observabilidad.py` |
| `ALERTA_RECHAZOS_VENTANA` |  | `300` | `servicio/observabilidad.py` |
| `BLOQUEO_IP_SOSPECHOSA` |  | sin valor (apagada o vacía) | `servicio/observabilidad.py` |
| `CONFIAR_PROXY` |  | sin valor (apagada o vacía) | `servicio/rutas/comun.py` |
| `EMISION_CREDITO_REAL_APROBADA` |  | sin valor (apagada o vacía) | `servicio/cafeteria/rutas_credito.py` |
| `EMISION_DTE_REAL_APROBADA` |  | sin valor (apagada o vacía) | `servicio/cafeteria/rutas_documentos_venta.py` |
| `FADWA_ENV` |  | sin valor (apagada o vacía) | `servicio/cafeteria/pasarelas.py`, `servicio/integraciones/cliente_seguro.py` |
| `GOOGLE_ADMIN_EXIGE_MFA` |  | sin valor (apagada o vacía) | `servicio/rutas/acceso.py` |
| `GOOGLE_REVIEWS_URL` |  | sin valor (apagada o vacía) | `servicio/cafeteria/rutas_carta_atril.py` |
| `JWT_SECRET` | 🔐 | sin valor (apagada o vacía) | `servicio/integraciones/cliente_seguro.py` |
| `LOG_NIVEL` |  | `INFO` | `servicio/observabilidad.py` |
| `MEDIR_RESPUESTA` |  | sin valor (apagada o vacía) | `servicio/observabilidad.py` |
| `NEXT_PUBLIC_GOOGLE_REVIEWS_URL` |  | sin valor (apagada o vacía) | `servicio/cafeteria/rutas_carta_atril.py` |
| `PERIMETRO_MODO` |  | calculado | `servicio/core_perimetro.py` |
| `PREVIRED_INTEGRACION_APROBADA` |  | sin valor (apagada o vacía) | `servicio/cafeteria/personal_simulado.py` |
| `PROTOCOLO_DESCONGELACION_APROBADO` |  | sin valor (apagada o vacía) | `servicio/cafeteria/rutas_descongelacion.py` |
| `TOTP_RESPALDO_PEPPER` |  | `fadwa-totp-respaldo` | `servicio/totp.py` |
| `VALORACION_MAX_CONSULTAS_DIA` |  | calculado | `servicio/cafeteria/valoracion_competencia.py` |
| `VALORACION_RETENCION_DIAS` |  | calculado | `servicio/cafeteria/valoracion_competencia.py` |
