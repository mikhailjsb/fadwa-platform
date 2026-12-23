import test from 'node:test'
import assert from 'node:assert/strict'
import {
  textoVariacion, textoVsFadwa, textoAlertaPrecio, resumenDescubrimiento, nivelMasAlto,
  textoParidad, textoPosicionRadar, resumenVigilancia, resumenAprobacion, fuentesPorAprobar,
  textoTramo, textoHashtag, lineasEstadoVigilancia, lineasEstadoBarrido,
  textoPosicion, textoCobertura, textoConclusion,
  textoEstadoCorrida, textoDisparadaPor, textoEstadoFuente, textoEstadoEmpareje,
  textoSeveridad, textoTipoPrecio, textoMetodo, claveAltaFuenteWeb, lineasVistaPrevia, textoEjemploPrecio, lineasContacto,
  textoTipoDecision, textoEstadoDecision, textoImpactoDecision, textoCoberturaPanel,
  resumenSiembraPanel, resumenCaptura, evidenciaDecisionLineas,
} from '../lib/competencia.js'
import { readFileSync } from 'node:fs'

test('la variación se lee en palabras y nunca se inventa', () => {
  assert.equal(textoVariacion(-16.7), '−16,7 %')
  assert.equal(textoVariacion(5.2), '+5,2 %')
  assert.equal(textoVariacion(0), 'sin cambios')
  for (const sin of [null, undefined, NaN]) assert.equal(textoVariacion(sin), '—')
})

test('la comparación con Fadwa dice quién cobra más', () => {
  assert.equal(textoVsFadwa(-6.2), 'cobra 6,2 % menos que Fadwa')
  assert.equal(textoVsFadwa(3.1), 'cobra 3,1 % más que Fadwa')
  assert.equal(textoVsFadwa(0), 'mismo precio que Fadwa')
  assert.match(textoVsFadwa(null), /sin producto equivalente/)
})

test('las alertas dicen competidor, producto, valor anterior y nuevo', () => {
  const t = textoAlertaPrecio({ tipo: 'cambio_precio', competidor: 'Café Norte', producto: 'Latte', variante: '250ml', valor_anterior_clp: 3600, valor_nuevo_clp: 3000, variacion_pct: -16.7 })
  assert.match(t, /Café Norte: Latte 250ml pasó de \$3\.600 a \$3\.000 \(−16,7 %\)/)
  assert.match(textoAlertaPrecio({ tipo: 'nueva_promocion', competidor: 'Café Sur', producto: '2 cafés', valor_nuevo_clp: 5000, vigencia: 'hasta domingo' }), /nueva promoción de 2 cafés a \$5\.000 \(hasta domingo\)/)
})

test('el resumen del descubrimiento y el nivel de una fuente', () => {
  assert.match(resumenDescubrimiento({ estado: 'ejecutada', encontrados: 12, competidores_nuevos: 8, duplicados: 4, fuentes_pendientes: 5 }), /12 negocios: 8 nuevos, 4 ya registrados y 5 fuentes pendientes/)
  assert.match(resumenDescubrimiento({ estado: 'diferida' }), /ocupado/)
  assert.equal(nivelMasAlto([]), 'ok')
  assert.equal(nivelMasAlto([{ nivel: 'atencion' }]), 'atencion')
  assert.equal(nivelMasAlto([{ nivel: 'atencion' }, { nivel: 'bloqueo' }]), 'bloqueo')
})

test('paridad y posición de mercado en palabras', () => {
  assert.equal(textoParidad(6.2), '+6,2 %')
  assert.equal(textoParidad(-3), '−3,0 %')
  assert.equal(textoParidad(0), 'alineada')
  assert.equal(textoParidad(null), '—')
  assert.equal(textoPosicionRadar('sobre_mercado'), 'sobre el mercado')
  assert.equal(textoPosicionRadar('bajo_mercado'), 'bajo el mercado')
  assert.equal(textoPosicionRadar('alineado'), 'alineada')
})

test('textoTramo y textoHashtag', () => {
  assert.equal(textoTramo({ dia: 'martes', hora: '10:00', publicaciones: 24, porcentaje: 88.9 }), 'martes 10:00 · 24 publicaciones (88,9 %)')
  assert.equal(textoTramo({ dia: 'sábado', hora: '18:00', publicaciones: 1, porcentaje: 3.7 }), 'sábado 18:00 · 1 publicación (3,7 %)')
  assert.equal(textoHashtag({ hashtag: '#kuchen', conteo: 8, variacion_pct: null }), '#kuchen · 8 veces · nuevo')
  assert.equal(textoHashtag({ hashtag: '#navidad', conteo: 6, variacion_pct: 50 }), '#navidad · 6 veces · +50 %')
})

