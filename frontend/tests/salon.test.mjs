import test from 'node:test'
import assert from 'node:assert/strict'
import {
  cuadroUnion, numerarMesas, mesasUnicas, partesMesasSalon, etiquetaMesa, lugaresLibres, ajustar, limitar, mover, chocan, mesasEnChoque, lugarLibre,
  lugarLibreElemento, cambios, estadoMesa, mensajeSalon, PLANTILLA_OFICINA_14, PLANTILLA_EXPANSION,
  ALTO_ETIQUETA_ZONA, esZona, esPiso, sinChoqueConMesas, colorAmbiente, COLORES_AMBIENTE, PLANTILLAS_ZONA,
  TIPOS_OBJETO, CATALOGO, etiquetaLegible, redimensionar, MEDIDA_OBJETO, quitarElemento, payloadPlano,
  ordenarSalonFadwa, siguientePasoCiclo, mesasLibresDestino, mesasConCuenta, resumenCargaGarzon,
  valorCalorMesa, nivelCalorMesa, fichaSocioRapida, etiquetaOperativo, estadoOperativo, textoConfirmarEliminar,
  compararMesasNatural, claveNumeroMesa,
} from '../lib/salon.js'

const plano = { ancho_cm: 450, alto_cm: 900 }
const mesa = (o = {}) => ({ mesa_id: 'M1', nombre: 'Mesa 1', pos_x: 100, pos_y: 100, ancho_cm: 80, alto_cm: 80, forma: 'cuadrada', rotacion: 0, asientos: 2, activa: true, ...o })

test('alinea a la grilla de 10 cm', () => {
  assert.equal(ajustar(104), 100)
  assert.equal(ajustar(106), 110)
  assert.equal(ajustar(-4), -0)
})

test('una mesa nunca sale del local ni queda con medidas negativas', () => {
  assert.deepEqual(limitar(-30, -5, 80, 80, plano), { x: 0, y: 0 })
  assert.deepEqual(limitar(1000, 2000, 80, 80, plano), { x: 370, y: 820 })
  assert.deepEqual(limitar(10, 10, 600, 80, plano), { x: 0, y: 10 })
})

test('arrastrar mueve en centímetros, alinea y respeta los bordes', () => {
  assert.deepEqual(mover(mesa(), 33, -21, plano), { pos_x: 130, pos_y: 80 })
  assert.deepEqual(mover(mesa(), 900, 900, plano), { pos_x: 370, pos_y: 820 })
  assert.deepEqual(mover(mesa({ pos_x: 0, pos_y: 0 }), -50, -50, plano), { pos_x: 0, pos_y: 0 })
})

test('detecta mesas que se pisan y las que tocan mobiliario duro; zonas y alfombras no chocan', () => {
  assert.equal(chocan(mesa(), mesa({ mesa_id: 'M2', pos_x: 150 })), true)
  assert.equal(chocan(mesa(), mesa({ mesa_id: 'M2', pos_x: 180 })), false)
  const larga = mesa({ ancho_cm: 200, alto_cm: 60, rotacion: 90 })
  assert.equal(chocan(larga, mesa({ mesa_id: 'M2', pos_x: 170, pos_y: 20, ancho_cm: 30, alto_cm: 30 })), true)
  const malas = mesasEnChoque([mesa(), mesa({ mesa_id: 'M2', pos_x: 150 }), mesa({ mesa_id: 'M3', pos_x: 300, pos_y: 500 })], [{ tipo: 'meson', x: 290, y: 480, ancho: 70, alto: 260 }])
  assert.deepEqual([...malas].sort(), ['M1', 'M2', 'M3'])
  // Zonas (espera, patio, etc.) nunca generan choque con mesas.
  assert.equal(mesasEnChoque([mesa({ pos_x: 200, pos_y: 100 })], [{ tipo: 'zona_espera', x: 150, y: 90, ancho: 294, alto: 279 }]).size, 0)
  assert.equal(mesasEnChoque([mesa({ pos_x: 20, pos_y: 10 })], [{ tipo: 'zona', nombre: 'Patio', x: 0, y: 0, ancho: 200, alto: 200 }]).size, 0)
  // Alfombra / kilim y farol: no bloquean.
  assert.equal(mesasEnChoque([mesa({ pos_x: 20, pos_y: 20 })], [{ tipo: 'alfombra', x: 0, y: 0, ancho: 200, alto: 200 }]).size, 0)
  assert.equal(mesasEnChoque([mesa({ pos_x: 20, pos_y: 20 })], [{ tipo: 'alfombra_kilim', x: 0, y: 0, ancho: 200, alto: 200 }]).size, 0)
  assert.equal(mesasEnChoque([mesa({ pos_x: 10, pos_y: 10 })], [{ tipo: 'farol_arabe', x: 0, y: 0, ancho: 40, alto: 40 }]).size, 0)
  assert.ok(sinChoqueConMesas('puerta') && sinChoqueConMesas('puerta_acceso') && sinChoqueConMesas('ventanal') && esPiso('alfombra_kilim'))
  assert.equal(mesasEnChoque([mesa({ activa: false }), mesa({ mesa_id: 'M2' })], []).size, 0)
})

