/** Apariencia de Aleph: estilo (colores y tipografía) y modo claro u oscuro.
 *  Se guarda en este navegador: cada dispositivo puede tener la suya. */

export const STYLES = {
  sereno: { name: 'Sereno', swatch: 'linear-gradient(90deg, #f3f5f5 50%, #0e6f63 50%)' },
  editorial: { name: 'Editorial', swatch: 'linear-gradient(90deg, #f6f3ec 50%, #1f3a5f 50%)' },
  moderno: { name: 'Moderno', swatch: 'linear-gradient(90deg, #f4f5f9 50%, #5b4cf0 50%)' },
} as const
export type StyleName = keyof typeof STYLES
export type ThemeMode = 'auto' | 'light' | 'dark'

const STYLE_KEY = 'aleph.style'
const MODE_KEY = 'aleph.theme'

function read(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

function write(key: string, value: string) {
  try {
    localStorage.setItem(key, value)
  } catch {
    /* sin almacenamiento (modo privado): se aplica igual, solo que no se recuerda */
  }
}

export function savedAppearance(): { style: StyleName; mode: ThemeMode } {
  const style = read(STYLE_KEY)
  const mode = read(MODE_KEY)
  return {
    style: style && style in STYLES ? (style as StyleName) : 'sereno',
    mode: mode === 'light' || mode === 'auto' ? mode : 'dark', // por defecto, fondo oscuro
  }
}

export function applyAppearance(style: StyleName, mode: ThemeMode) {
  const root = document.documentElement
  if (style === 'sereno') delete root.dataset.style
  else root.dataset.style = style
  if (mode === 'auto') delete root.dataset.theme
  else root.dataset.theme = mode
  window.dispatchEvent(new Event(APPEARANCE_EVENT))
}

/** Aviso a los gráficos (que no leen el CSS solos) de que han cambiado los colores. */
export const APPEARANCE_EVENT = 'aleph:appearance'

/** Llama a `update` cuando cambia la apariencia, también el modo claro/oscuro del sistema. */
export function onAppearanceChange(update: () => void): () => void {
  const media = window.matchMedia('(prefers-color-scheme: dark)')
  window.addEventListener(APPEARANCE_EVENT, update)
  media.addEventListener('change', update)
  return () => {
    window.removeEventListener(APPEARANCE_EVENT, update)
    media.removeEventListener('change', update)
  }
}

export function saveAppearance(style: StyleName, mode: ThemeMode) {
  write(STYLE_KEY, style)
  write(MODE_KEY, mode)
}