test('resumenVigilancia cuenta fuentes, competidores nuevos, pendientes y avisos', () => {
  assert.equal(resumenVigilancia(null), '')
  assert.equal(resumenVigilancia({ fuentes_sincronizadas: 1, descubrimiento: [], errores: [], fuentes_pendientes_de_aprobacion: 0 }), '1 fuente revisada.')
  assert.equal(
    resumenVigilancia({ fuentes_sincronizadas: 3, descubrimiento: [{ competidores_nuevos: 2 }, { competidores_nuevos: 1 }], errores: ['x'], fuentes_pendientes_de_aprobacion: 4 }),
    '3 fuentes revisadas · 3 competidores nuevos · 4 por aprobar. 1 aviso (una fuente no respondió)')
})

test('resumenAprobacion y fuentesPorAprobar', () => {
  assert.equal(resumenAprobacion({ aprobadas: 1, rechazadas: [] }), '1 fuente aprobada.')
  assert.equal(resumenAprobacion({ aprobadas: 5, rechazadas: [{}, {}] }), '5 fuentes aprobadas, 2 no se pudo aprobar.')
  const fs = [
    { estado: 'pendiente', registrado_por: 'sistema:vigilancia-mercado' },
    { estado: 'pendiente', registrado_por: 'u-ger' },
    { estado: 'aprobada', registrado_por: 'sistema:vigilancia-mercado' },
  ]
  assert.equal(fuentesPorAprobar(fs).length, 1)
})

test('lineasEstadoVigilancia: apagada, y encendida con fuentes, lecturas y avisos', () => {
  assert.deepEqual(lineasEstadoVigilancia(null), [])
  assert.match(lineasEstadoVigilancia({ habilitada: false })[0], /apagada/)
  const l = lineasEstadoVigilancia({
    habilitada: true, horarios: ['09:00', '16:00'], proxima_franja: '2026-12-23T16:00:00-03:00', ultima_recoleccion: '2026-12-23T09:01:00-03:00',
    fuentes: { aprobadas: 2, pendientes: 3, suspendidas: 1 }, recolecciones_24h: { ejecutada: 4, diferida: 1, fallida: 0, suspendida: 0 },
    senales: { total: 114, en_revision: 2 }, ultimo_error: { en: '2026-12-23T09:00:00-03:00', detalle: 'robots.txt no permite' },
  })
  assert.equal(l[0], 'Revisa a las 09:00 y 16:00 (hora de Chile); próxima: 23-12-2026 16:00.')
  assert.equal(l[1], 'Última lectura de una fuente: 23-12-2026 09:01.')
  assert.equal(l[2], 'Fuentes: 2 aprobadas, 3 por aprobar, 1 suspendidas.')
  assert.equal(l[3], 'Últimas 24 h: 4 lecturas correctas, 1 diferidas.')
  assert.equal(l[4], 'Precios guardados: 114 (2 esperan revisión).')
  assert.match(l[5], /Último aviso \(23-12-2026 09:00\): robots/)
})

test('lineasEstadoBarrido: apagado, y con puntos vencidos sin descontar', () => {
  assert.match(lineasEstadoBarrido({ habilitado: false })[0], /apagado/)
  const l = lineasEstadoBarrido({ habilitado: true, hora: '03:30', proxima: '2026-12-24T03:30:00-03:00', ultimo_vencimiento: null, puntos_vencidos_24h: 0, puntos_vencidos_sin_descontar: 40 })
  assert.equal(l[0], 'Corre cada día a las 03:30 (hora de Chile); próxima: 24-12-2026 03:30.')
  assert.equal(l[1], 'Aún no ha vencido ningún punto.')
  assert.match(l[2], /^40 puntos vencidos esperan/)
})

test('textoPosicion: sobre, bajo, en rango y sin producto equivalente', () => {
  assert.equal(textoPosicion({ fadwa_precio_clp: 4500, diferencia_vs_mediana_pct: 20, posicion: 'sobre' }), '20 % sobre la mediana')
  assert.equal(textoPosicion({ fadwa_precio_clp: 2500, diferencia_vs_mediana_pct: -13.8, posicion: 'bajo' }), '13,8 % bajo la mediana')
  assert.equal(textoPosicion({ fadwa_precio_clp: 3800, diferencia_vs_mediana_pct: 1.3, posicion: 'en_rango' }), 'En rango (+1,3 % de la mediana)')
  assert.match(textoPosicion({ fadwa_precio_clp: null }), /no tiene este producto equivalente/)
})

