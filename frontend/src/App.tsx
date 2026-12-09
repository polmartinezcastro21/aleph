import { useEffect, useState } from 'react'
import './App.css'
import { alertsApi } from './alertsApi'
import { api } from './api'
import { Alerts } from './pages/Alerts'
import { Analysis } from './pages/Analysis'
import { Funds } from './pages/Funds'
import { Lab } from './pages/Lab'
import { Market } from './pages/Market'
import { News } from './pages/News'
import { Planning } from './pages/Planning'
import { Portfolios } from './pages/Portfolios'

const PAGES = {
  analysis: 'Análisis',
  funds: 'Fondos',
  lab: 'Laboratorio',
  news: 'Noticias',
  market: 'Mercado',
  portfolios: 'Carteras',
  planning: 'Planificación',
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

function App() {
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
    </>
  )
}

export default App
