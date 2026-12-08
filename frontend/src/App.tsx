import { useEffect, useState } from 'react'
import './App.css'
import { api } from './api'
import { Market } from './pages/Market'
import { Portfolios } from './pages/Portfolios'

const PAGES = { market: 'Mercado', portfolios: 'Carteras' } as const
type Page = keyof typeof PAGES

function initialPage(): Page {
  const hash = window.location.hash.slice(1)
  return hash in PAGES ? (hash as Page) : 'market'
}

function App() {
  const [backendOk, setBackendOk] = useState<boolean | null>(null)
  const [page, setPage] = useState<Page>(initialPage)

  useEffect(() => {
    api
      .health()
      .then(() => setBackendOk(true))
      .catch(() => setBackendOk(false))
  }, [])

  useEffect(() => {
    window.location.hash = page
  }, [page])

  return (
    <>
      <header className="topbar">
        <span className="brand">Cartera</span>
        <nav>
          {(Object.keys(PAGES) as Page[]).map((p) => (
            <a key={p} href={`#${p}`} className={p === page ? 'active' : ''} onClick={() => setPage(p)}>
              {PAGES[p]}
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
        ) : page === 'market' ? (
          <Market />
        ) : (
          <Portfolios />
        )}
      </main>
    </>
  )
}

export default App
