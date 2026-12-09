import { useEffect, useState } from 'react'
import './App.css'
import { alertsApi } from './alertsApi'
import { authApi, watchSessionExpiry, type AuthStatus, type AuthUser } from './authApi'
import { Login } from './pages/Login'
import { Assistant } from './components/Assistant'
import { api } from './api'
import { Alerts } from './pages/Alerts'
import { Analysis } from './pages/Analysis'
import { Expenses } from './pages/Expenses'
import { Funds } from './pages/Funds'
import { Lab } from './pages/Lab'
import { Market } from './pages/Market'
import { News } from './pages/News'
import { Planning } from './pages/Planning'
import { Portfolios } from './pages/Portfolios'
import { Tax } from './pages/Tax'

const PAGES = {
  analysis: 'Análisis',
  funds: 'Fondos',
  lab: 'Laboratorio',
  news: 'Noticias',
  market: 'Mercado',
  portfolios: 'Carteras',
  planning: 'Planificación',
  tax: 'Fiscalidad',
  expenses: 'Gastos',
  alerts: 'Alertas',
} as const
type Page = keyof typeof PAGES
type Route = { page: Page; itemId: number | null }

// La dirección guarda dónde estás (p. ej. #analysis/35 o #funds/31): así funcionan "atrás" y los enlaces.
function parseHash(): Route {
  const [page, id] = window.location.hash.slice(1).split('/')
  return {
    page: page in PAGES ? (page as Page) : 'analysis',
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
    return <Login setup={status.setup_required} demo={status.demo_mode} googleClientId={status.google_client_id} onDone={(user) => setStatus({ ...status, setup_required: false, user })} />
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

  return (
    <>
      <header className="topbar">
        <span className="brand">Cartera</span>
        <nav>
          {(Object.keys(PAGES) as Page[]).map((p) => (
            <a key={p} href={`#${p}`} className={p === route.page ? 'active' : ''}>
              {PAGES[p]}
              {p === 'alerts' && unread > 0 && <span className="nav-badge">{unread}</span>}
            </a>
          ))}
        </nav>
        <span
          className={`dot ${backendOk ? 'on' : backendOk === false ? 'off' : ''}`}
          title={backendOk ? 'Conectado' : 'Sin conexión con el backend'}
        />
        <span className="user small muted" title={user.email ?? ''}>{user.name}</span>
        <button className="link small" onClick={onLogout}>Salir</button>
      </header>
      <main className="app">
        {backendOk === false ? (
          <p className="banner bad">
            No se puede conectar con el backend. ¿Está arrancado? (scripts\iniciar.ps1)
          </p>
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
      <Assistant />
    </>
  )
}

export default App