test('una mesa nueva se pone en un lugar libre', () => {
  const l = lugarLibre([mesa({ pos_x: 0, pos_y: 0 })], [], plano)
  assert.equal(chocan({ ...mesa(), ...l }, mesa({ pos_x: 0, pos_y: 0 })), false)
  const lleno = lugarLibre([], [{ tipo: 'meson', x: 0, y: 0, ancho: 450, alto: 900 }], plano)
  assert.ok(lleno.pos_x >= 0 && lleno.pos_y >= 0)
})

test('solo se envía lo que cambió', () => {
  const a = [mesa(), mesa({ mesa_id: 'M2', pos_x: 300 })]
  assert.deepEqual(cambios(a, a), [])
  const b = [mesa({ pos_x: 120 }), a[1]]
  const c = cambios(a, b)
  assert.equal(c.length, 1)
  assert.deepEqual([c[0].mesa_id, c[0].pos_x, c[0].pos_y], ['M1', 120, 100])
  const sin = cambios(a, [mesa({ pos_x: null, pos_y: null }), a[1]])
  assert.equal(sin[0].quitar_posicion, true)
  assert.equal('pos_x' in sin[0], false)
})

test('estados y mensajes', () => {
  assert.equal(estadoMesa(mesa()), 'libre')
  assert.equal(estadoMesa(mesa({ cuenta_id: 'C1' })), 'ocupada')
  assert.equal(estadoMesa(mesa({ activa: false })), 'guardada')
  assert.equal(estadoMesa(mesa({ por_limpiar: true })), 'por_limpiar')
  assert.match(mensajeSalon(403), /pero no cambiarlo/)
  assert.match(mensajeSalon(409, { detail: '«Mesa 1» tiene una cuenta abierta' }), /cuenta abierta/)
  assert.equal(
    mensajeSalon(409, { detail: { codigo: 'transicion_invalida', detalle: 'no se puede unir: las cuentas tienen socios distintos del Club Fadwa; unifica el socio antes de unir' } }),
    'no se puede unir: las cuentas tienen socios distintos del Club Fadwa; unifica el socio antes de unir',
  )
  assert.equal(
    mensajeSalon(409, { detail: { codigo: 'transicion_invalida', detalle: 'no se puede unir: hay un pedido web pendiente de pago; confirma o anula el pago antes de unir las cuentas' } }),
    'no se puede unir: hay un pedido web pendiente de pago; confirma o anula el pago antes de unir las cuentas',
  )
  assert.match(mensajeSalon(409, { detail: { codigo: 'transicion_invalida' } }), /cuenta abierta/)
})

test('estado operativo fino, minutos e insignia Club', async () => {
  const { estadoOperativo, etiquetaOperativo, textoMinutos, insigniaFidelizacion } = await import('../lib/salon.js')
  assert.equal(estadoOperativo(mesa({ estado_operativo: 'en_preparacion', cuenta_id: 'C1' })), 'en_preparacion')
  assert.equal(estadoOperativo(mesa({ por_limpiar: true })), 'por_limpiar')
  assert.equal(etiquetaOperativo('lista_retiro'), 'Lista para retiro')
  assert.equal(etiquetaOperativo('cuenta_pedida'), 'Cuenta pedida')
  assert.equal(etiquetaOperativo('esperando_atencion'), 'Esperando atención')
  assert.equal(textoMinutos(12), '12 min')
  assert.equal(textoMinutos(null), null)
  assert.equal(insigniaFidelizacion(mesa({ fidelizacion: { tipo: 'club' } })), 'Club')
  assert.equal(insigniaFidelizacion(mesa({ fidelizacion: { tipo: 'nuevo' } })), 'Nuevo')
  assert.equal(insigniaFidelizacion(mesa()), null)
})

