import { useEffect, useState } from 'react'
import { NewsList } from '../components/NewsList'
import { newsApi, type NewsItem } from '../newsApi'
import { Help } from '../components/Help'

export function News({ onOpenCompany }: { onOpenCompany: (id: number) => void }) {
  const [days, setDays] = useState(7)
  const [mood, setMood] = useState<'' | 'pos' | 'neg'>('')
  // Se guardan con los filtros que los pidieron: si no coinciden con los actuales, está cargando.
  const [loaded, setLoaded] = useState<{ key: string; items: NewsItem[] } | null>(null)
  const key = `${days}-${mood}`
  const items = loaded?.key === key ? loaded.items : null
  const [status, setStatus] = useState<{ model: string; ai_available: boolean } | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    newsApi.status().then(setStatus).catch(() => setStatus(null))
  }, [])

  useEffect(() => {
    newsApi
      .latest(days, mood || undefined)
      .then((items) => setLoaded({ key: `${days}-${mood}`, items }))
      .catch((e: Error) => setError(e.message))
  }, [days, mood])

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Noticias de la bolsa española <Help topic="news" /></h2>
            <p className="muted small">
              Titulares de Google News analizados por una IA que funciona en tu ordenador
              ({status?.model ?? '…'}): si trata de verdad de la empresa, su tono para un accionista y
              un resumen. <b>La IA solo lee el titular</b>, no el artículo: úsalo para enterarte de qué
              pasa, no como opinión de inversión.
            </p>
          </div>
          {status && (
            <span className={`small ${status.ai_available ? 'good' : 'warn'}`}>
              {status.ai_available ? '● IA local activa' : '● IA local apagada: los titulares nuevos quedan sin analizar'}
            </span>
          )}
        </div>
        <div className="filters">
          <select value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Periodo">
            <option value={1}>Último día</option>
            <option value={7}>Última semana</option>
            <option value={30}>Último mes</option>
          </select>
          <select value={mood} onChange={(e) => setMood(e.target.value as typeof mood)} aria-label="Tono">
            <option value="">Todas</option>
            <option value="pos">Solo positivas</option>
            <option value="neg">Solo negativas</option>
          </select>
        </div>
        {error && <p className="banner bad">{error}</p>}
        {!items ? <p className="muted">Cargando…</p> : <NewsList items={items} showCompany onOpenCompany={onOpenCompany} />}
      </section>
    </div>
  )
}
