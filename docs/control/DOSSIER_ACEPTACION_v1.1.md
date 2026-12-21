# Dossier de aceptación v1.1 (borrador mecánico)

Generado por `scripts/dossier_aceptacion.py` sobre `ea63ebaa` con la corrida `evidence/runs/20261221T160724Z_ea63ebaa.json` ({'PASS': 565, 'FAIL': 0, 'ERROR': 0, 'SKIPPED': 0}). **No es la aceptación**: ningún requisito pasa a ACCEPTED hasta el acta v1.1 de Gerencia (B-16).

La clasificación solo comprueba que las pruebas citadas en la matriz existen y pasan en la corrida vigente y que los archivos de evidencia existen. No juzga si la prueba cubre el requisito: eso lo revisa una persona.

| Clase | RF |
|---|---|
| LISTO_PARA_FIRMA | 34 |
| CON_RESERVAS | 20 |
| NO_LISTO | 0 |

| RF | Prio | Título | Clase | Citadas OK | Etiquetadas en corrida | Motivo / reserva |
|---|---|---|---|---|---|---|
| RF-001 | P0 | Perímetro empresarial | CON_RESERVAS | 2/2 | 2 | nota: PostgreSQL; datos sintéticos; CI pendiente |
| RF-004 | P0 | Intercambio confiable (outbox) | CON_RESERVAS | 5/5 | 29 | nota: Outbox transaccional; sin proveedor real |
| RF-005 | P1 | Financiamiento empresarial | CON_RESERVAS | 2/2 | 5 | nota: Simulación interna; sin solicitud externa ni contratación automática. Pendiente acta v1.1 para ACCEPTED. |
| RF-012 | P0 | Liquidación | CON_RESERVAS | 4/4 | 6 | nota: Getnet no integrado (VT-03) |
| RF-014 | P0 | Crédito empresarial | CON_RESERVAS | 2/2 | 8 | nota: Facturación mensual y cobranza SIMULADAS: emisión real bloqueada hasta VT-02; corrección de documentos emitidos sin definir. Pendiente revisión técnica. |
| RF-015 | P0 | Rechazo y reposición | CON_RESERVAS | 3/3 | 2 | nota: Devolución con reintegro de dinero pendiente (Incremento 3) |
| RF-020 | P0 | Disparadores de salida | CON_RESERVAS | 1/1 | 8 | nota: Tres disparadores; crédito con guía simulada |
| RF-023 | P1 | Recepción y aptitud | CON_RESERVAS | 5/5 | 10 | nota: VT-07: plazos sanitarios por protocolo (plazo interno parametrizable por insumo) |
| RF-040 | P0 | Caja y custodia | CON_RESERVAS | 2/2 | 21 | nota: Turno, movimientos con custodia, arqueo, cierre de turno y cierre diario con reapertura autorizada por Gerencia. Falta subtotal Getnet automático (VT-03) y depósitos |
| RF-041 | P0 | Conciliación Getnet | CON_RESERVAS | 2/2 | 6 | nota: SIMULADO: lote sintético; sin Getnet real hasta VT-03 (muestras y evidencia). Pendiente revisión técnica. |
| RF-042 | P0 | Documento de venta | CON_RESERVAS | 2/2 | 8 | nota: SIMULADO hasta VT-01: documentos no válidos tributariamente; sin emisor SII real; transferencia pendiente de matriz tributaria. Pendiente revisión técnica. |
| RF-043 | P0 | Documentación empresarial | CON_RESERVAS | 2/2 | 6 | nota: Documentos de guía y factura mensual con emisor simulado y sin validez tributaria (VT-02). Pendiente revisión técnica. |
| RF-044 | P1 | Contabilidad en Nubox | CON_RESERVAS | 2/2 | 5 | nota: SIMULADO: plan de cuentas y envío de simulación, sin Nubox real (VT-04). Modo real bloqueado. Pendiente revisión técnica. |
| RF-045 | P1 | Personal y Previred | CON_RESERVAS | 2/2 | 4 | nota: SIMULADO: remuneraciones ESTIMADAS con datos sintéticos y planilla Previred simulada, sin envío (VT-04). Pendiente revisión técnica. |
| RF-051 | P1 | Fidelización y campañas | CON_RESERVAS | 3/3 | 4 | nota: Reglas versionadas + ledger de puntos + opt-out + ensayo de migración reconciliada en PostgreSQL; VT-05 pendiente para activar en producción; pendiente acta v1.1. |
| RF-062 | P0 | Continuidad y recuperación | CON_RESERVAS | 3/3 | 4 | nota: CP-06.03 (cola sin conexión) y CP-06.05 (respaldo y restauración automatizada pg_dump/psql + runbook docs/runbooks/respaldo-restauracion.md) probados; política RPO/RTO VT-06 y acta v1.1 pendientes. |
| RF-063 | P1 | Operabilidad | CON_RESERVAS | 2/2 | 7 | nota: Fallos de integración simulados; runbook docs/runbooks/operabilidad-integraciones.md. Aún sin proceso residente para integraciones reales. Pendiente revisión técnica. |
| RF-071 | P0 | Caducidad, descongelación y aptitud | CON_RESERVAS | 1/1 | 14 | nota: CANONICO SDD v1.1 (CR-0002). Descongelación por porciones SIMULADA: sin protocolo sanitario aprobado (VT-07) el modo real se rechaza. Pendiente revisión técnica. D-05 propuesta bajo este RF; D-02 -> RF-091 |
| RF-074 | P0 | Custodia y depósitos de efectivo | CON_RESERVAS | 1/1 | 2 | nota: CANONICO SDD v1.1 (CR-0002). Flujo completo retiro→custodia→depósitos parciales/agrupados→conciliación bancaria segregada/excepción (0135). Pendiente acta v1.1. |
| RF-081 | P1 | Simulación de precios | CON_RESERVAS | 2/2 | 11 | nota: SDD-14 CA-14.06 en PostgreSQL (0129); nunca modifica carta ni precios. Pendiente acta v1.1. |
| INV | P0 | Inventario por ubicación, traslados y consolidado (Gerencia 2026-12-11) | LISTO_PARA_FIRMA | 9/9 | 0 |  |
| RF-002 | P0 | Aislamiento | LISTO_PARA_FIRMA | 4/4 | 19 |  |
| RF-003 | P0 | Núcleo transaccional | LISTO_PARA_FIRMA | 3/3 | 3 |  |
| RF-010 | P1 | Catálogo y venta | LISTO_PARA_FIRMA | 3/3 | 27 |  |
| RF-011 | P1 | Ciclo de comanda | LISTO_PARA_FIRMA | 3/3 | 4 |  |
| RF-013 | P0 | Cuenta virtual autorizada | LISTO_PARA_FIRMA | 3/3 | 2 |  |
| RF-021 | P0 | Identidad del consumo | LISTO_PARA_FIRMA | 3/3 | 6 |  |
| RF-022 | P1 | Preparación y porciones | LISTO_PARA_FIRMA | 2/2 | 2 |  |
| RF-024 | P1 | Conteo y ajustes | LISTO_PARA_FIRMA | 2/2 | 3 |  |
| RF-025 | P1 | Valorización de gestión | LISTO_PARA_FIRMA | 3/3 | 5 |  |
| RF-030 | P1 | Lista semanal | LISTO_PARA_FIRMA | 5/5 | 5 |  |
| RF-031 | P1 | Solicitud y orden | LISTO_PARA_FIRMA | 10/10 | 8 |  |
| RF-032 | P0 | Recepción efectiva | LISTO_PARA_FIRMA | 10/10 | 12 |  |
| RF-033 | P1 | Reclamo y nota de crédito | LISTO_PARA_FIRMA | 6/6 | 6 |  |
| RF-034 | P1 | Obligaciones de proveedores | LISTO_PARA_FIRMA | 7/7 | 5 |  |
| RF-050 | P1 | Pedidos por QR | LISTO_PARA_FIRMA | 2/2 | 27 |  |
| RF-052 | P2 | Expansión comercial | LISTO_PARA_FIRMA | 2/2 | 2 |  |
| RF-053 | P2 | Gestión e IA | LISTO_PARA_FIRMA | 2/2 | 2 |  |
| RF-060 | P0 | Autorización | LISTO_PARA_FIRMA | 4/4 | 34 |  |
| RF-061 | P0 | Trazabilidad y protección | LISTO_PARA_FIRMA | 2/2 | 4 |  |
| RF-070 | P1 | Captura desde factura (D-01) | LISTO_PARA_FIRMA | 4/4 | 3 |  |
| RF-072 | P1 | Agotamiento, mínimos y Excel (D-03, D-09) | LISTO_PARA_FIRMA | 6/6 | 6 |  |
| RF-073 | P1 | Catálogo y discontinuación (SDD-10; D-04 bloqueo por insumos permanece RETIRED) | LISTO_PARA_FIRMA | 2/2 | 6 |  |
| RF-075 | P1 | Inteligencia comercial interna (SDD-12) y precios de mercado (D-06) | LISTO_PARA_FIRMA | 3/3 | 7 |  |
| RF-076 | P1 | Registro de competidores/fuentes (SDD-14) y encargos/perfil Enrique (D-07, D-08, D-11) | LISTO_PARA_FIRMA | 3/3 | 7 |  |
| RF-077 | P1 | Recolección OSINT autorizada (SDD-14; D-10 en RF-073) | LISTO_PARA_FIRMA | 2/2 | 6 |  |
| RF-078 | P1 | Extracción/normalización (SDD-14) y retiros/aviso (D-12) | LISTO_PARA_FIRMA | 3/3 | 11 |  |
| RF-079 | P1 | Tendencias y oportunidades (SDD-14) | LISTO_PARA_FIRMA | 2/2 | 2 |  |
| RF-080 | P2 | Eventos locales (SDD-14) y estadísticas D-14 | LISTO_PARA_FIRMA | 2/2 | 2 |  |
| RF-082 | P1 | Promociones y merma | LISTO_PARA_FIRMA | 2/2 | 9 |  |
| RF-083 | P1 | Experimentación comercial | LISTO_PARA_FIRMA | 2/2 | 7 |  |
| RF-084 | P2 | Memoria y aprendizaje | LISTO_PARA_FIRMA | 2/2 | 8 |  |
| RF-085 | P0 | Gobernanza de fuentes e IA | LISTO_PARA_FIRMA | 3/3 | 4 |  |
| RF-091 | P1 | Ajustes de supervisor (D-02) | LISTO_PARA_FIRMA | 8/8 | 0 |  |
