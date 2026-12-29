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
  resolverSubCompetencia, queryAlcanceOsint, filtrarAlertasOsint, resumenPulsoAudiencia,
  textoTemaAudiencia, textoSemaforo, textoAlcanceOsint, FILTROS_ALCANCE_OSINT,
  textoAplicarSugerencia, textoProyeccionCategoria, filtrarFilasMatriz,
  chipsCompetidoresSurtido, textoPenetracionSurtido, etiquetaTendenciaIndice,
  textoBadgeStock, claseBadgeStock, textoChipProveedor, textoCantidadCompra,
  cantidadCompraParaPayload,
  presentacionCompraLocal, tituloGrupoListaCompra, tituloSeccionListaCompra,
  textoDesbloqueaProductos, resumenPanelAbastecimiento, textoListaCompraWhatsApp,
  documentoListaCompraHtml, cssDocumentoListaCompra,
  chipsDondeComprar, etiquetaEstadoInsumo, etiquetaEstadoInsumoCorta,
  chipsResumenListaCompra, filtrarItemsListaCompra, textoDesbloqueaCorto,
  textoCoberturaDias, textoSyncAuto, paradasRutaCompra,
  ordenarFilasMatriz, textoTipoFuente, etiquetaUrlFuente, hrefUrlFuente, resumenEficienciaCaptura,
} from '../lib/competencia.js'
import { readFileSync } from 'node:fs'
import { imprimirHtmlAislado } from '../lib/voucher_imprimible.js'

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

test('helpers OSINT: alcance, filtro y pulso de audiencia', () => {
  assert.equal(queryAlcanceOsint('todo'), null)
  assert.equal(queryAlcanceOsint('audiencia_fadwa'), 'audiencia_fadwa')
  assert.equal(queryAlcanceOsint('competencia'), 'competencia')
  assert.equal(FILTROS_ALCANCE_OSINT.length, 3)
  const alertas = [
    { alerta_id: '1', competidor_id: 'c1', alcance: 'competencia' },
    { alerta_id: '2', competidor_id: null, alcance: 'audiencia_fadwa' },
    { alerta_id: '3', competidor_id: 'c2' },
  ]
  assert.equal(filtrarAlertasOsint(alertas, 'audiencia_fadwa').length, 1)
  assert.equal(filtrarAlertasOsint(alertas, 'competencia').length, 2)
  assert.equal(filtrarAlertasOsint(alertas, 'todo').length, 3)
  assert.match(resumenPulsoAudiencia(null), /Sin señales/)
  assert.match(resumenPulsoAudiencia({
    total_senales: 5,
    sentimiento: { positivo: 2, neutro: 2, negativo: 1 },
    temas_frecuentes: [{ tema: 'cafe', etiqueta: 'Café' }],
  }), /5 señales/)
  assert.equal(textoTemaAudiencia('espera'), 'Espera')
  assert.equal(textoAlcanceOsint('audiencia_fadwa'), 'Audiencia Fadwa')
})

test('helpers matriz y semáforo', () => {
  assert.match(textoSemaforo('rojo'), /Rojo/)
  const filas = [
    { producto: 'Latte', categoria: 'cafeteria', semaforo: 'rojo', brecha_pct: -12, competidores: [{ competidor_id: 'a', precio_clp: 3000 }] },
    { producto: 'Té', categoria: 'te', semaforo: 'verde', brecha_pct: 8, competidores: [{ competidor_id: 'a', precio_clp: null }] },
  ]
  assert.equal(filtrarFilasMatriz(filas, { semaforo: 'rojo' }).length, 1)
  assert.equal(filtrarFilasMatriz(filas, { busqueda: 'lat' }).length, 1)
  assert.equal(filtrarFilasMatriz(filas, { competidorId: 'a', tramo: 'm5_p5' }).length, 0)
  const cruceFilas = [
    { producto: 'Latte', mediana_mercado_clp: 3500, impacto_mensual_clp: 12000, brecha_pct: -8 },
    { producto: 'Té', mediana_mercado_clp: null, impacto_mensual_clp: null, brecha_pct: null },
    { producto: 'Muffin', mediana_mercado_clp: 2800, impacto_mensual_clp: -4000, brecha_pct: 12 },
  ]
  assert.equal(filtrarFilasMatriz(cruceFilas, { cruce: 'con' }).length, 2)
  assert.equal(filtrarFilasMatriz(cruceFilas, { cruce: 'sin' }).length, 1)
  assert.equal(filtrarFilasMatriz(cruceFilas, { cruce: 'todos' }).length, 3)
  assert.equal(resolverSubCompetencia('paridad'), 'matriz')
  assert.equal(resolverSubCompetencia('geo'), 'mapa')
  assert.equal(resolverSubCompetencia('desconocido'), 'resumen')
})