test('la plantilla real Oficina 14 cabe en 6,20 × 11,40 m y ordena las cinco zonas Fadwa', () => {
  const { ancho_cm, alto_cm, elementos, nombre } = PLANTILLA_OFICINA_14
  assert.equal(nombre, 'Ordenar plano real Fadwa (Oficina 14)')
  assert.deepEqual([ancho_cm, alto_cm], [620, 1140])
  for (const e of elementos) assert.ok(e.x + e.ancho <= ancho_cm && e.y + e.alto <= alto_cm, `${e.nombre} ${e.x}+${e.ancho}/${e.y}+${e.alto}`)
  const el = (n) => elementos.find((e) => e.nombre === n)
  assert.deepEqual([el('Vitrina dulces árabes').ancho, el('Vitrina dulces árabes').alto], [90, 180])
  assert.equal(el('Vitrina dulces árabes').tipo, 'vitrina_dulces')
  assert.deepEqual([el('Mesón tipo L').ancho, el('Mesón tipo L').alto], [106, 280])
  assert.equal(el('Mesón tipo L').tipo, 'meson_l')
  assert.equal(el('Mesón tipo L').color, 'menta')
  assert.equal(el('Estación café turco').tipo, 'estacion_cafe_turco')
  assert.equal(el('Vajillero cultural').tipo, 'vajillero_cultural')
  assert.deepEqual([el('Vajillero cultural').ancho, el('Vajillero cultural').alto], [45, 140])
  assert.deepEqual([el('Mesón').ancho, el('Mesón').alto], [70, 260])
  assert.deepEqual([el('Caja').ancho, el('Caja').alto], [60, 100])
  assert.deepEqual([el('Horno eléctrico').ancho, el('Horno eléctrico').alto], [55, 85])
  assert.deepEqual([el('Rincón cultural y espera').ancho, el('Rincón cultural y espera').alto], [290, 280])
  assert.ok(esZona(el('Salón · Área de atención').tipo) && el('Salón · Área de atención').color === 'crema')
  assert.ok(esZona(el('Barra Fadwa').tipo) && el('Barra Fadwa').color === 'menta')
  assert.ok(esZona(el('Barista y cocina').tipo))
  assert.ok(esZona(el('Trastienda y personal').tipo))
  assert.equal(el('Acceso desde el interior').tipo, 'puerta_acceso')
  assert.equal(el('Acceso desde estacionamiento').tipo, 'puerta_acceso')
  assert.equal(el('Alfombra kilim').tipo, 'alfombra_kilim')
  assert.equal(el('Mesa baja árabe').tipo, 'mesa_baja_arabe')
  assert.equal(el('Banca con cojines kilim').tipo, 'banca_kilim')
  assert.equal(el('Baño personal').tipo, 'bano_personal')
  assert.ok(elementos.some((e) => e.tipo === 'farol_arabe'))
  assert.ok(elementos.some((e) => e.tipo === 'olivo_terracota'))
  assert.ok(COLORES_AMBIENTE.some((c) => c.id === 'menta'))
  assert.ok(COLORES_AMBIENTE.every((c) => colorAmbiente(c.id).id === c.id))
  const nombresZona = PLANTILLAS_ZONA.map((z) => z.nombre)
  for (const n of ['Rincón cultural y espera', 'Salón · Área de atención', 'Barra Fadwa', 'Patio', 'Terraza']) {
    assert.ok(nombresZona.includes(n), n)
  }
  const tipos = Object.fromEntries(TIPOS_OBJETO)
  for (const t of ['meson_l', 'vitrina_dulces', 'estacion_cafe_turco', 'vajillero_cultural', 'alfombra_kilim', 'banca_kilim', 'mesa_baja_arabe', 'farol_arabe', 'olivo_terracota', 'samovar_te', 'puerta_acceso', 'muro']) {
    assert.ok(tipos[t], t)
  }
})

test('la proyección de expansión Of. 13+14 cabe y trae patio con toldos/quitasoles', () => {
  const { ancho_cm, alto_cm, elementos, nombre } = PLANTILLA_EXPANSION
  assert.equal(nombre, 'Proyección expansión (Of. 13 + 14 / Patio)')
  assert.deepEqual([ancho_cm, alto_cm], [1322, 769])
  for (const e of elementos) assert.ok(e.x + e.ancho <= ancho_cm && e.y + e.alto <= alto_cm, e.nombre)
  assert.ok(elementos.some((e) => e.nombre === 'Patio / terraza'))
  assert.ok(elementos.filter((e) => e.tipo === 'toldo').length >= 2)
  assert.ok(elementos.filter((e) => e.tipo === 'quitasol').length >= 2)
  const rincon = elementos.find((e) => e.nombre === 'Rincón cultural y espera')
  const of13 = elementos.find((e) => e.nombre === 'Salón · Oficina 13')
  assert.equal(chocan(
    { x: rincon.x, y: rincon.y, ancho: rincon.ancho, alto: rincon.alto },
    { x: of13.x, y: of13.y, ancho: of13.ancho, alto: of13.alto },
  ), false)
})

