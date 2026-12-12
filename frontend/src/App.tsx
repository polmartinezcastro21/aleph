import { useEffect, useState } from 'react'
import './App.css'
import './themes.css'
import { Settings } from './components/Settings'
import { Guide } from './components/Help'
import { GuidePage } from './pages/GuidePage'
import { Rankings } from './pages/Rankings'
import { ComparePage } from './pages/ComparePage'
import { CalendarPage } from './pages/CalendarPage'
import { MacroPage } from './pages/MacroPage'
import { StrategiesPage } from './pages/StrategiesPage'
import { HeatmapPage } from './pages/HeatmapPage'
import { WealthPage } from './pages/WealthPage'
import { alertsApi } from './alertsApi'
import { authApi, watchSessionExpiry, type AuthStatus, type AuthUser } from './authApi'
import { Login } from './pages/Login'
import { Assistant } from './components/Assistant'
import { api } from './api'
import { Alerts } from './pages/Alerts'
import { Analysis } from './pages/Analysis'
import { Expenses } from './pages/Expenses'
import { Funds } from './pages/Funds'
import { Home } from './pages/Home'
import { Lab } from './pages/Lab'
import { Market } from './pages/Market'
import { News } from './pages/News'
import { Planning } from './pages/Planning'
import { Portfolios } from './pages/Portfolios'
import { Tax } from './pages/Tax'

// Secciones agrupadas: primero lo tuyo (tu dinero), después el mercado.
const GROUPS = [
  {
    title: 'Mi dinero',
    pages: {
      home: 'Inicio',
      portfolios: 'Carteras',
      wealth: 'Patrimonio',
      planning: 'Objetivos y plan',
      expenses: 'Gastos',
      tax: 'Impuestos',
      calendar: 'Calendario',
    },
  },
  {
    title: 'Mercado',
    pages: {
      rankings: 'Rankings',
      compare: 'Comparador',
      analysis: 'Empresas',
      heatmap: 'Mapa',
      funds: 'Fondos',
      market: 'Precios',
      macro: 'Economía',
      news: 'Noticias',
      strategies: 'Estrategias',
      lab: 'Laboratorio',
    },
  },
  { title: '', pages: { alerts: 'Alertas' } },
] as const
// La guía no va en el menú: se abre desde los ajustes y desde los «?».
const PAGES = Object.assign({ guide: 'Guía' }, ...GROUPS.map((g) => g.pages)) as Record<Page, string>
type Page =
  | 'guide'
  | keyof (typeof GROUPS)[0]['pages']
  | keyof (typeof GROUPS)[1]['pages']
  | keyof (typeof GROUPS)[2]['pages']
// Barra inferior del móvil: lo más usado y "Más" para el resto.
const MOBILE: Page[] = ['home', 'portfolios', 'expenses', 'analysis']
type Route = { page: Page; itemId: number | null }

// La dirección guarda dónde estás (p. ej. #analysis/35 o #funds/31): así funcionan "atrás" y los enlaces.
function parseHash(): Route {
  // Lo que va detrás de «?» (p. ej. #expenses?banco=ok) es para la página, no para la ruta.
  const [page, id] = window.location.hash.slice(1).split('?')[0].split('/')
  return {
    page: page in PAGES ? (page as Page) : 'home',
    itemId: id ? Number(id) : null,
  }
}

/** Comprueba la sesión: sin sesión, pantalla de entrada; con sesión, la app. */
function App() {
  const [status, setStatus] = useState<AuthStatus | null>(null)
  const [error, setError] = useState(false)

  const check = () =>
    authApi
      .status()
      .then((s) => {
        setStatus(s)
        setError(false)
      })
      .catch(() => setError(true))

  useEffect(() => {
    check()
    // Si la sesión caduca mientras se usa la app, se vuelve a la pantalla de entrada.
    watchSessionExpiry(() => setStatus((s) => (s ? { ...s, user: null } : s)))
  }, [])

  if (error) {
    return (
      <main className="app">
        <p className="banner bad">No se puede conectar con el backend. ¿Está arrancado? (scripts\iniciar.ps1)</p>
      </main>
    )
  }
  if (!status) return <main className="app"><p className="muted">Cargando…</p></main>
  if (!status.user) {
    return <Login setup={status.setup_required} registrationOpen={status.registration_open} demo={status.demo_mode} guest={status.guest_enabled ?? false} googleClientId={status.google_client_id} onDone={(user) => setStatus({ ...status, setup_required: false, user })} />
  }
  return (
    <MainApp
      user={status.user}
      onLogout={async () => {
        await authApi.logout()
        setStatus({ ...status, user: null })
      }}
    />
  )
}

