import { useEffect, useMemo, useState } from 'react'
import { analysisApi, type Definitions } from '../analysisApi'
import { DIRECTION_LABEL, ESSENTIALS, METRIC_ESSENTIALS } from '../essentials'
import { GUIDE_GROUPS, HELP, WHERE, type HelpTopic } from '../help'

type Item = { id: string; title: string; what: string; how?: string; points?: string[]; where?: string }

/** Qué entrada pide la dirección (#guide?t=fair_value). */
function target(): string | null {
  return new URLSearchParams(window.location.hash.split('?')[1] ?? '').get('t')
}

const normalize = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

/** Guía de Aleph: qué es cada sección y cada número, cómo se lee y dónde está. */
export function GuidePage() {
  const [defs, setDefs] = useState<Definitions | null>(null)
  const [query, setQuery] = useState('')
  const [focus, setFocus] = useState(target)

  useEffect(() => {
    analysisApi.definitions().then(setDefs).catch(() => setDefs(null))
    const onHash = () => setFocus(target())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const groups = useMemo(() => {
    const out: { title: string; items: Item[] }[] = GUIDE_GROUPS.map((g) => ({
      title: g.title,
      items: g.topics.map((t: HelpTopic) => ({ id: t, ...HELP[t], where: WHERE[t] })),
    }))
    if (defs) {
      out.push({
        title: 'Métricas de empresas',
        items: Object.entries(defs.metrics).map(([key, m]) => ({
          id: `m-${key}`,
          title: m.label,
          what: m.help,
          where: 'Empresas → abre una empresa → Métricas (y columnas del buscador)',
        })),
      })
    }
    const q = normalize(query.trim())
    if (!q) return out
    return out
      .map((g) => ({
        ...g,
        items: g.items.filter((i) => normalize([i.title, i.what, i.how ?? '', ...(i.points ?? [])].join(' ')).includes(q)),
      }))
      .filter((g) => g.items.length)
  }, [defs, query])

  // Al llegar desde un «?», baja hasta su explicación.
  useEffect(() => {
    if (!focus) return
    const el = document.getElementById(`guia-${focus}`)
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [focus, groups])

  return (
    <div className="stack">
      <section className="card">
        <h2>Guía de Aleph</h2>
        <p className="muted small">
          Qué significa cada sección y cada número, cómo interpretarlo y dónde encontrarlo. Los botones «?» de toda la
          app traen aquí con «Ver en la guía».
        </p>
        <input
          className="guide-search"
          type="search"
          placeholder="Busca un término: PER, volatilidad, traspaso, valor justo…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Buscar en la guía"
        />
        <nav className="guide-index" aria-label="Índice de la guía">
          {groups.map((g) => (
            <a key={g.title} href={`#guide?t=${g.items[0]?.id ?? ''}`}>
              {g.title}
            </a>
          ))}
        </nav>
      </section>

      {groups.length === 0 && <p className="muted">No hay nada con «{query}».</p>}
      {groups.map((g) => (
        <section key={g.title} className="card">
          <h2>{g.title}</h2>
          <div className="guide-items">
            {g.items.map((i) => (
              <article key={i.id} id={`guia-${i.id}`} className={`guide-item ${focus === i.id ? 'focus' : ''}`}>
                <h3>{i.title}</h3>
                {(() => {
                  const e = i.id.startsWith('m-') ? METRIC_ESSENTIALS[i.id.slice(2)] : ESSENTIALS[i.id]
                  return e ? (
                    <>
                      <p className="help-simple">{e.simple}</p>
                      {e.better && (
                        <p className={`help-dir ${e.better}`}>
                          <b>{DIRECTION_LABEL[e.better]}</b>
                          {e.betterNote && <span> · {e.betterNote}</span>}
                        </p>
                      )}
                      {e.example && <p className="help-example"><b>Ejemplo: </b>{e.example}</p>}
                    </>
                  ) : null
                })()}
                <p className={i.id.startsWith('m-') || ESSENTIALS[i.id] ? 'muted' : ''}>{i.what}</p>
                {i.how && (
                  <p>
                    <b>Cómo leerlo: </b>
                    {i.how}
                  </p>
                )}
                {i.points && (
                  <ul>
                    {i.points.map((p) => (
                      <li key={p}>{p}</li>
                    ))}
                  </ul>
                )}
                {i.where && <p className="muted small">📍 {i.where}</p>}
              </article>
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}