test('un ambiente nuevo encuentra lugar; zonas y alfombras no chocan con mesas', () => {
  const zona = { tipo: 'zona', nombre: 'Patio', x: 0, y: 0, ancho: 200, alto: 200, color: 'salvia' }
  const pos = lugarLibreElemento([zona], plano, 120, 120, { comoZona: true })
  assert.ok(pos.x >= 0 && pos.y >= 0)
  assert.equal(mesasEnChoque([mesa({ pos_x: 20, pos_y: 10 })], [zona]).size, 0)
  assert.equal(mesasEnChoque([mesa({ pos_x: 20, pos_y: ALTO_ETIQUETA_ZONA })], [zona]).size, 0)
  assert.equal(mesasEnChoque([mesa({ pos_x: 10, pos_y: 10 })], [{ tipo: 'alfombra', x: 0, y: 0, ancho: 300, alto: 300 }]).size, 0)
})

test('la mesa unida cubre a todas las elegidas y avisa si no cabe', () => {
  const u = cuadroUnion([mesa({ pos_x: 0, pos_y: 600 }), mesa({ mesa_id: 'M2', pos_x: 100, pos_y: 600 })])
  assert.deepEqual([u.x, u.y, u.ancho, u.alto, u.cabe], [0, 600, 180, 80, true])
  assert.equal(cuadroUnion([mesa({ pos_x: 0, pos_y: 0 }), mesa({ mesa_id: 'M2', pos_x: 400, pos_y: 0 })]).cabe, false)
  assert.equal(cuadroUnion([]), null)
})

test('numerar deja «Mesa 1…n» en orden de lectura y no toca las guardadas ni las unidas', () => {
  const ms = [mesa({ mesa_id: 'A', nombre: 'x', pos_x: 300, pos_y: 100 }), mesa({ mesa_id: 'B', nombre: 'y', pos_x: 100, pos_y: 110 }), mesa({ mesa_id: 'C', nombre: 'z', pos_x: 100, pos_y: 300 }),
    mesa({ mesa_id: 'D', nombre: 'guardada', activa: false }), mesa({ mesa_id: 'E', nombre: 'Mesa 1 + 2', fusion_de: ['A', 'B'] })]
  const r = Object.fromEntries(numerarMesas(ms).map((m) => [m.mesa_id, m.nombre]))
  assert.deepEqual([r.B, r.A, r.C, r.D, r.E], ['Mesa 1', 'Mesa 2', 'Mesa 3', 'guardada', 'Mesa 1 + 2'])
})

test('numerar no deja nombres repetidos en mesas fuera del plano', () => {
  const ms = [
    mesa({ mesa_id: 'M1', nombre: 'Mesa 1', pos_x: 80, pos_y: 80 }),
    mesa({ mesa_id: 'M2', nombre: 'Mesa 2', pos_x: 180, pos_y: 80 }),
    mesa({ mesa_id: 'M11', nombre: 'Mesa 1', activa: false, pos_x: null, pos_y: null }),
    mesa({ mesa_id: 'M12', nombre: 'Mesa 2', pos_x: null, pos_y: null }),
  ]
  const r = Object.fromEntries(numerarMesas(ms).map((m) => [m.mesa_id, m.nombre]))
  assert.equal(r.M1, 'Mesa 1')
  assert.equal(r.M2, 'Mesa 2')
  assert.notEqual(r.M11, 'Mesa 1')
  assert.notEqual(r.M12, 'Mesa 2')
  assert.equal(new Set(Object.values(r).map((n) => n.toLowerCase())).size, 4)
})

test('mesasUnicas deja una fila por id y partesMesasSalon separa guardadas', () => {
  const unicas = mesasUnicas([
    mesa({ mesa_id: 'M1' }),
    mesa({ mesa_id: 'M1', nombre: 'otra' }),
    mesa({ mesa_id: 'M2', pos_x: null, pos_y: null }),
  ])
  assert.deepEqual(unicas.map((m) => m.mesa_id), ['M1', 'M2'])
  const partes = partesMesasSalon([
    mesa({ mesa_id: 'M1' }),
    mesa({ mesa_id: 'M7', nombre: 'Mesa 7', pos_x: null, pos_y: null }),
    mesa({ mesa_id: 'M17', nombre: 'Mesa 17', activa: false, pos_x: null, pos_y: null }),
  ])
  assert.deepEqual(partes.sinUbicar.map((m) => m.mesa_id), ['M7'])
  assert.deepEqual(partes.guardadas.map((m) => m.mesa_id), ['M17'])
  assert.equal(etiquetaMesa(partes.guardadas[0]), 'Mesa 17 · guardada')
})