function MainApp({ user, onLogout }: { user: AuthUser; onLogout: () => void }) {
  const [backendOk, setBackendOk] = useState<boolean | null>(null)
  const [route, setRoute] = useState<Route>(parseHash)
  const [unread, setUnread] = useState(0)

  const refreshUnread = () =>
    alertsApi
      .unread()
      .then((r) => setUnread(r.unread))
      .catch(() => setUnread(0))

  // El contador de alertas se refresca cada minuto (la revisión diaria puede añadir nuevas).
  useEffect(() => {
    refreshUnread()
    const timer = setInterval(refreshUnread, 60_000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    api
      .health()
      .then(() => setBackendOk(true))
      .catch(() => setBackendOk(false))
    const onHash = () => setRoute(parseHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const go = (page: Page, itemId: number | null = null) => {
    window.location.hash = itemId ? `${page}/${itemId}` : page
    window.scrollTo(0, 0)
  }

  const [moreOpen, setMoreOpen] = useState(false)

  const link = (p: Page) => (
    <a
      key={p}
      href={`#${p}`}
      className={p === route.page ? 'active' : ''}
      aria-current={p === route.page ? 'page' : undefined}
      onClick={() => setMoreOpen(false)}
    >
      {PAGES[p]}
      {p === 'alerts' && unread > 0 && <span className="nav-badge">{unread}</span>}
    </a>
  )

  return (
    <div className="shell">
      <aside className="sidebar">
        <a className="brand" href="#home">Aleph</a>
        <nav aria-label="Secciones">
          {GROUPS.map((g) => (
            <div key={g.title || 'otros'} className="nav-group">
              {g.title && <span className="nav-title">{g.title}</span>}
              {(Object.keys(g.pages) as Page[]).map(link)}
            </div>
          ))}
        </nav>
        <div className="sidebar-user">
          <span
            className={`dot ${backendOk ? 'on' : backendOk === false ? 'off' : ''}`}
            title={backendOk ? 'Conectado' : 'Sin conexión con el backend'}
          />
          <span className="small" title={user.email ?? ''}>{user.name}</span>
          <button className="link small" onClick={onLogout}>Salir</button>
        </div>
      </aside>

      <header className="mobile-top">
        <a className="brand" href="#home">Aleph</a>
        <span className="muted small">{PAGES[route.page]}</span>
        <Settings />
        <button className="link small" onClick={onLogout}>Salir</button>
      </header>
      <Settings className="settings-desktop" />

      <main className="app">
        {backendOk !== false && route.page !== 'guide' && route.page !== 'home' && <Guide key={route.page} topic={route.page === 'compare' ? 'comparator' : route.page} />}
        {backendOk === false ? (
          <p className="banner bad">
            No se puede conectar con el backend. ¿Está arrancado? (scripts\iniciar.ps1)
          </p>
        ) : route.page === 'guide' ? (
          <GuidePage />
        ) : route.page === 'wealth' ? (
          <WealthPage onPortfolios={() => go('portfolios')} />
        ) : route.page === 'heatmap' ? (
          <HeatmapPage onOpen={(id) => go('analysis', id)} />
        ) : route.page === 'strategies' ? (
          <StrategiesPage onOpen={(id) => go('analysis', id)} />
        ) : route.page === 'macro' ? (
          <MacroPage />
        ) : route.page === 'calendar' ? (
          <CalendarPage onOpen={(id) => go('analysis', id)} />
        ) : route.page === 'compare' ? (
          <ComparePage />
        ) : route.page === 'rankings' ? (
          <Rankings onOpen={(kind, id) => go(kind === 'stock' ? 'analysis' : 'funds', id)} />
        ) : route.page === 'home' ? (
          <Home name={user.name} />
        ) : route.page === 'analysis' ? (
          <Analysis companyId={route.itemId} onOpen={(id) => go('analysis', id)} />
        ) : route.page === 'funds' ? (
          <Funds fundId={route.itemId} onOpen={(id) => go('funds', id)} />
        ) : route.page === 'lab' ? (
          <Lab />
        ) : route.page === 'planning' ? (
          <Planning />
        ) : route.page === 'tax' ? (
          <Tax />
        ) : route.page === 'expenses' ? (
          <Expenses />
        ) : route.page === 'alerts' ? (
          <Alerts onOpen={(page, id) => go(page, id)} onChanged={refreshUnread} />
        ) : route.page === 'news' ? (
          <News onOpenCompany={(id) => go('analysis', id)} />
        ) : route.page === 'market' ? (
          <Market />
        ) : (
          <Portfolios />
        )}
      </main>

      <nav className="bottom-nav" aria-label="Secciones principales">
        {MOBILE.map(link)}
        <button className={`link ${moreOpen ? 'active' : ''}`} onClick={() => setMoreOpen((o) => !o)} aria-expanded={moreOpen}>
          Más{unread > 0 && <span className="nav-badge">{unread}</span>}
        </button>
      </nav>
      {moreOpen && (
        <div className="more-sheet" role="dialog" aria-label="Todas las secciones">
          {GROUPS.map((g) => (
            <div key={g.title || 'otros'} className="nav-group">
              {g.title && <span className="nav-title">{g.title}</span>}
              {(Object.keys(g.pages) as Page[]).filter((p) => !MOBILE.includes(p)).map(link)}
            </div>
          ))}
        </div>
      )}
      <Assistant />
    </div>
  )
}

export default App
