# Acta v1.1 (borrador) y hoja de decisiones para Gerencia

Borrador del 2026-12-21, actualizado al cierre sobre la versión `v0.8.0` (2026-12-22). **No está firmada ni aprobada.** Las opciones marcadas "propuesta" son
sugerencias técnicas; la decisión es de Gerencia. Nada de esto cambia el estado de un requisito hasta que el acta se firme.

Evidencia de respaldo:
- Harness backend: 580 PASS, 0 FAIL, 1 omitida (`evidence/runs/20261222T142140Z_982742e8.json`).
- Frontend: 89 PASS y `next build`. E2E en Firefox contra staging: 54 PASS, 0 FAIL en `v0.7.0` (`evidence/runs/e2e_firefox_20261221T161551Z.json`; no se repitió completo en `v0.8.0`, solo la revisión de interfaz de las 8 pantallas); ingreso por rol: 10 PASS.
- Detalle por requisito: [`DOSSIER_ACEPTACION_v1.1.md`](DOSSIER_ACEPTACION_v1.1.md) (34 listos para firma, 20 con reservas, 0 no listos).

## Parte 1 · Hoja de decisiones

| ID | Qué se decide | Opciones | Propuesta técnica | Decisión de Gerencia |
|---|---|---|---|---|
| B-11 | Confirmar la numeración canónica RF-071 y RF-074. CR-0002 ya está aplicado: RF-071 = caducidad, descongelación y aptitud (SDD-08); RF-074 = custodia y depósitos (SDD-11); D-02 pasa a RF-091. | Confirmar tal cual / pedir cambios | Confirmar. Cuesta nada en ejecución, solo cierra la trazabilidad. | ☐ Confirmo ☐ Cambios: ______ |
| B-13a | Vigencia del QR de mesa (hoy 180 días). | Mantener / acortar / rotar por turno | Mantener 180 días con rotación manual por caja y administración. | ______ |
| B-13b | Pedido QR en una mesa con cuenta abierta (hoy se rechaza con `409 mesa_ocupada`). | Seguir rechazando / sumar a la cuenta abierta | Seguir rechazando: un QR visible permitiría cargar consumo ajeno. | ______ |
| B-13c | PIN de mesa. | Impreso fijo / display que rota solo | Impreso con rotación por comando. El display exige hardware. | ______ |
| B-09 | RTO y RPO para operar sin internet (VT-06). ADR-0018 ya fija 72 h de operación sin conexión y el respaldo/restauración está verificado. | Valores de RTO y RPO | Gerencia propone los valores; yo los pongo a prueba con un ensayo de restauración. | RTO: ____ RPO: ____ |
| B-14 | Corte productivo: `MENU_SOURCE=platform`, `ORDERS_ENABLED=1`, desplegar `frontend/` y `fadwa-landing`, conectar `www.cafeteriafadwa.com`. | Ahora / tras el piloto / más adelante | Tras el piloto y con B-09 resuelto. | ______ |
| B-16a | Firmar el acta v1.1 para los requisitos de la Parte 2. | Firmar todos / firmar por tramos / no firmar | Firmar por tramos: primero los 34 listos, luego los demás cuando se levanten sus reservas. | ______ |
| B-16b | Adenda v1.2 (RF-087, RF-088, RF-090): aprobar, rechazar o diferir. Hoy está prohibido implementarla. | Aprobar / rechazar / diferir | Diferir hasta cerrar el acta v1.1. | ______ |

Otros pendientes que el dossier saca a la luz y que no son decisión de Gerencia:
- B-10: permiso `project` del token para el tablero Project 2 (titular de GitHub).
- B-15: permiso `push` en `fadwa-landing` (titular de `cafeteriafadwadev`).
- RF-032: resuelto el 2026-12-21. La matriz citaba pruebas del registro de bodega aparte (ADR-0012), que el inventario por ubicación (ADR-0015) reemplazó y cuyas pruebas se retiraron. Ahora cita las vigentes.

## Parte 2 · Borrador del acta

**Acta de aceptación de requisitos, SDD v1.1**

Fecha: ______  Lugar: ______

Asistentes: ______ (Gerencia), ______ (responsable de desarrollo)

1. **Alcance.** La plataforma de Cafetería Fadwa, versión `v0.8.0`, commit `982742e` de `fadwa-platform`, con la evidencia
   listada en el encabezado y en el dossier.
2. **Requisitos que se aceptan.** Los marcados como `LISTO_PARA_FIRMA` en el dossier, uno por uno:
   ☐ todos ☐ solo los siguientes: ______
3. **Requisitos aceptados con reservas.** Los de la clase `CON_RESERVAS`. Para cada uno, Gerencia declara si acepta lo
   probado en simulación y se compromete a aportar la validación externa (VT-01 a VT-07) antes de activar el modo real:
   ☐ acepta con las reservas del dossier ☐ difiere: ______
4. **Requisitos no aceptados.** Los que figuren como `NO_LISTO` (hoy ninguno) quedan en TESTED hasta corregir su trazabilidad.
5. **Lo que el acta no cubre.** La integración real con SII, Getnet, Nubox y Previred; el paso a producción pública (B-14);
   y la Adenda v1.2.
6. **Decisiones tomadas.** Las de la hoja de la Parte 1, con su respuesta.
7. **Efecto.** Los requisitos aceptados pasan a ACCEPTED en la matriz, `IMPLEMENTATION_STATUS.md` y el tablero. Los
   issues padre se cierran solo después, con PR, prueba y revisión.

Firmas: ______ (Gerencia)   ______ (responsable de desarrollo)

*Una simulación aceptada no acredita una integración real.*