test('textoCobertura dice cuánto se ve y por qué falta el resto', () => {
  assert.equal(textoCobertura(null), 'Aún no hay competidores registrados.')
  const t = textoCobertura({ competidores_conocidos: 25, con_precios: 4, cobertura_pct: 16, sin_precios_por_motivo: { sin_sitio_web: 15, solo_red_social_o_delivery: 4, fuente_sin_precios_legibles: 2, fuente_pendiente_de_aprobacion: 0 } })
  assert.equal(t, 'Se ven los precios de 4 de 25 negocios conocidos (16 %). Los demás: 15 sin sitio web propio; 4 solo red social o delivery (sus términos no permiten leerlos); 2 carta no legible (imagen o JavaScript).')
})

test('textoConclusion no afirma nada sin 3 competidores', () => {
  assert.match(textoConclusion([]), /hipótesis/)
  assert.match(textoConclusion([{ comparable: true, solidez: 'baja' }, { comparable: true, solidez: 'baja' }]), /2 productos llegan a 2 competidores y se necesitan 3 o más/)
  assert.equal(textoConclusion([{ comparable: true, solidez: 'solida' }]), '1 producto tiene evidencia sólida (3 o más competidores).')
  assert.match(textoConclusion([{ comparable: false, solidez: 'solida' }]), /hipótesis/, 'lo no comparable (sin tamaño) no cuenta')
})

test('estados técnicos se leen en castellano y sin variables de entorno', () => {
  assert.equal(textoEstadoCorrida('en_curso'), 'En curso')
  assert.equal(textoEstadoCorrida('ok'), 'Correcta')
  assert.equal(textoEstadoCorrida('parcial'), 'Parcial')
  assert.equal(textoDisparadaPor('sistema:vigilancia-mercado'), 'Automática')
  assert.equal(textoDisparadaPor('a1b2c3d4-e5f6-7890-abcd-ef1234567890'), 'Manual')
  assert.equal(textoEstadoFuente('pendiente'), 'Pendiente')
  assert.equal(textoEstadoEmpareje('sugerido'), 'Sugerido')
  assert.equal(textoSeveridad('atencion'), 'Atención')
  assert.equal(textoTipoPrecio('promocional'), 'Promoción')
  assert.equal(textoMetodo('web_publica'), 'Web pública')
  assert.equal(lineasEstadoVigilancia({ habilitada: false })[0], 'La vigilancia automática está apagada en este ambiente.')
  assert.doesNotMatch(lineasEstadoVigilancia({ habilitada: false })[0], /MERCADO_/)
  assert.doesNotMatch(lineasEstadoBarrido({ habilitado: false })[0], /FIDELIZACION_/)
})

