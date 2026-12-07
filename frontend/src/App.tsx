import { useEffect, useState } from 'react'
import './App.css'

type Health = { status: string; database: string }

function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/health')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setHealth)
      .catch((e: Error) => setError(e.message))
  }, [])

  return (
    <main className="app">
      <h1>Cartera</h1>
      <p className="subtitle">Seguimiento de inversiones y análisis de mercado</p>
      <section className="status">
        <h2>Estado del sistema</h2>
        {error && <p className="bad">No se puede conectar con el backend ({error})</p>}
        {!error && !health && <p>Comprobando…</p>}
        {health && (
          <ul>
            <li className="ok">API: {health.status}</li>
            <li className="ok">Base de datos: {health.database}</li>
          </ul>
        )}
      </section>
    </main>
  )
}

export default App