test('ordenarFilasMatriz: impacto absoluto, nulos al final, luego brecha', () => {
  const orden = ordenarFilasMatriz([
    { producto: 'Sin dato', impacto_mensual_clp: null, brecha_pct: -40 },
    { producto: 'Chico', impacto_mensual_clp: 2000, brecha_pct: -3 },
    { producto: 'Grande', impacto_mensual_clp: -15000, brecha_pct: 4 },
    { producto: 'Empate brecha', impacto_mensual_clp: 2000, brecha_pct: -18 },
  ])
  assert.deepEqual(orden.map((f) => f.producto), ['Grande', 'Empate brecha', 'Chico', 'Sin dato'])
})

test('textoTipoFuente, etiquetaUrlFuente y resumenEficienciaCaptura', () => {
  assert.equal(textoTipoFuente({ tipo_fuente: 'Carta web' }), 'Carta web')
  assert.equal(textoTipoFuente({ canal_captura: 'texto_libre' }), 'Texto libre')
  assert.equal(textoTipoFuente({ canal_captura: 'foto_carta' }), 'Foto de carta')
  assert.equal(textoTipoFuente({ metodo: 'manual', es_captura_interna: true }), 'OpenStreetMap')
  assert.equal(textoTipoFuente({ metodo: 'web_publica' }), 'Web pública')
  assert.equal(etiquetaUrlFuente({ url: 'https://captura.local/cafe-norte' }), 'Registro manual en terreno')
  assert.equal(etiquetaUrlFuente({ url_publica: 'https://www.cafenorte.cl/carta' }), 'cafenorte.cl/carta')
  assert.equal(etiquetaUrlFuente({ url: null, es_captura_interna: true }), 'Registro manual en terreno')
  assert.equal(etiquetaUrlFuente({ url: null }), 'Registro manual en terreno')
  assert.doesNotMatch(etiquetaUrlFuente({ url: 'https://captura.local/x' }), /captura\.local/)
  assert.equal(hrefUrlFuente({ url: 'https://cafenorte.cl/carta' }), 'https://cafenorte.cl/carta')
  assert.equal(hrefUrlFuente({ url: null, es_captura_interna: true }), null)
  assert.equal(hrefUrlFuente({ url: 'https://captura.local/x' }), null)
  assert.equal(
    resumenEficienciaCaptura({ eficiencia: { fuentes_total: 17, desde_cache: 12, actualizadas: 5, segundos: 1.4 } }),
    '17 fuentes · 12 desde caché · 5 actualizadas en 1,4 s',
  )
  assert.equal(resumenEficienciaCaptura(null), '')
})

test('helpers surtido: chips por cercanía y penetración', () => {
  const chips = chipsCompetidoresSurtido([
    { competidor_id: 'a', nombre: 'Starbucks', precio_clp: 4200, distancia_m: 120 },
    { competidor_id: 'b', nombre: 'Café Norte', precio_clp: 3800 },
  ])
  assert.equal(chips.length, 2)
  assert.match(chips[0].label, /Starbucks/)
  assert.match(chips[0].label, /\$4\.200/)
  assert.match(textoPenetracionSurtido(33.3), /33,3 %/)
  assert.equal(etiquetaTendenciaIndice(95).clase, 'verde')
  assert.equal(etiquetaTendenciaIndice(108).clase, 'rojo')
})

test('mapa Leaflet y huecos de surtido en la UI', () => {
  const fuente = readFileSync(new URL('../app/gestion/competencia.js', import.meta.url), 'utf8')
  assert.match(fuente, /mapa-leaflet-chillan|MapaCompetenciaLeaflet/)
  assert.match(fuente, /\/radar\/surtido\?/)
  assert.match(fuente, /data-testid="huecos-surtido-matriz"/)
  assert.match(fuente, /data-testid="chips-competidores"/)
  const mapa = readFileSync(new URL('../app/gestion/mapa_competencia.js', import.meta.url), 'utf8')
  assert.match(mapa, /data-testid="mapa-leaflet-chillan"/)
  assert.match(mapa, /tile\.openstreetmap\.org/)
  assert.match(mapa, /server\.arcgisonline\.com/)
  assert.match(mapa, /World_Street_Map/)
  assert.match(mapa, /World_Imagery/)
  assert.match(mapa, /Calles OSM/)
  assert.match(mapa, /Esri Calles/)
  assert.match(mapa, /Satélite Esri/)
  assert.match(mapa, /fitBounds/)
  assert.match(mapa, /onTilesFalloRef/)
  assert.match(mapa, /descubrimientos/)
  assert.match(mapa, /invalidateSize/)
  assert.match(mapa, /activo/)
  assert.match(mapa, /Monitoreado/)
  assert.match(mapa, /Hallazgo OSM/)
  assert.doesNotMatch(mapa, /tilesOk/)
  assert.doesNotMatch(mapa, /basemaps\.cartocdn\.com/)
  assert.doesNotMatch(mapa, /cartocdn/)
  assert.match(fuente, /activo=\{sub === 'mapa'\}/)
  assert.match(fuente, /descubrimientos=\{descubrimientosMapa\}/)
  assert.match(fuente, /ya_en_panel/)
  assert.match(fuente, /en_radio/)
  assert.match(fuente, /refrescarGeo/)
  assert.match(fuente, /\/osint\/descubrir-radio/)
  assert.match(fuente, /await cargar\(\)/)
  assert.doesNotMatch(fuente, /RF-\d+|IN-\d+|CA-\d+|VT-\d+/)
  const css = readFileSync(new URL('../app/globals.css', import.meta.url), 'utf8')
  assert.match(css, /\.ci-mapa-lista/)
  assert.match(css, /max-height:\s*360px/)
  assert.match(css, /min-height:\s*52px/)
  assert.match(css, /\.ci-li-txt/)
  assert.match(css, /position:\s*static/)
  assert.doesNotMatch(css, /basemaps\.cartocdn|cartocdn\.com/)
})

