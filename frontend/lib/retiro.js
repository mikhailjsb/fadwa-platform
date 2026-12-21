// Retiro de pedidos hechos por internet: el cliente muestra un código de 5 caracteres (o su QR) y el mostrador lo busca.
// La plataforma valida igual; esto solo evita enviar texto que no puede ser un código y da el mensaje a la persona.

const FORMA = /^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{5}$/

/** Lo que escribe una persona o lee un lector USB (que actúa como teclado): mayúsculas, sin espacios ni guiones ni prefijo. null si no es un código. */
export function limpiarCodigoRetiro(texto) {
  if (typeof texto !== 'string') return null
  let t = texto.toUpperCase().replace(/[\s\-_.]/g, '')
  if (t.startsWith('FADWA:')) t = t.slice(6)
  else if (t.startsWith('FADWA')) t = t.slice(5)
  return FORMA.test(t) ? t : null
}

export function mensajeRetiro(estado) {
  if (estado === 404) return 'No hay un pedido con ese código en este local. Revisa el código o pide el QR de nuevo.'
  if (estado === 422) return 'Ese texto no es un código de retiro: tiene 5 letras o números (sin I, L, O, 0 ni 1).'
  if (estado === 403) return 'Tu rol no puede buscar pedidos.'
  return 'No se pudo buscar el pedido. Intenta de nuevo.'
}

const ESTADOS = { en_preparacion: 'en preparación', listo: 'listo para entregar', entregado: 'entregado', cancelado: 'cancelado' }

/** Una línea para el aviso de la caja: «Pedido K7QM2 · Ana · listo para entregar · por cobrar $4.400». */
export function resumenPedidoWeb(p, formatoPesos = (n) => `$${n}`) {
  if (!p) return ''
  const nombre = String(p.nombre || '').replace(/^Pedido web\s*/i, '').trim()
  const cobro = p.por_cobrar_clp > 0 ? `por cobrar ${formatoPesos(p.por_cobrar_clp)}` : 'pagado'
  return [`Pedido ${p.codigo}`, nombre, ESTADOS[p.estado] || p.estado, cobro].filter(Boolean).join(' · ')
}
