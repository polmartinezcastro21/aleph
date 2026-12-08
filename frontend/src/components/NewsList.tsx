import { useState } from 'react'
import { formatDate } from '../format'
import { moodOf, type NewsItem } from '../newsApi'

/** Lista de titulares con lo que ha deducido la IA local de cada uno. */
export function NewsList({ items, showCompany, onOpenCompany }: {
  items: NewsItem[]
  showCompany?: boolean
  onOpenCompany?: (id: number) => void
}) {
  const [showIrrelevant, setShowIrrelevant] = useState(false)
  const hidden = items.filter((i) => i.relevant === false).length
  const visible = items.filter((i) => showIrrelevant || i.relevant !== false)
  if (!items.length) return <p className="muted">No hay noticias en este periodo.</p>
  return (
    <>
      <ul className="news">
        {visible.map((n) => {
          const mood = moodOf(n.sentiment)
          return (
            <li key={n.id} className={n.relevant === false ? 'irrelevant' : ''}>
              <span className={`mood-dot ${mood.cls}`} title={`Tono: ${mood.label}${n.sentiment !== null ? ` (${n.sentiment.toLocaleString('es-ES')})` : ''}`} />
              <div>
                <a href={n.url} target="_blank" rel="noreferrer">{n.title}</a>
                <div className="muted small">
                  {showCompany && n.company && (
                    <>
                      <button className="link" onClick={() => onOpenCompany?.(n.instrument_id!)}>{n.company}</button>{' · '}
                    </>
                  )}
                  {n.source} · {formatDate(n.published_at)}
                  {n.topic_label && ` · ${n.topic_label}`}
                  {n.relevant === false && ' · la IA cree que no trata de esta empresa'}
                </div>
                {n.summary && n.relevant !== false && <div className="small">{n.summary}</div>}
              </div>
            </li>
          )
        })}
      </ul>
      {hidden > 0 && (
        <button className="link small" onClick={() => setShowIrrelevant((s) => !s)}>
          {showIrrelevant ? 'Ocultar' : 'Mostrar'} {hidden} titulares que la IA considera irrelevantes
        </button>
      )}
    </>
  )
}
