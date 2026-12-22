# Registro de riesgos

Corte: 2026-12-22 (`v0.10.0`).

| ID | Riesgo | Prob. | Impacto | Mitigación implementada / pendiente | Estado |
|---|---|---|---|---|---|
| R-01 | Salida de inventario duplicada por reintentos o concurrencia | Baja | Alto | Restricción única por `(empresa_id, sucursal_id, unidad_consumo_id)` y pruebas concurrentes en PostgreSQL 16 | Mitigado |
| R-02 | Cobro duplicado ante respuesta incierta | Baja | Alto | `Idempotency-Key` obligatoria con conflicto 409 ante cuerpo distinto + conciliación de pagos/documentos inciertos | Mitigado |
| R-03 | Fuga de datos entre empresas o sucursales | Baja | Alto | Ámbito derivado en servidor, FK compuestas `(empresa_id, sucursal_id)`, recurso ajeno responde 404 y QR de otra sucursal responde 422 `qr_invalido` | Mitigado |
| R-04 | Dos líneas de código divergentes en platform | — | — | PR #143–#146 cerrados según ADR-0001; toda la operación consolidada en `servicio/` | Cerrado |
| R-05 | Abuso del canal público (`/api/v1/public/*` y QR de mesa) | Media | Alto | Token QR opaco de 256 bits (`token_hash` HMAC), PIN 4 dígitos HMAC con bloqueo 10 min tras 5 fallos, rate limit directo por IP en platform (lecturas/pedidos) y alerta `alerta_abuso_publico`; pendiente display de PIN rotativo (B-13) y mover contadores a Redis si escala a >1 réplica | Parcialmente mitigado |
| R-06 | Reglas tributarias o bancarias aplicadas sin VT-01..VT-04 | Baja | Alto | Adaptadores de SII, Getnet, Nubox y Previred bloqueados en modo `simulado` por configuración y etiquetados explícitamente en `/gestion` | Mitigado |
| R-07 | Pérdida de continuidad ante caída de red o fallo de BD | Baja | Alto | Caja offline-first (`cola.js` + `X-Ocurrido-En` + service worker), respaldo/restauración verificada `pg_dump` → `psql` (RF-062) y bandeja de operabilidad con reintentos (RF-063) | Mitigado |
| R-08 | Desfase entre `fadwa-platform` (contrato `0.6.0`) y `fadwa-landing` en producción | Media | Medio | Contrato y variantes publicados en `main` y desplegados en staging (B-15 cerrado); falta el corte de producción (B-14) y despliegue conjunto | Abierto |
| R-09 | Cuenta de súper administrador sin 2FA propio o con un secreto conocido por terceros | Media | Alto | El secreto lo ve solo quien se enrola en `/cuenta`; el reset exige la clave actual; una cuenta de QA separada automatiza pruebas. Pendiente: enrolar el 2FA real (B-18) | Abierto |
| R-10 | Empresa creada con un RUT sintético en un ambiente que luego se use con datos reales | Media | Medio | El RUT viene de `EMPRESA_RUT` y la empresa de staging está marcada como sintética; reemplazar antes de cargar datos reales (B-17) | Abierto |
| R-11 | Tablas de negocio con `empresa_id` sin clave foránea (18; 10 de negocio, incluida `usuarios`) permiten filas huérfanas | Media | Medio | Migración `0147_fk_empresa_negocio` (reversible) agrega FK a las 10 tablas de negocio; tablas de infraestructura/históricas se toleran | Mitigado |
| R-12 | CSP del front con `unsafe-inline` en scripts (exigido por Next.js sin nonces) | Baja | Medio | La landing ya usa CSP estricta; migrar el front a nonces | Abierto |
| R-13 | Decisiones de precio con costos incompletos o con un factor de «costos extra» sin confirmar | Media | Alto | La auditoría marca INCOMPLETO y no cuenta faltantes como cero; el IVA y los costos extra son parámetros pendientes de Gerencia (B-19) | Abierto |
| R-14 | Staging desfasado respecto de `main` (ya ocurrió: API sin `/accesos` y con una CSP errónea) | Media | Bajo | `GET /version` y la sección de verificación del runbook de staging; desplegar siempre desde `main` | Mitigado |
