// Portal público «Mis puntos» Club Fadwa.
const raiz = document.getElementById('app');
const fmt = new Intl.NumberFormat('es-CL');
const NIVELES = { bronce: 'Bronce', plata: 'Plata', oro: 'Oro' };

const estado = { consulta: '', ficha: null, aviso: null, ocupado: false };

function el(tag, attrs, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else if (k in n && typeof v !== 'string') n[k] = v;
    else n.setAttribute(k, v === true ? '' : v);
  }
  for (const h of hijos.flat(Infinity)) if (h != null && h !== false) n.append(h);
  return n;
}

async function api(metodo, ruta, cuerpo) {
  const r = await fetch(ruta, {
    method: metodo,
    headers: cuerpo ? { 'Content-Type': 'application/json' } : undefined,
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  });
  let datos = null;
  try { datos = await r.json(); } catch { /* sin cuerpo */ }
  return { ok: r.ok, estado: r.status, datos };
}

function pintar() {
  raiz.replaceChildren();
  raiz.append(
    el('header', { class: 'marca' },
      el('img', { src: 'logo-fadwa.png', alt: 'Fadwa' }),
      el('h1', null, 'Mis puntos'),
      el('p', null, 'Club Fadwa'),
    ),
  );
  if (estado.aviso) {
    raiz.append(el('div', { class: `aviso ${estado.aviso.tipo}`, role: 'alert' }, estado.aviso.texto));
  }
  raiz.append(
    el('section', { class: 'tarjeta' },
      el('h2', null, 'Consultar saldo'),
      el('form', {
        onsubmit: async (e) => {
          e.preventDefault();
          const q = estado.consulta.trim();
          if (q.length < 2) {
            estado.aviso = { tipo: 'error', texto: 'Escribe tu celular, RUN o código.' };
            return pintar();
          }
          estado.ocupado = true;
          pintar();
          const r = await api('GET', `/publico/club/mis-puntos?q=${encodeURIComponent(q)}`);
          estado.ocupado = false;
          if (!r.ok) {
            estado.ficha = null;
            estado.aviso = { tipo: 'error', texto: (r.datos && (r.datos.detail || r.datos.detalle)) || 'No encontramos esa ficha.' };
          } else {
            estado.ficha = r.datos;
            estado.aviso = null;
          }
          pintar();
        },
      },
        el('label', null, 'Celular, RUN o código',
          el('input', {
            type: 'text',
            value: estado.consulta,
            placeholder: '+56 9… / 12.345.678-9 / CF-…',
            autocomplete: 'tel',
            oninput: (e) => { estado.consulta = e.target.value; },
            disabled: estado.ocupado,
          }),
        ),
        el('div', { class: 'fila' },
          el('button', { class: 'primario', type: 'submit', disabled: estado.ocupado },
            estado.ocupado ? 'Buscando…' : 'Ver mis puntos'),
        ),
      ),
    ),
  );

  const f = estado.ficha;
  if (!f) return;

  const nivel = NIVELES[(f.nivel || '').toLowerCase()] || f.nivel || 'Bronce';
  raiz.append(
    el('section', { class: 'tarjeta', 'data-testid': 'ficha-mis-puntos' },
      el('h2', null, f.nombre || 'Socio Club'),
      el('div', { class: 'saldo' },
        el('div', { class: 'pts' }, String(f.saldo_puntos ?? 0)),
        el('div', { class: 'chico' }, 'puntos vigentes'),
        el('div', { class: 'eq' }, `≈ $${fmt.format(f.equivalente_pesos_clp || 0)}`),
        el('span', { class: 'nivel' }, nivel),
      ),
      f.puntos_por_vencer_30d > 0
        ? el('div', { class: 'alerta-vence' },
            `${f.puntos_por_vencer_30d} puntos vencen en los próximos 30 días.`)
        : null,
      el('p', { class: 'chico', style: 'margin-top:1rem' }, 'Tu código digital'),
      el('div', { class: 'codigo', 'data-testid': 'codigo-socio' }, f.codigo_socio || '—'),
      f.telefono_enmascarado
        ? el('p', { class: 'chico' }, `Celular ${f.telefono_enmascarado}`)
        : null,
    ),
    el('section', { class: 'tarjeta' },
      el('h2', null, 'WhatsApp'),
      el('div', { class: 'toggle' },
        el('span', { class: 'chico' }, 'Quiero recibir novedades por WhatsApp'),
        el('button', {
          type: 'button',
          disabled: estado.ocupado,
          onclick: async () => {
            const nuevo = !f.consentimiento_whatsapp;
            estado.ocupado = true;
            pintar();
            const r = await api('POST', '/publico/club/consentimiento', {
              q: estado.consulta.trim(),
              consentimiento_whatsapp: nuevo,
            });
            estado.ocupado = false;
            if (!r.ok) {
              estado.aviso = { tipo: 'error', texto: 'No se pudo guardar el consentimiento.' };
            } else {
              estado.ficha = { ...f, consentimiento_whatsapp: r.datos.consentimiento_whatsapp };
              estado.aviso = { tipo: 'ok', texto: nuevo ? 'Consentimiento activado.' : 'Consentimiento desactivado.' };
            }
            pintar();
          },
        }, f.consentimiento_whatsapp ? 'Activado' : 'Desactivado'),
      ),
    ),
    el('section', { class: 'tarjeta' },
      el('h2', null, 'Cartola'),
      !(f.cartola || []).length
        ? el('p', { class: 'chico' }, 'Aún no hay movimientos.')
        : el('ul', { class: 'cartola' },
            ...(f.cartola || []).map((m) => el('li', null,
              el('span', null, m.motivo || m.tipo),
              el('span', { class: m.puntos >= 0 ? 'pos' : 'neg' },
                `${m.puntos >= 0 ? '+' : ''}${m.puntos}`),
            )),
          ),
    ),
  );
}

pintar();