test('varias mesas nuevas no se pisan entre sí', () => {
  const l = lugaresLibres(5, [], [], plano)
  assert.equal(l.length, 5)
  for (let i = 0; i < 5; i++) for (let j = i + 1; j < 5; j++) assert.equal(chocan({ ...mesa(), ...l[i] }, { ...mesa(), ...l[j] }), false)
})

test('etiquetas de objetos angostos no se cortan a mitad de palabra', () => {
  const refri = etiquetaLegible('Refrigerador', 90, 100)
  assert.ok(refri.lineas.every((l) => !l.match(/^[a-z]/))) // no empieza a mitad
  assert.equal(refri.texto, 'Refrigerador')
  const cafe = etiquetaLegible('Cafetera espresso', 50, 100)
  assert.ok(cafe.fs <= 17 && cafe.lineas.length >= 1)
  assert.ok(cafe.lineas.join(' ').length <= 'Cafetera espresso'.length)
  const estante = etiquetaLegible('Estante', 45, 140)
  assert.ok(estante.rotar || estante.lineas[0].length <= 10)
  const lava = etiquetaLegible('Lavafondos', 60, 50)
  assert.ok(!lava.lineas.some((l) => l.startsWith('avafond')))
  assert.ok(lava.texto.includes('Lavafondos'))
})

test('redimensionar alinea a 10 cm y respeta el local sin mover el origen', () => {
  const m = redimensionar(mesa({ pos_x: 100, pos_y: 100 }), 33, 27, plano, { esMesa: true })
  assert.deepEqual([m.ancho_cm, m.alto_cm], [110, 110])
  assert.equal('pos_x' in m, false)
  const e = redimensionar({ x: 10, y: 10, ancho: 80, alto: 80 }, 900, 900, plano, { esMesa: false })
  assert.equal(e.ancho, plano.ancho_cm - 10)
  assert.equal(e.alto, plano.alto_cm - 10)
  assert.equal(e.ancho % 10, 0)
})

test('el catálogo incluye Tradición y cultura junto a Mesas, Espacios, Operación y Arquitectura', () => {
  const ids = CATALOGO.map((c) => c.id)
  assert.deepEqual(ids, ['mesas', 'espacios', 'tradicion', 'operacion', 'arquitectura'])
  assert.ok(CATALOGO[0].items.every((i) => i.clase === 'mesa' && i.asientos >= 2))
  assert.ok(CATALOGO[1].items.every((i) => i.clase === 'zona'))
  const tradicion = CATALOGO.find((c) => c.id === 'tradicion')
  assert.equal(tradicion.nombre, 'Tradición y cultura')
  for (const t of ['estacion_cafe_turco', 'vitrina_dulces', 'vajillero_cultural', 'alfombra_kilim', 'banca_kilim', 'mesa_baja_arabe', 'rincon_cultural', 'farol_arabe', 'olivo_terracota', 'samovar_te']) {
    assert.ok(MEDIDA_OBJETO[t], t)
    assert.ok(tradicion.items.some((i) => i.tipo === t), t)
  }
  for (const t of ['meson_l', 'meson_barra', 'caja', 'cafetera', 'horno', 'refrigerador', 'lavafondo', 'estante_l', 'bano_personal']) {
    assert.ok(CATALOGO.find((c) => c.id === 'operacion').items.some((i) => i.tipo === t), t)
  }
  for (const t of ['puerta_acceso', 'ventanal', 'muro', 'toldo', 'quitasol', 'jardinera']) {
    assert.ok(CATALOGO.find((c) => c.id === 'arquitectura').items.some((i) => i.tipo === t), t)
  }
})

test('la plantilla base no marca choques falsos; kilim y faroles no bloquean mesas del salón', () => {
  assert.equal(mesasEnChoque([], PLANTILLA_OFICINA_14.elementos).size, 0)
  const enSalon = mesa({ mesa_id: 'M1', pos_x: 30, pos_y: 90, ancho_cm: 80, alto_cm: 80 })
  const enSalon2 = mesa({ mesa_id: 'M2', pos_x: 140, pos_y: 90, ancho_cm: 80, alto_cm: 80 })
  const enSalon3 = mesa({ mesa_id: 'M3', pos_x: 30, pos_y: 260, ancho_cm: 80, alto_cm: 80 })
  assert.equal(mesasEnChoque([enSalon, enSalon2, enSalon3], PLANTILLA_OFICINA_14.elementos).size, 0)
  // Kilim bajo mesa baja: la alfombra no genera choque; la mesa baja sí es mobiliario duro.
  assert.equal(mesasEnChoque([mesa({ pos_x: 350, pos_y: 90 })], [{ tipo: 'alfombra_kilim', x: 340, y: 80, ancho: 200, alto: 160 }]).size, 0)
})

