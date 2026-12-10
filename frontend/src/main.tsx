import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/ibm-plex-sans/400.css'
import '@fontsource/ibm-plex-sans/500.css'
import '@fontsource/ibm-plex-sans/600.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/newsreader/500.css'
import '@fontsource/newsreader/500-italic.css'
import '@fontsource/manrope/400.css'
import '@fontsource/manrope/500.css'
import '@fontsource/manrope/700.css'
import './index.css'
import App from './App.tsx'
import { applyAppearance, savedAppearance } from './appearance'

// La apariencia elegida, antes de pintar nada (así no parpadea).
const look = savedAppearance()
applyAppearance(look.style, look.mode)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

// App instalable (móvil y ordenador). Solo en la versión publicada: en desarrollo molestaría.
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      /* sin trabajador la app funciona igual, solo que no se puede usar sin conexión */
    })
  })
}
