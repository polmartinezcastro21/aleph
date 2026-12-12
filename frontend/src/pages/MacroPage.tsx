import { useCallback, useEffect, useMemo, useState } from 'react'
import { Help } from '../components/Help'
import { LineChart } from '../components/LineChart'

type Point = { time: string; value: number }
type Series = {
  key: string
  label: string
  group: string
  unit: string
  meaning: string
  higher: 'good' | 'bad' | null
  change_is_points: boolean
  value: number | null
  date: string | null
  change_1m: number | null
  change_1y: number | null
  history: Point[]
}
type Reading = { title: string; tone: 'good' | 'warn' | 'bad' | 'neutral'; text: string }
type Panel = { groups: Record<string, string>; series: Series[]; readings: Reading[]; updated: string | null }

const RANGES = { '1 año': 1, '5 años': 5, '10 años': 10 } as const
type Range = keyof typeof RANGES
// La fecha de hoy se lee una vez al abrir la app (no en cada repintado).
const TODAY = new Date().toISOString().slice(0, 10)
const THIS_YEAR = Number(TODAY.slice(0, 4))

function value(s: Series) {
  if (s.value === null) return '—'
  const digits = s.unit === '%' ? 2 : s.key === 'eurusd' ? 4 : s.value < 100 ? 2 : 0
  const n = s.value.toLocaleString('es-ES', { minimumFractionDigits: digits, maximumFractionDigits: digits })
  return s.unit === '%' ? `${n} %` : s.unit === 'pts' ? n : `${n} ${s.unit}`
}

function change(s: Series, v: number | null) {
  if (v === null) return { text: '—', cls: '' }
  const text = s.change_is_points
    ? `${v > 0 ? '+' : ''}${v.toLocaleString('es-ES', { maximumFractionDigits: 2 })} pts`
    : `${v > 0 ? '+' : ''}${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: 1 })} %`
  const up = v > 0
  const cls = !s.higher || Math.abs(v) < 1e-9 ? '' : (up && s.higher === 'good') || (!up && s.higher === 'bad') ? 'good' : 'bad'
  return { text, cls }
}

const day = (d: string | null) => (d ? new Date(d).toLocaleDateString('es-ES', { day: 'numeric', month: 'short', year: 'numeric' }) : '')

/** Panel macro: tipos, inflación, empleo y mercados, con lo que significan para ti. */
export function MacroPage() {
  const [data, setData] = useState<Panel | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [range, setRange] = useState<Range>('5 años')
  const [open, setOpen] = useState<string | null>(null)

  const load = useCallback(async () => {
    const r = await fetch('/api/macro')
    if (!r.ok) throw new Error(`Error ${r.status}`)
    return (await r.json()) as Panel
  }, [])

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const r = await fetch('/api/macro/refresh', { method: 'POST' })
      if (!r.ok) throw new Error(`Error ${r.status}`)
      setData(await load())
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }, [load])

  useEffect(() => {
    load()
      .then((p) => {
        setData(p)
        // La primera vez no hay datos: se descargan solos.
        if (!p.series.some((s) => s.value !== null)) refresh()
      })
      .catch((e) => setError((e as Error).message))
  }, [load, refresh])

  const since = useMemo(() => `${THIS_YEAR - RANGES[range]}${TODAY.slice(4)}`, [range])

  if (error) return <p className="banner bad">{error}</p>
  if (!data) return <p className="muted">Cargando…</p>
  const empty = !data.series.some((s) => s.value !== null)

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>El tiempo que hace en la economía <Help topic="macro" /></h2>
            <p className="muted small">
              Datos oficiales del BCE, Eurostat y la Reserva Federal, y precios de mercado.{' '}
              {data.updated && `Último dato: ${day(data.updated)}.`} Se actualizan solos cada día.
            </p>
          </div>
          <button onClick={refresh} disabled={loading}>
            {loading ? 'Descargando…' : 'Actualizar ahora'}
          </button>
        </div>
        {empty ? (
          <p className="muted">{loading ? 'Descargando 10 años de datos (tarda alrededor de un minuto la primera vez)…' : 'Todavía no hay datos.'}</p>
        ) : (
          <div className="macro-readings">
            {data.readings.map((r) => (
              <div key={r.title} className={`macro-reading ${r.tone}`}>
                <b>{r.title}</b>
                <p className="small">{r.text}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      {!empty &&
        Object.entries(data.groups).map(([g, title]) => (
          <section key={g} className="card">
            <div className="card-head">
              <h2>{title}</h2>
              {g === 'tipos' && (
                <div className="segmented small" role="group" aria-label="Periodo de los gráficos">
                  {(Object.keys(RANGES) as Range[]).map((r) => (
                    <button key={r} className={r === range ? 'active' : ''} onClick={() => setRange(r)}>
                      {r}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div className="macro-grid">
              {data.series
                .filter((s) => s.group === g)
                .map((s) => {
                  const m = change(s, s.change_1m)
                  const y = change(s, s.change_1y)
                  const isOpen = open === s.key
                  return (
                    <div key={s.key} className={`macro-tile ${isOpen ? 'open' : ''}`}>
                      <button className="macro-tile-head" onClick={() => setOpen(isOpen ? null : s.key)} aria-expanded={isOpen}>
                        <span className="small muted">{s.label}</span>
                        <b className="macro-value">{value(s)}</b>
                        <span className="small">
                          <span className={m.cls}>{m.text}</span> en un mes · <span className={y.cls}>{y.text}</span> en un año
                        </span>
                        <span className="small muted">{day(s.date)}</span>
                      </button>
                      {s.history.length > 1 && (
                        <LineChart
                          height={isOpen ? 220 : 90}
                          series={[{ name: s.label, color: '--accent', data: s.history.filter((p) => p.time >= since) }]}
                        />
                      )}
                      {isOpen && <p className="small">{s.meaning}</p>}
                    </div>
                  )
                })}
            </div>
          </section>
        ))}
      {!empty && (
        <p className="muted small">
          Pulsa un dato para ampliar su gráfico y ver qué significa. El periodo de los gráficos se elige arriba, en «Tipos de
          interés». Ningún dato macro dice cuándo comprar o vender: sirven para entender el entorno.
        </p>
      )}
    </div>
  )
}
