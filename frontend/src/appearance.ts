/** Apariencia de Aleph: estilo (tipografía y fondos), modo claro u oscuro y color de acento.
 *  Se guarda en este navegador: cada dispositivo puede tener la suya. */

export const STYLES = {
  sereno: { name: 'Sereno', swatch: 'linear-gradient(90deg, #f3f5f5 50%, #0e1212 50%)' },
  editorial: { name: 'Editorial', swatch: 'linear-gradient(90deg, #f6f3ec 50%, #121419 50%)' },
  moderno: { name: 'Moderno', swatch: 'linear-gradient(90deg, #f4f5f9 50%, #0d0f15 50%)' },
} as const
export type StyleName = keyof typeof STYLES
export type ThemeMode = 'auto' | 'light' | 'dark'

/** Colores de acento: botones, menú activo, gráficos… ('style' = el propio del estilo). */
export const ACCENTS = [
  { id: '#6d4fe0', name: 'Morado' },
  { id: '#2563c9', name: 'Azul' },
  { id: '#0e7c6b', name: 'Verde' },
  { id: '#c2347a', name: 'Rosa' },
  { id: '#c4610f', name: 'Naranja' },
  { id: '#b3261e', name: 'Rojo' },
  { id: '#4a5160', name: 'Grafito' },
] as const
export const DEFAULT_ACCENT = '#6d4fe0'

export type Look = { style: StyleName; mode: ThemeMode; accent: string }

const STYLE_KEY = 'aleph.style'
const MODE_KEY = 'aleph.theme'
const ACCENT_KEY = 'aleph.accent'
const HEX = /^#[0-9a-f]{6}$/i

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

export function savedAppearance(): Look {
  const style = read(STYLE_KEY)
  const mode = read(MODE_KEY)
  const accent = read(ACCENT_KEY)
  return {
    style: style && style in STYLES ? (style as StyleName) : 'sereno',
    mode: mode === 'light' || mode === 'auto' ? mode : 'dark', // por defecto, fondo oscuro
    accent: accent === 'style' || (accent && HEX.test(accent)) ? accent : DEFAULT_ACCENT,
  }
}

export function saveAppearance(look: Look) {
  write(STYLE_KEY, look.style)
  write(MODE_KEY, look.mode)
  write(ACCENT_KEY, look.accent)
}

// ---------- Colores ----------

function rgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

function toHex([r, g, b]: number[]): string {
  return '#' + [r, g, b].map((v) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, '0')).join('')
}

/** Mezcla dos colores: `amount` = cuánto de `b` (0 a 1). */
export function mix(a: string, b: string, amount: number): string {
  const x = rgb(a)
  const y = rgb(b)
  return toHex(x.map((v, i) => v + (y[i] - v) * amount))
}

function cssColor(name: string): string {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return HEX.test(v) ? v : '#ffffff'
}

/** Colores derivados del acento. No solo botones: fondos, barra lateral, bordes y lo que se
 *  pasa por encima o se selecciona llevan un toque del color, para que todo vaya a juego.
 *  Las mezclas son suaves para que el texto se siga leyendo igual de bien. */
export function accentColors(accent: string, dark: boolean, base: Record<string, string>) {
  const main = dark ? mix(accent, '#ffffff', 0.35) : accent
  const tint = (name: string, amount: number) => mix(base[name], main, amount)
  return {
    '--accent': main,
    '--accent-soft': tint('--surface', dark ? 0.2 : 0.12),
    '--on-accent': dark ? '#0b0d10' : '#ffffff',
    '--bg': tint('--bg', dark ? 0.03 : 0.05),
    '--surface': tint('--surface', dark ? 0.045 : 0.015),
    '--border': tint('--border', dark ? 0.22 : 0.18),
    '--muted': tint('--muted', dark ? 0.12 : 0.1),
    '--sidebar': tint('--surface', dark ? 0.07 : 0.05),
    '--hover': tint('--surface', dark ? 0.13 : 0.07),
  }
}

/** Variables que dependen del acento (se quitan antes de recalcular desde el estilo). */
const TINTED = ['--accent', '--accent-soft', '--on-accent', '--bg', '--surface', '--border', '--muted', '--sidebar', '--hover']

function isDark(mode: ThemeMode): boolean {
  if (mode !== 'auto') return mode === 'dark'
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

export function applyAppearance(look: Look) {
  const root = document.documentElement
  if (look.style === 'sereno') delete root.dataset.style
  else root.dataset.style = look.style
  if (look.mode === 'auto') delete root.dataset.theme
  else root.dataset.theme = look.mode
  for (const name of TINTED) root.style.removeProperty(name)
  if (look.accent !== 'style') {
    const base = Object.fromEntries(['--bg', '--surface', '--border', '--muted'].map((n) => [n, cssColor(n)]))
    const colors = accentColors(look.accent, isDark(look.mode), base)
    for (const [name, value] of Object.entries(colors)) root.style.setProperty(name, value)
  }
  window.dispatchEvent(new Event(APPEARANCE_EVENT))
}

/** Aviso a los gráficos (que no leen el CSS solos) de que han cambiado los colores. */
export const APPEARANCE_EVENT = 'aleph:appearance'

/** Llama a `update` cuando cambia la apariencia (también cuando el sistema pasa a claro u
 *  oscuro: entonces se vuelve a aplicar todo y llega el aviso de arriba). */
export function onAppearanceChange(update: () => void): () => void {
  window.addEventListener(APPEARANCE_EVENT, update)
  return () => window.removeEventListener(APPEARANCE_EVENT, update)
}

/** Aplica la apariencia guardada y la mantiene al día si cambia el modo del sistema. */
export function startAppearance() {
  applyAppearance(savedAppearance())
  window
    .matchMedia('(prefers-color-scheme: dark)')
    .addEventListener('change', () => applyAppearance(savedAppearance()))
}
