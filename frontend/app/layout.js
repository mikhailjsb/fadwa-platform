import { Cormorant_Garamond, Jost, Noto_Naskh_Arabic } from 'next/font/google'
import './globals.css'

// preload: false evita el aviso de Firefox «preloaded … was not used within a few seconds»
// en pantallas que no pintan tipografía de inmediato (p. ej. /caja tras el ingreso).
const serif = Cormorant_Garamond({ subsets: ['latin'], weight: ['500', '600', '700'], variable: '--serif', display: 'swap', preload: false })
const sans = Jost({ subsets: ['latin'], weight: ['400', '500', '600'], variable: '--sans', display: 'swap', preload: false })
const naskh = Noto_Naskh_Arabic({ subsets: ['arabic'], weight: ['400', '600', '700'], variable: '--naskh', display: 'swap', preload: false })

export const metadata = {
  title: 'Fadwa · Operación',
  robots: { index: false, follow: false },
  appleWebApp: { capable: true, title: 'Fadwa', statusBarStyle: 'default' },
  icons: { icon: '/icono-192.png', apple: '/apple-touch-icon.png' },
}

export const viewport = { themeColor: '#307f80' }

export default function Layout({ children }) {
  return (
    <html lang="es-CL" className={`${serif.variable} ${sans.variable} ${naskh.variable}`}>
      <body>{children}</body>
    </html>
  )
}
