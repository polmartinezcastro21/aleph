import { useEffect, useState } from 'react'
import { Help } from '../components/Help'
import { formatMoney } from '../format'

type Event = { date: string; kind: 'resultados' | 'dividendo'; instrument_id: number; name: string; ticker: string; mine: boolean; held: boolean }
type Dividend = { instrument_id: number; name: string; ticker: string; currency: string; quantity: number; per_share: number; annual: number; ex_dividend_date: string | null }
type Calendar = { events: Event[]; dividends: Dividend[]; annual_total_eur: number }

// La fecha de hoy se lee una vez al abrir la app (no en cada repintado).
const TODAY = new Date().toISOString().slice(0, 10)
const day = (d: string) => new Date(d).toLocaleDateString('es-ES', { weekday: 'short', day: 'numeric', month: 'short' })

/** Calendario: próximos resultados y dividendos, y cuánto cobrarás en dividendos. */
export function CalendarPage({ onOpen }: { onOpen: (id: number) => void }) {
  const [data, setData] = useState<Calendar | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [onlyMine, setOnlyMine] = useState(false)

  useEffect(() => {
    fetch('/api/calendar?days=60')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
      .then(setData)
      .catch((e) => setError((e as Error).message))
  }, [])

  if (error) return <p className="banner bad">{error}</p>
  if (!data) return <p className="muted">Cargando…</p>

  const events = data.events.filter((e) => !onlyMine || e.mine)
  const byDay = new Map<string, Event[]>()
  for (const e of events) byDay.set(e.date, [...(byDay.get(e.date) ?? []), e])

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Próximos 60 días <Help topic="calendar" /></h2>
            <p className="muted small">Presentaciones de resultados y fechas sin derecho a dividendo de las empresas que sigue Aleph.</p>
          </div>
          <label className="small">
            <input type="checkbox" checked={onlyMine} onChange={(e) => setOnlyMine(e.target.checked)} /> Solo lo que tengo o sigo
          </label>
        </div>
        {events.length === 0 ? (
          <p className="muted">
            {onlyMine ? 'Nada de lo que tienes o sigues tiene fechas en los próximos 60 días.' : 'No hay fechas conocidas en los próximos 60 días.'}
          </p>
        ) : (
          <div className="agenda">
            {[...byDay.entries()].map(([d, list]) => (
              <div key={d} className={`agenda-day ${d < TODAY ? 'past' : ''}`}>
                <div className="agenda-date">{day(d)}</div>
                <ul>
                  {list.map((e) => (
                    <li key={`${e.kind}-${e.instrument_id}`}>
                      <span className={`agenda-kind ${e.kind}`}>{e.kind === 'resultados' ? '📊 Resultados' : '💶 Dividendo'}</span>
                      <button className="link" onClick={() => onOpen(e.instrument_id)}>{e.name}</button>
                      {e.held ? <span className="kind-badge">la tienes</span> : e.mine ? <span className="kind-badge">la sigues</span> : null}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
        <p className="muted small">
          «Fecha sin derecho a dividendo»: para cobrar el próximo dividendo hay que tener la acción antes de ese día. Las fechas
          pueden cambiar: confírmalas en la web de la empresa.
        </p>
      </section>

      <section className="card">
        <h2>Tus dividendos previstos <Help topic="dividend_forecast" /></h2>
        {data.dividends.length === 0 ? (
          <p className="muted">
            Ninguna de tus inversiones reales paga dividendo (los fondos y ETFs de acumulación los reinvierten dentro, sin
            repartirlos).
          </p>
        ) : (
          <>
            <p className="tile-figure">
              Unos {formatMoney(data.annual_total_eur)} al año antes de impuestos
            </p>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Inversión</th>
                    <th className="num">Participaciones</th>
                    <th className="num">Dividendo por acción</th>
                    <th className="num">Al año</th>
                    <th>Próxima fecha sin derecho</th>
                  </tr>
                </thead>
                <tbody>
                  {data.dividends.map((r) => (
                    <tr key={r.instrument_id} className="static">
                      <td>{r.name}</td>
                      <td className="num">{r.quantity.toLocaleString('es-ES', { maximumFractionDigits: 4 })}</td>
                      <td className="num">{r.per_share.toLocaleString('es-ES', { maximumFractionDigits: 3 })} {r.currency}</td>
                      <td className="num">{r.annual.toLocaleString('es-ES', { maximumFractionDigits: 2 })} {r.currency}</td>
                      <td>{r.ex_dividend_date ? day(r.ex_dividend_date) : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted small">
              Estimación con el dividendo anual que publica cada empresa y lo que tienes hoy. En España te retienen un 19 % al
              cobrarlo (y los extranjeros pueden retener otra parte en su país).
            </p>
          </>
        )}
      </section>
    </div>
  )
}