test('el alta de fuente web pide a api() una clave de idempotencia', () => {
  const clave = claveAltaFuenteWeb()
  assert.match(clave, /^web-[0-9a-f-]{36}$/i)
  const fuente = readFileSync(new URL('../app/gestion/competencia.js', import.meta.url), 'utf8')
  assert.match(fuente, /clave:\s*claveAltaFuenteWeb\(\)/)
  assert.doesNotMatch(fuente, /headers:\s*\{\s*'Idempotency-Key'/)
})

test('lineasVistaPrevia: lo que leería, y el motivo cuando no se puede leer', () => {
  assert.deepEqual(lineasVistaPrevia(null), [])
  assert.deepEqual(lineasVistaPrevia({ leida: false, motivo: 'robots.txt no permite la consulta automática' }), ['No se pudo leer: robots.txt no permite la consulta automática.'])
  const l = lineasVistaPrevia({ leida: true, nombre_comercial: 'Café Luna', mensaje: 'Leería 6 precios de cafetería (3 comparables).', lineas_con_precio: 8, de_cafeteria: 6, comparables: 3 })
  assert.equal(l[0], 'Negocio: Café Luna.')
  assert.equal(l[1], 'Leería 6 precios de cafetería (3 comparables).')
  assert.equal(l[2], '8 líneas con precio; 6 de cafetería; 3 con tamaño (comparables).')
})

test('textoEjemploPrecio', () => {
  assert.equal(textoEjemploPrecio({ producto: 'Capuccino', variante: 'chico', precio_clp: 2800, tipo_precio: 'regular' }), 'Capuccino chico · $2.800')
  assert.equal(textoEjemploPrecio({ producto: 'Desayuno / combo', variante: null, precio_clp: 7500, tipo_precio: 'combo' }), 'Desayuno / combo (combo) · $7.500')
})

test('lineasContacto: solo lo que hay, y avisa de lo descartado por parecer personal', () => {
  assert.deepEqual(lineasContacto(null), [])
  assert.deepEqual(lineasContacto({ telefono: '+56 42 2212345', email_comercial: 'hola@cafeluna.cl', descartados_por_parecer_personales: 0 }),
    ['Teléfono: +56 42 2212345', 'Correo comercial: hola@cafeluna.cl'])
  const l = lineasContacto({ direccion: 'Arauco 123, Chillán', horarios: 'Mo-Fr 08:30-20:00', sitio_web: 'https://cafeluna.cl', descartados_por_parecer_personales: 2 })
  assert.equal(l[0], 'Dirección: Arauco 123, Chillán')
  assert.equal(l[l.length - 1], '2 datos se descartaron por parecer personales (revisar si corresponde).')
  assert.match(lineasContacto({ descartados_por_parecer_personales: 1 })[0], /^1 dato se descartó por parecer personal /)
})

test('ciclo comercial: etiquetas en castellano y sin estados técnicos crudos en UI', () => {
  assert.equal(textoTipoDecision('ajuste_precio'), 'Ajuste de precio')
  assert.equal(textoTipoDecision('combo_hora_valle'), 'Combo en hora valle')
  assert.equal(textoTipoDecision('reactivacion_club'), 'Reactivación Club Fadwa')
  assert.equal(textoTipoDecision('contraoferta_promo'), 'Contraoferta a promoción')
  assert.equal(textoEstadoDecision('propuesta'), 'Propuesta')
  assert.equal(textoEstadoDecision('en_ejecucion'), 'En ejecución')
  assert.equal(textoEstadoDecision('medida'), 'Medida')
  assert.equal(textoImpactoDecision({ impacto_mensual_estimado_clp: null, base_calculo: 'estimado_sin_pos' }), 'Sin ventas POS aún para estimar monto')
  assert.equal(textoImpactoDecision({ impacto_mensual_estimado_clp: 120000, base_calculo: 'pos_real' }), '$120.000 / mes de margen neto')
  assert.match(textoImpactoDecision({ impacto_mensual_estimado_clp: null, base_calculo: 'pos_real', requiere_datos_pos: false }), /^Sin un monto único estimable/,
    'una decisión de revisar la carta no es «falta de ventas»: hay ventas y no hay un monto honesto que dar')
  assert.equal(textoTipoDecision('ingenieria_menu'), 'Ingeniería de menú')
  assert.match(textoCoberturaPanel({ competidores_con_precios_vigentes: 3, total_competidores_activos: 9, cobertura_pct: 33.3 }), /3 de 9/)
  assert.match(resumenSiembraPanel({ creados: 9, ya_existian: 0, total_panel: 9 }), /9 nuevas/)
  assert.match(resumenCaptura({ precios_guardados: 4, items_con_precio: 4 }), /4 precios guardados/)
  const ev = evidenciaDecisionLineas({
    evidencia: {
      competencia: { mediana_mercado_clp: 3500, muestra: 3 },
      costo_margen: { costo_receta_clp: 900, margen_actual_pct: 55.5, precio_sugerido_clp: 3500 },
      salon: { franja_dia: 1, franja_hora: 15 },
      club: { socios_objetivo_count: 12 },
    },
  })
  assert.ok(ev.some((x) => /mediana/.test(x)))
  assert.ok(ev.some((x) => /hora valle/i.test(x)))
  assert.ok(ev.some((x) => /12 socios/.test(x)))
})

test('la subpestaña Decisiones es la primera y el panel no inventa montos', () => {
  const fuente = readFileSync(new URL('../app/gestion/competencia.js', import.meta.url), 'utf8')
  const lib = readFileSync(new URL('../lib/competencia.js', import.meta.url), 'utf8')
  assert.match(fuente, /\{ id: 'decisiones', label: 'Decisiones' \}/)
  assert.match(fuente, /useState\('decisiones'\)/)
  assert.match(fuente, /Actualizar decisiones/)
  assert.match(fuente, /Cargar 9 cafeterías de Chillán/)
  assert.match(fuente, /Captura rápida de carta o promoción/)
  assert.match(lib, /Sin ventas POS aún para estimar monto/)
  assert.match(fuente, /textoImpactoDecision/)
  assert.match(fuente, /Aprobar/)
  assert.match(fuente, /Pasar a ejecución/)
  assert.match(fuente, /Medir resultado/)
  assert.match(fuente, /Exportar CSV/)
  assert.match(fuente, /Variación de venta en franja/)
  assert.doesNotMatch(fuente, /delta venta franja/)
  assert.match(fuente, /WhatsApp/)
  assert.match(fuente, /'Correo'/)
  assert.doesNotMatch(fuente, /GEMINI_API_KEY|MERCADO_VIGILANCIA/)
  assert.doesNotMatch(fuente, /RF-\d+|IN-\d+|CA-\d+/)
  // Decisiones aparece antes que Resumen en SUBS
  const iDec = fuente.indexOf("{ id: 'decisiones'")
  const iRes = fuente.indexOf("{ id: 'resumen'")
  assert.ok(iDec >= 0 && iRes > iDec)
})

