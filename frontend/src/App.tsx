import { useEffect, useState } from 'react'
import './App.css'
import { api } from './api'
import { Market } from './pages/Market'

function App() {
  const [backendOk, setBackendOk] = useState<boolean | null>(null)

  useEffect(() => {
    api
      .health()
      .then(() => setBackendOk(true))
      .catch(() => setBackendOk(false))
  }, [])

  return (
    <>
      <header className="topbar">
        <span className="brand">Cartera</span>
        <nav>
          <a className="active">Mercado</a>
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
        ) : (
          <Market />
        )}
      </main>
    </>
  )
}

export default App
