import { lazy, Suspense, useEffect, useState } from 'react'
import './App.css'
import './themes.css'
import { Settings } from './components/Settings'
import { PageHeader } from './components/PageHeader'
import type { HelpTopic } from './help'
import { entryOf, firstPage, GROUPS, hiddenEntries, isExpert, MENU_EVENT, PAGES, showEntry, type Entry } from './menu'
import { alertsApi } from './alertsApi'
import { authApi, watchSessionExpiry, type AuthStatus, type AuthUser } from './authApi'
import { Login } from './pages/Login'
import { Assistant } from './components/Assistant'
import { api } from './api'
import { Home } from './pages/Home'

// Cada sección se descarga solo cuando se abre: la primera carga es mucho más ligera.
const GuidePage = lazy(() => import('./pages/GuidePage').then((x) => ({ default: x.GuidePage })))
const Rankings = lazy(() => import('./pages/Rankings').then((x) => ({ default: x.Rankings })))
const ComparePage = lazy(() => import('./pages/ComparePage').then((x) => ({ default: x.ComparePage })))
const MacroPage = lazy(() => import('./pages/MacroPage').then((x) => ({ default: x.MacroPage })))
const StrategiesPage = lazy(() => import('./pages/StrategiesPage').then((x) => ({ default: x.StrategiesPage })))
const HeatmapPage = lazy(() => import('./pages/HeatmapPage').then((x) => ({ default: x.HeatmapPage })))
const WealthPage = lazy(() => import('./pages/WealthPage').then((x) => ({ default: x.WealthPage })))
const Alerts = lazy(() => import('./pages/Alerts').then((x) => ({ default: x.Alerts })))
const Analysis = lazy(() => import('./pages/Analysis').then((x) => ({ default: x.Analysis })))
const Expenses = lazy(() => import('./pages/Expenses').then((x) => ({ default: x.Expenses })))
const Funds = lazy(() => import('./pages/Funds').then((x) => ({ default: x.Funds })))
const Lab = lazy(() => import('./pages/Lab').then((x) => ({ default: x.Lab })))
const News = lazy(() => import('./pages/News').then((x) => ({ default: x.News })))
const Planning = lazy(() => import('./pages/Planning').then((x) => ({ default: x.Planning })))
const Portfolios = lazy(() => import('./pages/Portfolios').then((x) => ({ default: x.Portfolios })))
const Tax = lazy(() => import('./pages/Tax').then((x) => ({ default: x.Tax })))

