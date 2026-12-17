// El menú de Aleph: secciones agrupadas, algunas con pestañas, y las que el usuario oculta.

export type Entry = { key: string; label: string; tabs?: Record<string, string> }
export type Group = { title: string; entries: Entry[] }

export const GROUPS: Group[] = [
  {
    title: 'Mi dinero',
    entries: [
      { key: 'home', label: 'Inicio' },
      { key: 'portfolios', label: 'Carteras' },
      { key: 'wealth', label: 'Patrimonio' },
      { key: 'planning', label: 'Objetivos y plan' },
      { key: 'expenses', label: 'Gastos' },
      { key: 'tax', label: 'Impuestos' },
      { key: 'calendar', label: 'Calendario' },
    ],
  },
  {
    title: 'Mercado',
    entries: [
      { key: 'funds', label: 'Fondos y ETFs' },
      {
        key: 'explore',
        label: 'Explorar',
        tabs: { rankings: 'Rankings', heatmap: 'Mapa', market: 'Precios', news: 'Noticias' },
      },
      { key: 'macro', label: 'Economía' },
      { key: 'analysis', label: 'Empresas' },
      { key: 'tests', label: 'Pruebas', tabs: { strategies: 'Estrategias', lab: 'Laboratorio' } },
    ],
  },
  { title: '', entries: [{ key: 'alerts', label: 'Alertas' }] },
]

/** Todas las páginas (las pestañas también son páginas: #rankings, #lab…) con su nombre. */
export const PAGES: Record<string, string> = Object.assign(
  { guide: 'Guía', compare: 'Comparador' }, // sin entrada en el menú: se llega desde Rankings y Fondos
  ...GROUPS.flatMap((g) => g.entries.map((e) => e.tabs ?? { [e.key]: e.label })),
)

/** La sección del menú a la que pertenece una página. */
export function entryOf(page: string): Entry | undefined {
  return GROUPS.flatMap((g) => g.entries).find((e) => e.key === page || (e.tabs && page in e.tabs))
}

export const firstPage = (e: Entry) => (e.tabs ? Object.keys(e.tabs)[0] : e.key)

// ---------- Secciones ocultas (se guardan en este navegador) ----------
const KEY = 'aleph.hiddenPages'
export const MENU_EVENT = 'aleph-menu'
// Siempre visibles: sin ellas no se puede volver ni enterarse de nada.
export const FIXED = new Set(['home', 'alerts'])

export function hiddenEntries(): Set<string> {
  try {
    return new Set((JSON.parse(localStorage.getItem(KEY) ?? '[]') as string[]).filter((k) => !FIXED.has(k)))
  } catch {
    return new Set()
  }
}

export function setHidden(key: string, hidden: boolean): void {
  const now = hiddenEntries()
  if (hidden) now.add(key)
  else now.delete(key)
  try {
    localStorage.setItem(KEY, JSON.stringify([...now]))
  } catch {
    // sin almacenamiento: dura hasta cerrar
  }
  window.dispatchEvent(new Event(MENU_EVENT))
}
