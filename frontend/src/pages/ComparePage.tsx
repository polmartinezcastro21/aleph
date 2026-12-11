import { useEffect, useState } from 'react'
import { Help } from '../components/Help'
import { KIND_LABEL, rankingsApi, type Asset } from '../rankingsApi'
import { Comparator } from './Rankings'

/** Qué inversiones pide la dirección (#compare?ids=1,2,3). */
function idsFromHash(): number[] {
  const raw = new URLSearchParams(window.location.hash.split('?')[1] ?? '').get('ids') ?? ''
  return raw.split(',').map(Number).filter((n) => Number.isInteger(n) && n > 0).slice(0, 4)
}

const normalize = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

/** Comparador: busca de 2 a 4 inversiones (acciones, ETFs o fondos) y ponlas lado a lado. */
export function ComparePage() {
  const [assets, setAssets] = useState<Asset[] | null>(null)
  const [ids, setIds] = useState<number[]>(idsFromHash)
  const [query, setQuery] = useState('')

  useEffect(() => {
    rankingsApi.assets().then(setAssets).catch(() => setAssets([]))
    const onHash = () => setIds(idsFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  // La selección va en la dirección: así se puede guardar o compartir y funciona «atrás».
  const update = (next: number[]) => {
    setIds(next)
    window.history.replaceState(null, '', next.length ? `#compare?ids=${next.join(',')}` : '#compare')
  }

  if (!assets) return <p className="muted">Cargando inversiones…</p>
  const chosen = ids.map((id) => assets.find((a) => a.id === id)).filter((a): a is Asset => !!a)
  const q = normalize(query.trim())
  const results = q
    ? assets.filter((a) => !ids.includes(a.id) && normalize(`${a.name} ${a.ticker}`).includes(q)).slice(0, 8)
    : []

  return (
    <div className="stack">
      <section className="card">
        <h2>Comparador <Help topic="comparator" /></h2>
        <p className="muted small">
          Elige de 2 a 4 inversiones (acciones, ETFs o fondos, mezcladas si quieres) para verlas una al lado de otra:
          cuál gana en cada cifra y para qué tipo de inversor es mejor cada una. También puedes marcarlas en Rankings.
        </p>
        <div className="compare-picker">
          {chosen.map((a) => (
            <span key={a.id} className="chip">
              {a.name} <span className={`kind-badge ${a.kind}`}>{KIND_LABEL[a.kind]}</span>
              <button className="link" onClick={() => update(ids.filter((x) => x !== a.id))} aria-label={`Quitar ${a.name}`}>✕</button>
            </span>
          ))}
          {ids.length < 4 && (
            <div className="compare-search">
              <input
                type="search"
                placeholder={ids.length ? 'Añadir otra: Inditex, Vanguard, S&P 500…' : 'Busca la primera: Inditex, Vanguard, S&P 500…'}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                aria-label="Buscar inversión para comparar"
              />
              {results.length > 0 && (
                <ul className="compare-results">
                  {results.map((a) => (
                    <li key={a.id}>
                      <button
                        className="link"
                        onClick={() => {
                          update([...ids, a.id])
                          setQuery('')
                        }}
                      >
                        {a.name} <span className={`kind-badge ${a.kind}`}>{KIND_LABEL[a.kind]}</span>{' '}
                        <span className="muted small">{a.ticker}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </section>

      {chosen.length >= 2 ? (
        <Comparator assets={chosen} onRemove={(id) => update(ids.filter((x) => x !== id))} />
      ) : (
        <p className="muted">
          {chosen.length === 1 ? 'Añade al menos otra inversión para compararlas.' : 'Empieza buscando una inversión arriba.'}
        </p>
      )}
    </div>
  )
}
