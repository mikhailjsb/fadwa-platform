import test from 'node:test'
import assert from 'node:assert/strict'
import {
  cuadroUnion, numerarMesas, lugaresLibres, ajustar, limitar, mover, chocan, mesasEnChoque, lugarLibre,
  lugarLibreElemento, cambios, estadoMesa, mensajeSalon, PLANTILLA_OFICINA_14, ALTO_ETIQUETA_ZONA,
  esZona, esPiso, sinChoqueConMesas, colorAmbiente, COLORES_AMBIENTE, PLANTILLAS_ZONA, TIPOS_OBJETO,
  CATALOGO, etiquetaLegible, redimensionar, MEDIDA_OBJETO, quitarElemento, payloadPlano,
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
  // Alfombra / kilim es piso: no bloquea.
  assert.equal(mesasEnChoque([mesa({ pos_x: 20, pos_y: 20 })], [{ tipo: 'alfombra', x: 0, y: 0, ancho: 200, alto: 200 }]).size, 0)
  assert.ok(sinChoqueConMesas('puerta') && sinChoqueConMesas('ventanal') && esPiso('alfombra'))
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
  assert.match(mensajeSalon(403), /pero no cambiarlo/)
  assert.match(mensajeSalon(409, { detail: '«Mesa 1» tiene una cuenta abierta' }), /cuenta abierta/)
})

test('la plantilla de la Oficina 14 cabe en el local y usa las medidas rotuladas del plano', () => {
  const { ancho_cm, alto_cm, elementos } = PLANTILLA_OFICINA_14
  assert.deepEqual([ancho_cm, alto_cm], [450, 980])
  for (const e of elementos) assert.ok(e.x + e.ancho <= ancho_cm && e.y + e.alto <= alto_cm, `${e.nombre} ${e.x}+${e.ancho}/${e.y}+${e.alto}`)
  const el = (n) => elementos.find((e) => e.nombre === n)
  assert.deepEqual([el('Vitrina curva').ancho, el('Vitrina curva').alto], [100, 160])
  assert.equal(el('Vitrina curva').tipo, 'vitrina_curva')
  assert.deepEqual([el('Mesón').ancho, el('Mesón').alto], [90, 280])
  assert.equal(el('Estación café turco').tipo, 'cafe_turco')
  assert.equal(el('Vajillero').tipo, 'vajillero')
  assert.equal(el('Cafetera espresso').tipo, 'cafetera')
  assert.ok(elementos.filter((e) => e.tipo === 'atril').length >= 2)
  assert.deepEqual([el('Horno eléctrico').ancho, el('Horno eléctrico').alto], [55, 85])
  assert.deepEqual([el('Área de espera').ancho, el('Área de espera').alto], [294, 269])
  assert.ok(esZona(el('Entrada / Esquina').tipo) && el('Entrada / Esquina').color === 'menta')
  assert.ok(esZona(el('Interior').tipo) && el('Interior').color === 'crema')
  assert.ok(esZona(el('Zona cultural / taller').tipo))
  assert.ok(esZona(el('Zona frío').tipo) && esZona(el('Zona caliente').tipo))
  assert.equal(el('Acceso esquina').tipo, 'puerta')
  assert.ok(COLORES_AMBIENTE.some((c) => c.id === 'menta'))
  assert.ok(COLORES_AMBIENTE.every((c) => colorAmbiente(c.id).id === c.id))
  const nombresZona = PLANTILLAS_ZONA.map((z) => z.nombre)
  for (const n of ['Entrada / Esquina', 'Interior', 'Zona cultural / taller', 'Patio', 'Terraza']) {
    assert.ok(nombresZona.includes(n), n)
  }
  const tipos = Object.fromEntries(TIPOS_OBJETO)
  for (const t of ['meson', 'vitrina_curva', 'cafe_turco', 'vajillero', 'atril', 'alfombra', 'sofa', 'sillon', 'quitasol', 'ventanal', 'carro_cafe']) {
    assert.ok(tipos[t], t)
  }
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

test('el catálogo tiene las cuatro categorías y medidas para cada objeto nuevo', () => {
  const ids = CATALOGO.map((c) => c.id)
  assert.deepEqual(ids, ['mesas', 'espacios', 'operacion', 'decoracion'])
  assert.ok(CATALOGO[0].items.every((i) => i.clase === 'mesa' && i.asientos >= 2))
  assert.ok(CATALOGO[1].items.every((i) => i.clase === 'zona'))
  for (const t of ['alfombra', 'sofa', 'sillon', 'quitasol', 'ventanal', 'carro_cafe', 'planta', 'puerta']) {
    assert.ok(MEDIDA_OBJETO[t], t)
    assert.ok(CATALOGO.some((c) => c.items.some((i) => i.tipo === t)), t)
  }
})

test('la plantilla base no marca choques falsos entre mesas (no hay mesas) ni zona vs piso', () => {
  assert.equal(mesasEnChoque([], PLANTILLA_OFICINA_14.elementos).size, 0)
  const enEspera = mesa({ mesa_id: 'M1', pos_x: 180, pos_y: 80, ancho_cm: 80, alto_cm: 80 })
  const enEspera2 = mesa({ mesa_id: 'M2', pos_x: 280, pos_y: 80, ancho_cm: 80, alto_cm: 80 })
  const enEspera3 = mesa({ mesa_id: 'M3', pos_x: 180, pos_y: 180, ancho_cm: 80, alto_cm: 80 })
  assert.equal(mesasEnChoque([enEspera, enEspera2, enEspera3], PLANTILLA_OFICINA_14.elementos).size, 0)
})

test('ciclo agregar → seleccionar → borrar objeto: desaparece del plano y del payload de guardado', () => {
  const base = PLANTILLA_OFICINA_14.elementos.map((e) => ({ ...e }))
  const nuevo = { tipo: 'planta', nombre: 'Planta nueva', x: 40, y: 40, ancho: 40, alto: 40, rotacion: 0, color: 'menta' }
  const conNuevo = [...base, nuevo]
  const idx = conNuevo.length - 1
  assert.equal(conNuevo[idx].nombre, 'Planta nueva')
  const trasBorrar = quitarElemento(conNuevo, idx)
  assert.equal(trasBorrar.length, base.length)
  assert.equal(trasBorrar.some((e) => e.nombre === 'Planta nueva'), false)
  const payload = payloadPlano({ ancho_cm: 450, alto_cm: 980 }, trasBorrar)
  assert.equal(payload.elementos.some((e) => e.nombre === 'Planta nueva'), false)
  assert.equal(payload.elementos.length, base.length)
  // Borrar zona del medio no deja huecos raros y el payload sigue coherente.
  const zonaIdx = trasBorrar.findIndex((e) => e.nombre === 'Área de espera')
  assert.ok(zonaIdx >= 0)
  const sinZona = quitarElemento(trasBorrar, zonaIdx)
  assert.equal(sinZona.some((e) => e.nombre === 'Área de espera'), false)
  assert.equal(quitarElemento(sinZona, -1).length, sinZona.length)
  assert.equal(quitarElemento(sinZona, 999).length, sinZona.length)
})