test('panel de inteligencia comercial: 5 pestañas, OSINT audiencia y sin códigos internos', () => {
  const fuente = readFileSync(new URL('../app/gestion/competencia.js', import.meta.url), 'utf8')
  assert.match(fuente, /\{ id: 'resumen', label: 'Resumen y predicción' \}/)
  assert.match(fuente, /\{ id: 'matriz', label: 'Matriz de precios' \}/)
  assert.match(fuente, /\{ id: 'mapa', label: 'Mapa por radio' \}/)
  assert.match(fuente, /\{ id: 'osint', label: 'Alertas OSINT' \}/)
  assert.match(fuente, /\{ id: 'fuentes', label: 'Fuentes y captura' \}/)
  assert.match(fuente, /useState\(\(\) => resolverSubCompetencia\('resumen'\)\)/)
  assert.match(fuente, /data-testid="panel-competencia"/)
  assert.match(fuente, /data-testid="filtro-alcance-osint"/)
  assert.match(fuente, /data-testid="pulso-audiencia"/)
  assert.match(fuente, /data-testid="ficha-competidor"/)
  assert.match(fuente, /data-testid="aplicar-sugerencia"/)
  assert.match(fuente, /queryAlcanceOsint/)
  assert.match(fuente, /\/osint\/alertas/)
  assert.match(fuente, /\/radar\/matriz\?/)
  assert.match(fuente, /alcance.*audiencia_fadwa/)
  assert.match(fuente, /Actualizar decisiones/)
  assert.match(fuente, /Captura rápida/)
  assert.match(fuente, /Escanear OSINT/)
  assert.match(fuente, /data-testid="escanear-osint"/)
  assert.match(fuente, /\/osint\/escanear/)
  assert.match(fuente, /data-testid="simulador-estacional"/)
  assert.match(fuente, /Modelo estacional Chillán \+ mercado/)
  assert.match(fuente, /serie_ingresos/)
  assert.match(fuente, /Con cruce/)
  assert.match(fuente, /Página \{info\.pagina\} de \{info\.paginas\}/)
  assert.match(fuente, /← Anterior/)
  assert.match(fuente, /Siguiente →/)
  assert.match(fuente, /Aprobar seleccionadas/)
  assert.match(fuente, /últimos 30 días/)
  assert.doesNotMatch(fuente, /últimos 7 días/)
  assert.match(fuente, /jobs\/\$\{encodeURIComponent\(jobId\)\}/)
  const css = readFileSync(new URL('../app/globals.css', import.meta.url), 'utf8')
  assert.match(css, /\.ci-paginacion/)
  assert.match(css, /\.ci-pills-cruce/)
  assert.match(fuente, /textoImpactoDecision/)
  assert.doesNotMatch(fuente, /GEMINI_API_KEY|MERCADO_VIGILANCIA/)
  assert.doesNotMatch(fuente, /RF-\d+|IN-\d+|CA-\d+|VT-\d+/)
  const iRes = fuente.indexOf("{ id: 'resumen'")
  const iMat = fuente.indexOf("{ id: 'matriz'")
  assert.ok(iRes >= 0 && iMat > iRes, 'resumen va antes que matriz en SUBS')
})