test('compararMesasNatural ordena Mesa 1, 2, 10, 22 y deja personalizadas al final', () => {
  const desorden = [
    { mesa_id: 'M22', nombre: 'Mesa 22' },
    { mesa_id: 'TX', nombre: 'Terraza VIP' },
    { mesa_id: 'M10', nombre: 'Mesa 10' },
    { mesa_id: 'M1', nombre: 'Mesa 1' },
    { mesa_id: 'BAR', nombre: 'Barra' },
    { mesa_id: 'M2', nombre: 'Mesa 2' },
  ]
  assert.deepEqual(
    [...desorden].sort(compararMesasNatural).map((m) => m.nombre),
    ['Mesa 1', 'Mesa 2', 'Mesa 10', 'Mesa 22', 'Barra', 'Terraza VIP'],
  )
  assert.equal(claveNumeroMesa({ mesa_id: 'M10', nombre: 'Mesa 10' }), 10)
  assert.equal(claveNumeroMesa({ mesa_id: 'M7', nombre: 'Sin número propio' }), 7)
  assert.equal(claveNumeroMesa({ mesa_id: 'BAR', nombre: 'Barra' }), null)
})

test('ordenar salón Fadwa ubica mesas reales sin colisiones y conserva id/nombre', () => {
  const originales = [
    mesa({ mesa_id: 'M7', nombre: 'Ventanal 2', pos_x: 10, pos_y: 10 }),
    mesa({ mesa_id: 'M3', nombre: 'Esquina', pos_x: null, pos_y: null }),
    mesa({ mesa_id: 'MX', nombre: 'Guardada', activa: false, pos_x: null, pos_y: null }),
    mesa({ mesa_id: 'MF', nombre: 'Fusionada', activa: false, fusionada_en: 'M9', pos_x: null, pos_y: null }),
  ]
  const r = ordenarSalonFadwa(originales, PLANTILLA_OFICINA_14)
  assert.deepEqual([r.medidas.ancho_cm, r.medidas.alto_cm], [620, 1140])
  assert.equal(r.elementos.length, PLANTILLA_OFICINA_14.elementos.length)
  const porId = Object.fromEntries(r.mesas.map((m) => [m.mesa_id, m]))
  assert.equal(porId.M7.nombre, 'Ventanal 2')
  assert.equal(porId.M3.nombre, 'Esquina')
  assert.ok(porId.M7.pos_x !== null && porId.M3.pos_x !== null)
  assert.equal(porId.MX.activa, false)
  assert.equal(porId.MF.fusionada_en, 'M9')
  assert.equal(mesasEnChoque(r.mesas, r.elementos).size, 0)
  // Doce mesas activas caben sin choque en los huecos del salón.
  const muchas = Array.from({ length: 12 }, (_, i) => mesa({ mesa_id: `T${i}`, nombre: `T ${i}`, pos_x: null, pos_y: null }))
  const r2 = ordenarSalonFadwa(muchas, PLANTILLA_OFICINA_14)
  assert.equal(mesasEnChoque(r2.mesas, r2.elementos).size, 0)
  assert.ok(r2.mesas.every((m) => m.pos_x !== null && m.pos_y !== null))
})

test('ciclo agregar → seleccionar → borrar objeto: desaparece del plano y del payload de guardado', () => {
  const base = PLANTILLA_OFICINA_14.elementos.map((e) => ({ ...e }))
  const nuevo = { tipo: 'olivo_terracota', nombre: 'Olivo nuevo', x: 40, y: 40, ancho: 45, alto: 45, rotacion: 0, color: 'menta' }
  const conNuevo = [...base, nuevo]
  const idx = conNuevo.length - 1
  assert.equal(conNuevo[idx].nombre, 'Olivo nuevo')
  const trasBorrar = quitarElemento(conNuevo, idx)
  assert.equal(trasBorrar.length, base.length)
  assert.equal(trasBorrar.some((e) => e.nombre === 'Olivo nuevo'), false)
  const payload = payloadPlano({ ancho_cm: 620, alto_cm: 1140 }, trasBorrar)
  assert.equal(payload.elementos.some((e) => e.nombre === 'Olivo nuevo'), false)
  assert.equal(payload.elementos.length, base.length)
  const zonaIdx = trasBorrar.findIndex((e) => e.nombre === 'Rincón cultural y espera')
  assert.ok(zonaIdx >= 0)
  const sinZona = quitarElemento(trasBorrar, zonaIdx)
  assert.equal(sinZona.some((e) => e.nombre === 'Rincón cultural y espera'), false)
  assert.equal(quitarElemento(sinZona, -1).length, sinZona.length)
  assert.equal(quitarElemento(sinZona, 999).length, sinZona.length)
})