// El menú (secciones, pestañas y las que se ocultan) está en menu.ts.
type Page = string
// Barra inferior del móvil: lo más usado y "Más" para el resto.
const MOBILE: Page[] = ['home', 'portfolios', 'funds', 'wealth']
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
    // Si Aleph estaba apagado, se reintenta solo cada 5 segundos hasta que arranque.
    const retry = setInterval(() => setError((e) => (e ? (check(), e) : e)), 5000)
    // Si la sesión caduca mientras se usa la app, se vuelve a la pantalla de entrada.
    watchSessionExpiry(() => setStatus((s) => (s ? { ...s, user: null } : s)))
    return () => clearInterval(retry)
  }, [])

  if (error) {
    return (
      <main className="app">
        <Offline />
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
  // En las secciones con pestañas se vuelve a la última que se abrió.
  const [lastTab, setLastTab] = useState<Record<string, string>>({})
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
    const ping = () =>
      api
        .health()
        .then(() => setBackendOk(true))
        .catch(() => setBackendOk(false))
    ping()
    // Si se apaga el PC con la ventana abierta, se vuelve a conectar sola al arrancar Aleph.
    const timer = setInterval(ping, 15_000)
    // Contador privado de qué secciones se usan (se guarda solo en este PC).
    const count = (page: string) =>
      fetch('/api/usage', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ page }) }).catch(() => {})
    count(parseHash().page)
    const onHash = () => {
      const r = parseHash()
      setRoute(r)
      count(r.page)
      const e = entryOf(r.page)
      if (e?.tabs) setLastTab((t) => ({ ...t, [e.key]: r.page }))
    }
    window.addEventListener('hashchange', onHash)
    return () => {
      clearInterval(timer)
      window.removeEventListener('hashchange', onHash)
    }
  }, [])

  const go = (page: Page, itemId: number | null = null) => {
    window.location.hash = itemId ? `${page}/${itemId}` : page
    window.scrollTo(0, 0)
  }

  const [moreOpen, setMoreOpen] = useState(false)
  const [hidden, setHidden] = useState(hiddenEntries)
  const [expert, setExpertState] = useState(isExpert)
  useEffect(() => {
    const update = () => {
      setHidden(hiddenEntries())
      setExpertState(isExpert())
    }
    window.addEventListener(MENU_EVENT, update)
    return () => window.removeEventListener(MENU_EVENT, update)
  }, [])
  const current = entryOf(route.page)

  const link = (e: Entry) => {
    const target = e.tabs ? (lastTab[e.key] ?? firstPage(e)) : e.key
    const active = current?.key === e.key
    return (
      <a
        key={e.key}
        href={`#${target}`}
        className={active ? 'active' : ''}
        aria-current={active ? 'page' : undefined}
        onClick={() => setMoreOpen(false)}
      >
        {e.label}
        {e.key === 'alerts' && unread > 0 && <span className="nav-badge">{unread}</span>}
      </a>
    )
  }
  const visible = (g: (typeof GROUPS)[number]) => g.entries.filter((e) => showEntry(e, hidden, expert))

  return (
    <div className="shell">
      <aside className="sidebar">
        <a className="brand" href="#home">Aleph</a>
        <nav aria-label="Secciones">
          {GROUPS.map((g) => (
            <div key={g.title || 'otros'} className="nav-group">
              {g.title && visible(g).length > 0 && <span className="nav-title">{g.title}</span>}
              {visible(g).map(link)}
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
        <span className="muted small">{current?.label ?? PAGES[route.page]}</span>
        <Settings />
        <button className="link small" onClick={onLogout}>Salir</button>
      </header>
      <Settings className="settings-desktop" />

      <main className="app">
        {backendOk !== false && current && route.page !== 'home' && route.itemId === null && (
          <PageHeader key={route.page} section={current.key} title={current.label} topic={(route.page === 'compare' ? 'comparator' : route.page) as HelpTopic} />
        )}
        {current?.tabs && (
          <nav className="section-tabs" aria-label={current.label}>
            {Object.entries(current.tabs).map(([k, label]) => (
              <a key={k} href={`#${k}`} className={k === route.page ? 'active' : ''} aria-current={k === route.page ? 'page' : undefined}>
                {label}
              </a>
            ))}
          </nav>
        )}
        <Suspense fallback={<p className="muted">Cargando…</p>}>
        {backendOk === false ? (
          <Offline />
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
        ) : (
          <Portfolios />
        )}
        </Suspense>
      </main>

      <nav className="bottom-nav" aria-label="Secciones principales">
        {MOBILE.map((k) => entryOf(k)).filter((e): e is Entry => !!e).map(link)}
        <button className={`link ${moreOpen ? 'active' : ''}`} onClick={() => setMoreOpen((o) => !o)} aria-expanded={moreOpen}>
          Más{unread > 0 && <span className="nav-badge">{unread}</span>}
        </button>
      </nav>
      {moreOpen && (
        <div className="more-sheet" role="dialog" aria-label="Todas las secciones">
          {GROUPS.map((g) => (
            <div key={g.title || 'otros'} className="nav-group">
              {g.title && <span className="nav-title">{g.title}</span>}
              {visible(g).filter((e) => !MOBILE.includes(e.key)).map(link)}
            </div>
          ))}
        </div>
      )}
      <Assistant />
    </div>
  )
}

export default App

/** Aleph apagado: qué hacer, y se vuelve a conectar sola en cuanto arranca. */
function Offline() {
  return (
    <div className="offline card">
      <h2>Aleph está apagado</h2>
      <p>
        El programa que da los datos funciona en tu PC y ahora no está en marcha (pasa al reiniciar o apagar el ordenador).
      </p>
      <p>
        Haz doble clic en <b>«Aleph»</b> en el escritorio. En uno o dos minutos esta ventana se conectará sola: no hace
        falta que hagas nada más.
      </p>
      <p className="muted small">Comprobando cada 5 segundos…</p>
    </div>
  )
}