test('helpers stock/receta y mejor proveedor', () => {
  assert.match(textoBadgeStock({ estado: 'ok', etiqueta: 'Stock OK · 45 porciones' }), /🟢.*Stock OK · 45 porciones/)
  assert.match(textoBadgeStock({
    estado: 'bajo_minimo', insumos_faltantes: ['Leche de avena'], porciones_disponibles: 2,
  }), /🟡.*Bajo mínimo/)
  assert.match(textoBadgeStock({
    estado: 'agotado', insumos_faltantes: ['Leche', 'Azúcar'],
  }), /🔴.*faltan 2 insumos/)
  assert.match(textoBadgeStock({ estado: 'sin_conteo' }), /Sin conteo inicial/)
  assert.equal(claseBadgeStock({ estado: 'agotado' }), 'rojo')
  assert.equal(claseBadgeStock({ estado: 'sin_conteo' }), 'gris')
  assert.equal(claseBadgeStock({ estado: 'ok' }), 'verde')
  assert.equal(etiquetaEstadoInsumo('sin_conteo'), 'Sin conteo inicial')
  assert.match(textoChipProveedor({
    proveedor: 'Lácteos Sur', precio_unitario_clp: 1850, es_mejor: true,
    etiqueta: 'Lácteos Sur $1.850 · Mejor precio (−14%)',
  }), /Mejor precio/)
  assert.match(textoChipProveedor({ proveedor: 'Norte', precio_unitario_clp: 2150 }), /Norte/)
  assert.equal(textoCantidadCompra({ cantidad_sugerida: 5600, unidad: 'ml' }), '6 botellas (1 L)')
  assert.equal(textoCantidadCompra({
    nombre: 'Tahini', cantidad_sugerida: 2, unidad: 'g', rubro_compra: 'especialidad_arabe',
  }), '1 frasco (500 g)')
  assert.equal(textoCantidadCompra({
    nombre: 'Aceite de oliva', cantidad_sugerida: 10, unidad: 'ml',
  }), '1 botella (1 L)')
  assert.equal(textoCantidadCompra({
    nombre: 'Huevo', cantidad_sugerida: 2, unidad: 'u',
  }), '1 bandeja (30 u)')
  assert.equal(textoCantidadCompra({
    nombre: 'Palta', cantidad_sugerida: 200, unidad: 'g', rubro_compra: 'frescos_vega',
  }), '1 kg')
  assert.equal(textoCantidadCompra({
    nombre: 'Burma', cantidad_sugerida: 2, unidad: 'u', cantidad_compra_texto: '2 u',
  }), '2 u')
  assert.match(presentacionCompraLocal({ nombre: 'Zatar', cantidad_sugerida: 2, unidad: 'g' }), /500 g/)
  // T-92: payloads de OC / ingresar-comprados usan pack comercial, no demanda cruda.
  assert.equal(cantidadCompraParaPayload({
    nombre: 'Palta', cantidad_sugerida: 200, unidad: 'g', cantidad_compra_base: 1000,
  }), 1000)
  assert.equal(cantidadCompraParaPayload({
    nombre: 'Palta', cantidad_sugerida: 200, unidad: 'g',
  }), 200)
  assert.equal(cantidadCompraParaPayload({ cantidad_sugerida: 0 }), 1)
  assert.equal(cantidadCompraParaPayload(null), 1)
  assert.match(textoDesbloqueaProductos([{ producto: 'Latte avena' }]), /Desbloquea: Latte avena/)
  assert.match(resumenPanelAbastecimiento({
    resumen: { insumos_a_comprar: 2, productos_en_alerta: 1, con_proveedor: 1, sin_proveedor: 1 },
    costo_total_estimado_clp: 12000,
    costo_parcial: true,
  }), /2 insumos a comprar · 1 con proveedor · 1 sin proveedor/)
  assert.match(resumenPanelAbastecimiento({
    resumen: { insumos_a_comprar: 2, con_proveedor: 1, sin_proveedor: 1 },
    costo_total_estimado_clp: 12000,
    costo_parcial: true,
  }), /parcial/)
  assert.match(resumenPanelAbastecimiento({ resumen: { insumos_a_comprar: 0, productos_en_alerta: 0 } }), /nada urgente/)
  const wa = textoListaCompraWhatsApp({
    items: [
      {
        nombre: 'Aceite de oliva', cantidad_sugerida: 10, unidad: 'ml', estado_stock: 'sin_conteo',
        rubro_compra: 'supermercado',
      },
      {
        nombre: 'Tahini', cantidad_sugerida: 2, unidad: 'g', estado_stock: 'sin_conteo',
        rubro_compra: 'especialidad_arabe',
      },
      {
        nombre: 'Huevo', cantidad_sugerida: 2, unidad: 'u', estado_stock: 'sin_conteo',
        rubro_compra: 'supermercado',
      },
    ],
    ruta_compra: {
      paradas: [
        {
          parada_id: 'super',
          nombre: 'Santa Isabel',
          etiqueta_rubro: 'Supermercado',
          rubro: 'supermercado',
          es_tienda_verificada: true,
          items: [
            { nombre: 'Aceite de oliva', cantidad_sugerida: 10, unidad: 'ml' },
            { nombre: 'Huevo', cantidad_sugerida: 2, unidad: 'u' },
          ],
        },
        {
          parada_id: 'arabe',
          nombre: 'Proveedor Especialidad Árabe',
          etiqueta_rubro: 'Especialidad árabe',
          rubro: 'especialidad_arabe',
          es_proveedor_registrado: false,
          items: [
            { nombre: 'Tahini', cantidad_sugerida: 2, unidad: 'g', rubro_compra: 'especialidad_arabe' },
          ],
        },
      ],
    },
    costo_total_estimado_clp: 5000,
    costo_parcial: true,
  })
  assert.match(wa, /Cafetería Fadwa/)
  assert.match(wa, /Arturo Prat 430/)
  assert.match(wa, /\*1\. Supermercado/)
  assert.match(wa, /• Aceite de oliva — 1 botella \(1 L\)/)
  assert.match(wa, /• Huevo — 1 bandeja \(30 u\)/)
  assert.match(wa, /Especialidad árabe/)
  assert.match(wa, /• Tahini — 1 frasco \(500 g\)/)
  // Cero spam «Sin proveedor registrado» (ni por grupo ni por ítem).
  assert.doesNotMatch(wa, /Sin proveedor registrado/)
  assert.doesNotMatch(wa, /Sin proveedor registrado \(grupo\)/)
  assert.doesNotMatch(wa, /pedir 2 g/)
  assert.doesNotMatch(wa, /pedir 10 ml/)
  assert.doesNotMatch(wa, /^\d+\. Tahini — pedir/m)
  assert.match(tituloGrupoListaCompra({
    etiqueta_rubro: 'Especialidad árabe', nombre: 'Proveedor Especialidad Árabe',
    rubro: 'especialidad_arabe',
  }, 1), /Especialidad árabe/)
  assert.equal(tituloSeccionListaCompra({
    etiqueta_rubro: 'Especialidad árabe', nombre: 'Proveedor Especialidad Árabe',
    rubro: 'especialidad_arabe',
  }, 0), '1. Especialidad árabe')
  assert.match(tituloSeccionListaCompra({
    etiqueta_rubro: 'Supermercado', nombre: 'Cugat', rubro: 'supermercado',
    es_tienda_verificada: true,
  }, 2), /3\. Supermercado · Cugat/)
  const chips = chipsDondeComprar({
    nivel2_canales_externos: [
      { fuente: 'busqueda_comercial', nombre: 'Jumbo', enlace: 'https://jumbo.cl/x' },
    ],
    tiendas_chillan_osm: [{ nombre: 'Alvi Centro', distancia_m: 400, enlace: 'https://osm.org/1' }],
  })
  assert.ok(chips.some((c) => c.label.includes('Jumbo')))
  assert.ok(chips.some((c) => c.label.includes('Alvi')))
  assert.equal(etiquetaEstadoInsumoCorta('sin_conteo'), 'Sin conteo')
  assert.equal(etiquetaEstadoInsumoCorta('bajo_minimo'), 'Bajo mín.')
  assert.equal(etiquetaEstadoInsumoCorta('agotado'), 'Agotado')
  assert.equal(textoDesbloqueaCorto([{ producto: 'Capuccino' }, { producto: 'Espresso' }, { producto: 'Latte' }]), 'Capuccino, Espresso +1')
  const chipsCab = chipsResumenListaCompra({
    resumen: { insumos_a_comprar: 9, con_proveedor: 1, sin_proveedor: 8 },
    costo_total_estimado_clp: 288540,
  })
  assert.deepEqual(chipsCab.map((c) => c.label), [
    '9 insumos', '1 con proveedor', '8 sin proveedor', 'Est. $288.540',
  ])
  const chipsKpi = chipsResumenListaCompra({
    resumen: { insumos_a_comprar: 12, criticos: 3, por_reponer: 5, sin_conteo: 4, paradas: 2 },
    costo_total_estimado_clp: 50000,
  })
  assert.ok(chipsKpi.some((c) => c.label.includes('Críticos 3')))
  assert.ok(chipsKpi.some((c) => c.label.includes('Paradas 2')))
  assert.ok(chipsKpi.some((c) => c.label.includes('Est. total')))
  assert.equal(textoCoberturaDias({ dias_cobertura: 3.5 }), '3,5 d')
  assert.match(textoSyncAuto(null), /pendiente/)
  assert.equal(paradasRutaCompra({ ruta_compra: { paradas: [{ parada_id: 'a' }] } }).length, 1)
  const items = [
    { insumo_id: 1, nombre: 'Café', mejor_proveedor: { proveedor: 'Sur' }, desbloquea: [{ producto: 'Espresso' }] },
    { insumo_id: 2, nombre: 'Leche avena', mejor_proveedor: null, desbloquea: [{ producto: 'Latte' }] },
  ]
  assert.equal(filtrarItemsListaCompra(items, { filtro: 'sin_proveedor' }).length, 1)
  assert.equal(filtrarItemsListaCompra(items, { filtro: 'con_proveedor' }).length, 1)
  assert.equal(filtrarItemsListaCompra(items, { busqueda: 'avena' })[0].insumo_id, 2)
})