test('el ciclo de mesa avanza un paso y deja cobro y apertura en caja', () => {
  assert.equal(siguientePasoCiclo('libre').tipo, 'abrir_caja')
  assert.deepEqual(siguientePasoCiclo('esperando_atencion'), { tipo: 'estado', estado: 'en_preparacion', etiqueta: 'Pasar a preparación' })
  assert.equal(siguientePasoCiclo('en_preparacion').estado, 'lista_retiro')
  assert.equal(siguientePasoCiclo('lista_retiro').estado, 'servida')
  assert.equal(siguientePasoCiclo('servida').tipo, 'cuenta_pedida')
  assert.equal(siguientePasoCiclo('cuenta_pedida').tipo, 'caja')
  assert.deepEqual(siguientePasoCiclo('por_limpiar'), { tipo: 'estado', estado: 'libre', etiqueta: 'Marcar limpia' })
  assert.equal(estadoOperativo(mesa({ estado_operativo: 'cuenta_pedida', cuenta_id: 'C1' })), 'cuenta_pedida')
})

test('traslado y unión miran mesas libres y mesas con cuenta', () => {
  const ms = [
    mesa({ mesa_id: 'A', cuenta_id: 'C1', estado_operativo: 'servida' }),
    mesa({ mesa_id: 'B', pos_x: 220 }),
    mesa({ mesa_id: 'C', pos_x: 320, cuenta_id: 'C2', estado_operativo: 'esperando_atencion' }),
    mesa({ mesa_id: 'D', activa: false, pos_x: null }),
  ]
  assert.deepEqual(mesasLibresDestino(ms, 'A').map((m) => m.mesa_id), ['B'])
  assert.deepEqual(mesasConCuenta(ms).map((m) => m.mesa_id), ['A', 'C'])
})

test('el filtro de garzón resume mesas, comensales y alertas', () => {
  const ms = [
    mesa({ mesa_id: 'A', cuenta_id: 'C1', atendido_por: 'u1', comensales: 2, alerta_sla: 'cocina' }),
    mesa({ mesa_id: 'B', cuenta_id: 'C2', atendido_por: 'u2', comensales: 3 }),
    mesa({ mesa_id: 'C', atendido_por: 'u1', alerta_permanencia: 'ambar' }),
  ]
  assert.deepEqual(resumenCargaGarzon(ms, 'u1'), { mesas_abiertas: 1, comensales: 2, alertas: 2 })
  assert.equal(resumenCargaGarzon(ms, '').mesas_abiertas, 2)
})

test('el calor usa ranking si existe y proxies en vivo si falta histórico', () => {
  const viva = mesa({ cuenta_id: 'C1', minutos_abierta: 50, saldo_clp: 12000 })
  assert.equal(valorCalorMesa(viva, 'calor_permanencia'), 50)
  assert.equal(valorCalorMesa(viva, 'calor_permanencia', { M1: { permanencia_media_min: 33 } }), 33)
  assert.equal(valorCalorMesa(viva, 'calor_rotacion'), 1)
  assert.equal(valorCalorMesa(viva, 'calor_rotacion', { M1: { visitas: 8 } }), 8)
  assert.equal(valorCalorMesa(viva, 'calor_revpash', { M1: { revpash_clp: 4500 } }), 4500)
  assert.ok(valorCalorMesa(viva, 'calor_revpash') > 0)
  assert.equal(nivelCalorMesa(0, 10), 0)
  assert.equal(nivelCalorMesa(9, 10), 5)
})

test('la ficha rápida del Club unifica saldo, vencimiento, visitas y favoritos', () => {
  const f = fichaSocioRapida({
    nombre: 'Ana',
    visitas_totales: 12,
    gasto_historico_clp: 84000,
    notas_preferencias: 'sin azúcar',
    favoritos: [{ nombre: 'Té moruno' }, 'Baklava'],
    club: { socio_id: 'S1', nivel: 'plata', saldo_puntos: 210, puntos_por_vencer_30d: 40 },
  })
  assert.equal(f.nivel, 'plata')
  assert.equal(f.saldo_puntos, 210)
  assert.equal(f.puntos_por_vencer_30d, 40)
  assert.equal(f.visitas, 12)
  assert.equal(f.gasto_historico_clp, 84000)
  assert.deepEqual(f.favoritos, ['Té moruno', 'Baklava'])
  assert.equal(f.preferencias, 'sin azúcar')
})

