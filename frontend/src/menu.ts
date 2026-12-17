// El menú de Aleph: secciones agrupadas, algunas con pestañas, y las que el usuario oculta.

// expert: solo en el modo experto (lo de elegir acciones y los experimentos).
export type Entry = { key: string; label: string; tabs?: Record<string, string>; expert?: boolean }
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
    ],
  },
  {
    title: 'Invertir',
    entries: [
      { key: 'funds', label: 'Fondos y ETFs' },
      { key: 'macro', label: 'Economía' },
    ],
  },
  {
    title: 'Análisis',
    entries: [
      {
        key: 'explore',
        label: 'Explorar',
        tabs: { rankings: 'Rankings', heatmap: 'Mapa', news: 'Noticias' },
        expert: true,
      },
      { key: 'analysis', label: 'Empresas', expert: true },
      { key: 'tests', label: 'Pruebas', tabs: { strategies: 'Estrategias', lab: 'Laboratorio' }, expert: true },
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

// ---------- Modo sencillo o experto ----------
// Experto (por defecto): todo. Sencillo (se elige en Ajustes, si la app abruma): solo lo de un
// inversor en fondos indexados, sin elegir acciones, rankings, mapa ni experimentos.
const MODE_KEY = 'aleph.expert'

export function isExpert(): boolean {
  try {
    return localStorage.getItem(MODE_KEY) !== '0' // experto, salvo que se elija el sencillo
  } catch {
    return true
  }
}

export function setExpert(on: boolean): void {
  try {
    localStorage.setItem(MODE_KEY, on ? '1' : '0')
  } catch {
    // sin almacenamiento: dura hasta cerrar
  }
  window.dispatchEvent(new Event(MENU_EVENT))
}

/** ¿Sale esta sección en el menú? */
export const showEntry = (e: Entry, hidden: Set<string>, expert: boolean) => !hidden.has(e.key) && (expert || !e.expert)