test('matriz de precios con grilla estructurada (sin celdas flotantes)', () => {
  const fuente = readFileSync(new URL('../app/gestion/competencia.js', import.meta.url), 'utf8')
  const css = readFileSync(new URL('../app/globals.css', import.meta.url), 'utf8')
  assert.match(fuente, /data-testid="matriz-precios-tabla"/)
  assert.match(fuente, /className="ci-mtx-wrap"/)
  assert.match(fuente, /className="ci-mtx"/)
  assert.match(fuente, /ci-mtx-prod-l1/)
  assert.match(fuente, /ci-mtx-prod-l2/)
  assert.match(fuente, /ci-mtx-cat/)
  assert.match(fuente, /ci-mtx-fadwa/)
  assert.match(fuente, /ci-mtx-empty/)
  assert.match(fuente, /ci-mtx-mediana/)
  assert.match(fuente, /ci-mtx-impacto/)
  assert.doesNotMatch(fuente, /ci-matriz-scroll/)
  assert.doesNotMatch(fuente, /border-spacing/)
  assert.match(css, /\.ci-mtx-wrap/)
  assert.match(css, /table\.ci-mtx/)
  assert.match(css, /border-collapse:\s*collapse/)
  assert.match(css, /tbody tr:nth-child\(even\) td/)
  assert.match(css, /tbody tr:hover td/)
  assert.match(css, /border-bottom:\s*1px solid #ebe6da/)
  assert.match(css, /\.ci-mtx-prod-l2/)
  assert.match(css, /min-width:\s*96px/)
  assert.doesNotMatch(css, /border-spacing:\s*5px/)
})

test('matriz: semáforo solo en Fadwa y competencia neutra', () => {
  const fuente = readFileSync(new URL('../app/gestion/competencia.js', import.meta.url), 'utf8')
  const css = readFileSync(new URL('../app/globals.css', import.meta.url), 'utf8')
  assert.match(fuente, /claseSemaforoFadwa/)
  assert.match(fuente, /ci-mtx-fadwa-ok/)
  assert.match(fuente, /ci-mtx-fadwa-opp/)
  assert.match(fuente, /ci-mtx-fadwa-alerta/)
  assert.match(fuente, /ci-mtx-ref/)
  assert.match(fuente, /Sug\. \{pesos\(f\.precio_sugerido_clp\)\}/)
  assert.match(fuente, /data-testid="leyenda-semaforo-fadwa"/)
  assert.match(fuente, /Fadwa en rango óptimo/)
  assert.match(fuente, /Oportunidad de margen/)
  assert.match(fuente, /Alerta de precio/)
  assert.doesNotMatch(fuente, /Competidor más caro/)
  assert.doesNotMatch(fuente, /Competidor más barato/)
  assert.doesNotMatch(fuente, /claseHeatmapVsFadwa/)
  assert.doesNotMatch(fuente, /ci-hm [gar]/)
  assert.match(css, /\.ci-mtx-ref/)
  assert.match(css, /#faf8f3/)
  assert.match(css, /#8a9591/)
  assert.match(css, /ci-mtx-fadwa-ok/)
  assert.match(css, /#e6f4ee/)
  assert.match(css, /#0f5a44/)
  assert.match(css, /ci-mtx-fadwa-opp/)
  assert.match(css, /#fdf3dc/)
  assert.match(css, /#8a5a00/)
  assert.match(css, /ci-mtx-fadwa-alerta/)
  assert.match(css, /#fce8e6/)
  assert.match(css, /#9b2620/)
  assert.match(css, /\.ci-mtx-sug/)
})

test('UI stock/recetas: Competencia enlaza a Abastecimiento en Bodega', () => {
  const fuente = readFileSync(new URL('../app/gestion/competencia.js', import.meta.url), 'utf8')
  assert.match(fuente, /data-testid="badge-stock"/)
  assert.match(fuente, /BadgeStock/)
  assert.match(fuente, /enlace-abastecimiento-compras/)
  assert.match(fuente, /HREF_ABASTECIMIENTO_BODEGA/)
  assert.match(fuente, /\/bodega\?grupo=compras&pestana=abastecimiento/)
  assert.match(fuente, /aviso-abastecimiento-movido/)
  assert.doesNotMatch(fuente, /PanelAbastecimiento/)
  assert.doesNotMatch(fuente, /\['abastecimiento', 'Abastecimiento'\]/)
  assert.doesNotMatch(fuente, /hojaR === 'abastecimiento'/)
  assert.doesNotMatch(fuente, /RF-\d+|IN-\d+|CA-\d+|ADR-\d+|VT-\d+/)
})

test('UI panel qué comprar vive en Bodega › Compras (Abastecimiento)', () => {
  const fuente = readFileSync(new URL('../app/bodega/panel_abastecimiento.js', import.meta.url), 'utf8')
  assert.match(fuente, /data-testid="panel-abastecimiento"/)
  assert.match(fuente, /data-testid="maestro-detalle-compra"/)
  assert.match(fuente, /data-testid="tabla-lista-compra"/)
  assert.match(fuente, /data-testid="filtros-lista-compra"/)
  assert.match(fuente, /data-testid="vista-checklist-parada"/)
  assert.match(fuente, /data-testid="abrir-ruta-google-maps"/)
  assert.match(fuente, /data-testid="hint-ruta-sin-paradas"/)
  assert.match(fuente, /data-testid="hint-paradas-excluidas"/)
  assert.match(fuente, /Sin dirección registrada · fuera de ruta/)
  assert.match(fuente, /Registra la dirección de al menos un proveedor o tienda para armar la ruta/)
  assert.match(fuente, /data-testid="ingresar-comprados-bodega"/)
  assert.match(fuente, /Checklist por parada/)
  assert.match(fuente, /Abrir ruta en Google Maps/)
  assert.match(fuente, /Qué comprar y mejor proveedor/)
  assert.match(fuente, /Preparar orden/)
  assert.match(fuente, /WhatsApp/)
  assert.match(fuente, /PDF \/ Imprimir/)
  assert.match(fuente, /Borradores/)
  assert.match(fuente, /Buscar en Chillán \(OSM\)/)
  assert.match(fuente, /Registrar proveedor/)
  assert.match(fuente, /Sin proveedor registrado/)
  assert.match(fuente, /DetalleInsumoCompra/)
  assert.match(fuente, /\/radar\/abastecimiento/)
  assert.match(fuente, /preparar-orden/)
  assert.match(fuente, /preparar-ordenes-lote/)
  assert.match(fuente, /conteo-rapido/)
  assert.match(fuente, /donde-comprar/)
  assert.match(fuente, /cantidadCompraParaPayload/)
  assert.match(fuente, /cantidad: cantidadCompraParaPayload\(/)
  assert.doesNotMatch(fuente, /cantidad: Number\(item\.cantidad_sugerida\)/)
  assert.doesNotMatch(fuente, /cantidad: Number\(it\.cantidad_sugerida\)/)
  assert.match(fuente, /logo-fadwa\.png/)
  assert.match(fuente, /documentoListaCompraHtml/)
  assert.match(fuente, /imprimirHtmlAislado/)
  assert.match(fuente, /export function PanelAbastecimiento/)
  assert.match(fuente, /export function VistaAbastecimiento/)
  assert.match(fuente, /paginar\(/)
  assert.match(fuente, /paginacion-lista-compra-insumo/)
  assert.doesNotMatch(fuente, /Abastecimiento · Lista semanal/)
  assert.doesNotMatch(fuente, /actualizar-lista-semanal/)
  assert.doesNotMatch(fuente, /RF-\d+|IN-\d+|CA-\d+|ADR-\d+|VT-\d+/)
  assert.doesNotMatch(fuente, /ci-compra-lista/)
  assert.doesNotMatch(fuente, /Sin proveedor registrado \(grupo\)/)
  assert.doesNotMatch(fuente, /imprimirConClase\('imprime-lista-compra'\)/)
  const css = readFileSync(new URL('../app/globals.css', import.meta.url), 'utf8')
  assert.match(css, /\.ci-abastecimiento/)
  assert.match(css, /\.ci-compra-maestro/)
  assert.match(css, /minmax\(0,\s*1\.35fr\)\s+minmax\(300px,\s*0\.9fr\)/)
  assert.match(css, /\.ci-compra-tabla/)
  assert.match(css, /max-height:\s*440px/)
  assert.match(css, /max-height:\s*620px/)
  assert.match(css, /\.ci-barra-proveedores/)
  assert.match(css, /\.ci-chip-mejor/)
  assert.match(css, /\.ci-lista-acciones/)
  assert.match(css, /documentoListaCompraHtml/)
  assert.match(css, /\.ci-checklist-parada/)
  assert.match(css, /\.ci-parada-btn/)
  assert.match(css, /\.ci-badge-fuera-ruta/)
  assert.match(css, /\.ci-maps-accion/)
  const voucher = readFileSync(new URL('../lib/voucher_imprimible.js', import.meta.url), 'utf8')
  assert.match(voucher, /export function imprimirHtmlAislado/)
  assert.match(voucher, /fadwa-print-frame/)
  assert.equal(typeof imprimirHtmlAislado, 'function')
})

test('documento PDF lista de compra es ejecutivo, aislado y sin spam de proveedor', () => {
  const html = documentoListaCompraHtml({
    items: [
      { insumo_id: 1, nombre: 'Tahini', cantidad_sugerida: 2, unidad: 'g', costo_reposicion_estimado_clp: 4500, precio_parcial: true },
      { insumo_id: 2, nombre: 'Burma', cantidad_sugerida: 4, unidad: 'u', costo_reposicion_estimado_clp: 8000 },
      { insumo_id: 3, nombre: 'Aceite de oliva', cantidad_sugerida: 10, unidad: 'ml' },
      {
        insumo_id: 4, nombre: 'Palta', cantidad_sugerida: 200, unidad: 'g', rubro_compra: 'frescos_vega',
        cantidad_compra_texto: '1 kg', cantidad_compra_base: 1000,
        mejor_precio_unitario_clp: 5.445, costo_reposicion_estimado_clp: 5445,
      },
    ],
    ruta_compra: {
      paradas: [
        {
          parada_id: 'arabe', nombre: 'Proveedor Especialidad Árabe', rubro: 'especialidad_arabe',
          etiqueta_rubro: 'Especialidad árabe', es_proveedor_registrado: false,
          items: [{
            insumo_id: 1, nombre: 'Tahini', cantidad_sugerida: 2, unidad: 'g',
            costo_reposicion_estimado_clp: 4500, precio_parcial: true,
          }],
        },
        {
          parada_id: 'pastel', nombre: 'Pastelería y producción propia', rubro: 'pasteleria_produccion',
          etiqueta_rubro: 'Pastelería y producción propia', es_proveedor_registrado: false,
          items: [{ insumo_id: 2, nombre: 'Burma', cantidad_sugerida: 4, unidad: 'u', costo_reposicion_estimado_clp: 8000 }],
        },
        {
          parada_id: 'super', nombre: 'Cugat', rubro: 'supermercado', etiqueta_rubro: 'Supermercado',
          es_tienda_verificada: true,
          items: [{ insumo_id: 3, nombre: 'Aceite de oliva', cantidad_sugerida: 10, unidad: 'ml' }],
        },
        {
          parada_id: 'vega', nombre: 'Mercado Municipal de Chillán', rubro: 'frescos_vega',
          etiqueta_rubro: 'Frescos / Vega', es_tienda_verificada: true,
          items: [{
            insumo_id: 4, nombre: 'Palta', cantidad_sugerida: 200, unidad: 'g', rubro_compra: 'frescos_vega',
            cantidad_compra_texto: '1 kg', cantidad_compra_base: 1000,
            mejor_precio_unitario_clp: 5.445, costo_reposicion_estimado_clp: 5445,
          }],
        },
      ],
    },
    costo_total_estimado_clp: 17945,
    costo_parcial: true,
  }, { fecha: '28-12-2026' })
  assert.match(html, /<!doctype html>/i)
  assert.match(html, /<title>Lista-de-compra-Fadwa-2026-12-28<\/title>/)
  assert.match(html, /Cafetería Fadwa · Lista de compra/)
  assert.match(html, /RUT 76\.000\.009-7/)
  assert.match(html, /Emitido: 28-12-2026 · \d{2}:\d{2} CLT/)
  assert.match(html, /Emitido el 28-12-2026 \d{2}:\d{2} CLT/)
  assert.match(html, /border-bottom:\s*2px solid #c5a059/)
  assert.match(html, /@page\s*\{\s*size:\s*A4 portrait;\s*margin:\s*10mm 12mm/)
  assert.match(html, /break-inside:\s*avoid/)
  assert.match(html, /page-break-inside:\s*avoid/)
  assert.match(html, /class="check"/)
  assert.match(html, /Insumo \/ Producto/)
  assert.match(html, /Cantidad a pedir/)
  assert.match(html, /Subtotal est\./)
  assert.match(html, /1\. Especialidad árabe/)
  assert.match(html, /2\. Pastelería y producción propia/)
  assert.match(html, /3\. Supermercado · Cugat/)
  assert.match(html, /4\. Frescos \/ Vega · Mercado Municipal/)
  assert.match(html, /\$5\.445/)
  assert.doesNotMatch(html, /\$1\.089/)
  assert.match(html, /Documento operativo interno/)
  assert.match(html, /\* Subtotales con costo de referencia interno cuando no hay cotización de proveedor cargada\./)
  assert.doesNotMatch(html, /Sin proveedor registrado/)
  assert.doesNotMatch(html, /Inteligencia comercial: las recomendaciones/)
  assert.doesNotMatch(html, /Resumen de competencia/)
  assert.doesNotMatch(html, /Dónde estamos y qué hacer esta semana/)
  assert.match(cssDocumentoListaCompra(), /seccion-header/)
})