test('textoConfirmarEliminar nombra la mesa, avisa que es definitivo y qué hacer si tiene historial', () => {
  const uno = textoConfirmarEliminar([{ nombre: 'Mesa 7' }])
  assert.match(uno, /^¿Eliminar «Mesa 7»\?/)
  assert.match(uno, /definitivo/)
  assert.match(uno, /cuenta abierta o historial no se eliminará nada/)
  const varias = textoConfirmarEliminar([{ nombre: 'Mesa 7' }, { nombre: 'Mesa 8' }, { nombre: 'Mesa 9' }])
  assert.match(varias, /^¿Eliminar 3 mesas \(«Mesa 7», «Mesa 8», «Mesa 9»\)\?/)
  const muchas = textoConfirmarEliminar(Array.from({ length: 8 }, (_, i) => ({ nombre: `M${i}` })))
  assert.match(muchas, /8 mesas \(.*…\)/)
})

test('mensajeSalon conserva el detalle del 409 del borrado (cuenta abierta o historial)', () => {
  assert.equal(mensajeSalon(409, { detail: 'No se eliminó nada. Mesa 7: tiene una cuenta abierta: ciérrala o trasládala primero.' }),
    'No se eliminó nada. Mesa 7: tiene una cuenta abierta: ciérrala o trasládala primero.')
})

test('vista estudio del salón: inspector con 3 pestañas y layout de viewport', async () => {
  const { readFileSync } = await import('node:fs')
  const { fileURLToPath } = await import('node:url')
  const { dirname, join } = await import('node:path')
  const raiz = join(dirname(fileURLToPath(import.meta.url)), '..')
  const pagina = readFileSync(join(raiz, 'app/salon/page.js'), 'utf8')
  const estilos = readFileSync(join(raiz, 'app/globals.css'), 'utf8')
  const galeria = readFileSync(join(raiz, 'app/salon/galeria.js'), 'utf8')
  assert.match(pagina, /pagina-salon/)
  assert.match(pagina, /data-testid="salon-inspector"/)
  assert.match(pagina, /data-testid="pestana-mobiliario"/)
  assert.match(pagina, /data-testid="pestana-mesas"/)
  assert.match(pagina, /data-testid="pestana-local"/)
  assert.match(pagina, /filtroMobiliario/)
  assert.match(pagina, /Arrastrar ambientes y objetos/)
  assert.match(pagina, /Ordenar salón Fadwa/)
  assert.match(pagina, /Cargar plano Oficina 14/)
  assert.match(pagina, /Proyección expansión/)
  assert.match(pagina, /Mesas sin ubicar/)
  assert.doesNotMatch(pagina, /RF-\d+|IN-\d+|CA-\d+|ADR-\d+|SDD-\d+/)
  assert.match(estilos, /body:has\(\.pagina-salon\)\s*\{[^}]*height:\s*100dvh/)
  assert.match(estilos, /\.salon-inspector-cuerpo/)
  assert.match(estilos, /\.salon-inspector-cuerpo[\s\S]*?overflow-y:\s*auto/)
  assert.match(galeria, /categorias/)
  assert.match(galeria, /compacto/)
  assert.match(galeria, /ocultarTitulos/)
})


test('agregar: una mesa pendiente que se suma al plano reemplaza a la existente y nunca se duplica', async () => {
  const { conMesa, textoAgregado } = await import('../lib/salon.js')
  const lista = [{ mesa_id: 'M1', nombre: 'Mesa 1', activa: true }, { mesa_id: 'M2', nombre: 'Mesa 2', activa: false }]
  const sumada = conMesa(lista, { mesa_id: 'M2', nombre: 'Mesa 2', activa: true, pos_x: 10 })
  assert.equal(sumada.length, 2)
  assert.equal(sumada[1].activa, true)
  assert.equal(conMesa(lista, { mesa_id: 'M3', nombre: 'Mesa 3' }).length, 3)
  assert.equal(conMesa(null, { mesa_id: 'M1' }).length, 1)
})

test('agregar: el aviso dice qué mesas sumó y cuáles tuvo que crear', async () => {
  const { textoAgregado } = await import('../lib/salon.js')
  assert.match(textoAgregado({ nombre: 'Mesa 2', origen: 'pendiente' }), /Sumé al salón «Mesa 2» \(ya existía\)/)
  assert.match(textoAgregado({ nombre: 'Mesa 9', origen: 'nueva' }), /Creé «Mesa 9» \(no quedaban pendientes\)/)
  const mixto = textoAgregado([{ nombre: 'Mesa 4', origen: 'pendiente' }, { nombre: 'Mesa 5', origen: 'nueva' }], 'Guarda.')
  assert.match(mixto, /Sumé al salón «Mesa 4» \(ya existía\) y creé «Mesa 5»/)
  assert.match(mixto, /Guarda\.$/)
})
