import { useEffect, useState } from 'react'
import { Help } from './Help'

type Result = { ticker: string; name: string; exchange: string | null }

/** Buscar y añadir cualquier empresa del mundo (no solo las de los universos). */
export function AddCompany({ onAdded }: { onAdded: (id: number) => void }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<Result[]>([])
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Busca medio segundo después de dejar de escribir, para no lanzar una búsqueda por letra.
  useEffect(() => {
    const q = query.trim()
    const t = setTimeout(() => {
      if (q.length < 2) return setResults([])
      fetch(`/api/analysis/lookup?q=${encodeURIComponent(q)}`)
        .then((r) => (r.ok ? r.json() : []))
        .then(setResults)
        .catch(() => setResults([]))
    }, 500)
    return () => clearTimeout(t)
  }, [query])

  async function add(r: Result) {
    setBusy(r.ticker)
    setError(null)
    try {
      const res = await fetch('/api/analysis/companies', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ticker: r.ticker }),
      })
      const body = await res.json().catch(() => null)
      if (!res.ok) throw new Error(body?.detail ?? `Error ${res.status}`)
      setQuery('')
      setResults([])
      onAdded(body.id)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="add-company">
      <span className="small">
        <b>¿No está la que buscas?</b> Añade cualquier empresa del mundo <Help topic="add_company" />
      </span>
      <div className="compare-search">
        <input
          type="search"
          placeholder="Nombre o ticker: Ferrari, Nintendo, TSM…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Buscar empresa para añadir"
        />
        {results.length > 0 && (
          <ul className="compare-results">
            {results.map((r) => (
              <li key={r.ticker}>
                <button className="link" disabled={busy !== null} onClick={() => add(r)}>
                  {r.name} <span className="muted small">{r.ticker} · {r.exchange}</span>
                  {busy === r.ticker && <span className="muted small"> — descargando sus datos…</span>}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {error && <p className="small bad">{error}</p>}
    </div>
  )
}
