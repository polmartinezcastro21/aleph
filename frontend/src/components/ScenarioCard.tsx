import { useCallback, useEffect, useState } from 'react'
import { Help } from './Help'

type Inputs = { revenue_growth: number; net_margin: number; exit_pe: number }
type Base = { price: number; currency: string; revenue: number; shares: number; net_margin: number | null; period: string | null }
type Result = { revenue: number; earnings: number; future_price: number; fair_value: number; annual_return: number | null; upside: number | null }
type Saved = Inputs & {
  id: number
  name: string
  note: string | null
  years: number
  discount_rate: number
  created_at: string
  base_price: number
  price_change: number | null
  result: Result
  review: { label: string; ok: boolean; text: string }[]
}
type Data = { base: Base | null; presets: Record<'pesimista' | 'base' | 'optimista', Inputs>; saved: Saved[] }

const YEARS = 5
const RATE = 0.09
const pct = (v: number | null | undefined, d = 1) =>
  v === null || v === undefined ? '—' : `${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: d })} %`
const big = (v: number) =>
  Math.abs(v) >= 1e9
    ? `${(v / 1e9).toLocaleString('es-ES', { maximumFractionDigits: 1 })} mil millones`
    : `${(v / 1e6).toLocaleString('es-ES', { maximumFractionDigits: 0 })} millones`

/** El mismo cálculo que el servidor (app/analysis/scenario.py), para verlo al mover los mandos. */
function compute(b: Base, i: Inputs): Result {
  const revenue = b.revenue * (1 + i.revenue_growth) ** YEARS
  const earnings = revenue * i.net_margin
  const future_price = Math.max((earnings * i.exit_pe) / b.shares, 0)
  const fair_value = future_price / (1 + RATE) ** YEARS
  return {
    revenue,
    earnings,
    future_price,
    fair_value,
    annual_return: future_price > 0 ? (future_price / b.price) ** (1 / YEARS) - 1 : null,
    upside: fair_value / b.price - 1,
  }
}

function Slider(props: { label: string; help: string; value: number; min: number; max: number; step: number; pct?: boolean; onChange: (v: number) => void }) {
  const shown = props.pct ? pct(props.value) : props.value.toLocaleString('es-ES', { maximumFractionDigits: 1 })
  return (
    <label className="scenario-slider">
      <span className="small">
        {props.label} <b>{shown}</b>
      </span>
      <input type="range" min={props.min} max={props.max} step={props.step} value={props.value} onChange={(e) => props.onChange(Number(e.target.value))} />
      <span className="muted small">{props.help}</span>
    </label>
  )
}

/** Tu escenario: tus supuestos de ventas, margen y PER → lo que valdría la acción. */
export function ScenarioCard({ instrumentId }: { instrumentId: number }) {
  const [data, setData] = useState<Data | null>(null)
  const [inputs, setInputs] = useState<Inputs | null>(null)
  const [name, setName] = useState('')
  const [note, setNote] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const load = useCallback(() => {
    fetch(`/api/scenarios?instrument_id=${instrumentId}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
      .then((d: Data) => {
        setData(d)
        setInputs((cur) => cur ?? d.presets.base)
      })
      .catch((e) => setError((e as Error).message))
  }, [instrumentId])

  useEffect(load, [load])

  if (error) return null
  if (!data || !inputs) return null
  if (!data.base) return null
  const b = data.base
  const r = compute(b, inputs)
  const money = (v: number) => `${v.toLocaleString('es-ES', { maximumFractionDigits: 2 })} ${b.currency}`
  const set = (k: keyof Inputs) => (v: number) => setInputs({ ...inputs, [k]: v })

  async function save() {
    setSaving(true)
    setError(null)
    try {
      const res = await fetch('/api/scenarios', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ instrument_id: instrumentId, name: name.trim() || 'Mi escenario', note: note.trim() || null, ...inputs }),
      })
      if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? `Error ${res.status}`)
      setName('')
      setNote('')
      load()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  async function remove(id: number) {
    await fetch(`/api/scenarios/${id}`, { method: 'DELETE' })
    load()
  }

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Tu escenario <Help topic="scenarios" /></h2>
          <p className="muted small">
            Pon tus supuestos para los próximos {YEARS} años y mira cuánto valdría. Hoy vende {big(b.revenue)} {b.currency} al año con
            un margen del {pct(b.net_margin)}.
          </p>
        </div>
        <div className="segmented small" role="group" aria-label="Escenarios de partida">
          {(['pesimista', 'base', 'optimista'] as const).map((k) => (
            <button key={k} onClick={() => setInputs(data.presets[k])}>
              {k[0].toUpperCase() + k.slice(1)}
            </button>
          ))}
        </div>
      </div>
      <div className="scenario-grid">
        <div className="scenario-inputs">
          <Slider label="Las ventas crecen al año" help="De media, cada año" value={inputs.revenue_growth} min={-0.1} max={0.3} step={0.005} pct onChange={set('revenue_growth')} />
          <Slider label="Margen neto al final" help="Qué parte de las ventas queda como beneficio" value={inputs.net_margin} min={0} max={0.5} step={0.005} pct onChange={set('net_margin')} />
          <Slider label="PER al final" help="Cuántas veces su beneficio pagará el mercado (la media de la bolsa ronda 15-20)" value={inputs.exit_pe} min={4} max={60} step={0.5} onChange={set('exit_pe')} />
        </div>
        <div className="scenario-result">
          <span className="small muted">Dentro de {YEARS} años</span>
          <b className="macro-value">{money(r.future_price)}</b>
          <span className="small">
            por acción (beneficio de {big(r.earnings)} × PER {inputs.exit_pe.toLocaleString('es-ES')})
          </span>
          <span className="small">
            Comprando hoy a {money(b.price)}: <b className={r.annual_return === null ? '' : r.annual_return >= RATE ? 'good' : r.annual_return < 0 ? 'bad' : ''}>{pct(r.annual_return)} al año</b> (sin contar
            dividendos)
          </span>
          <span className="small">
            Valor de hoy pidiendo un {pct(RATE, 0)} al año: <b>{money(r.fair_value)}</b>{' '}
            <span className={r.upside !== null && r.upside > 0 ? 'good' : 'bad'}>({r.upside !== null && r.upside > 0 ? '+' : ''}{pct(r.upside, 0)})</span>
          </span>
          <p className="small">
            {r.annual_return === null
              ? 'Con estos supuestos la empresa no ganaría dinero.'
              : r.annual_return >= RATE
                ? `Si tu escenario se cumple, ganarías más del ${pct(RATE, 0)} al año que se suele pedir a la bolsa.`
                : r.annual_return >= 0
                  ? `Aunque se cumpla, ganarías menos del ${pct(RATE, 0)} al año que se suele pedir a la bolsa: el precio ya descuenta mucho.`
                  : 'Aunque se cumpla, perderías dinero: el precio ya descuenta un futuro mejor que el tuyo.'}
          </p>
          <div className="scenario-save">
            <input placeholder="Nombre (p. ej. «Si abre en Asia»)" value={name} onChange={(e) => setName(e.target.value)} maxLength={100} />
            <textarea placeholder="Tu tesis en dos líneas: por qué crees que pasará (opcional)" value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} rows={2} />
            <button onClick={save} disabled={saving}>{saving ? 'Guardando…' : 'Guardar escenario'}</button>
          </div>
        </div>
      </div>

      {data.saved.length > 0 && (
        <>
          <h3>Tus escenarios guardados</h3>
          <ul className="scenario-list">
            {data.saved.map((s) => (
              <li key={s.id}>
                <div className="card-head">
                  <div>
                    <b>{s.name}</b>{' '}
                    <span className="muted small">
                      del {new Date(s.created_at).toLocaleDateString('es-ES')} · ventas {pct(s.revenue_growth)} al año, margen {pct(s.net_margin)}, PER{' '}
                      {s.exit_pe.toLocaleString('es-ES')}
                    </span>
                  </div>
                  <button className="link small" onClick={() => remove(s.id)}>Borrar</button>
                </div>
                {s.note && <p className="small">«{s.note}»</p>}
                <p className="small">
                  Valor según este escenario: <b>{money(s.result.fair_value)}</b> · con el precio de hoy, {pct(s.result.annual_return)} al año
                  {s.price_change !== null && (
                    <>
                      {' '}· la acción ha ido un <span className={s.price_change >= 0 ? 'good' : 'bad'}>{s.price_change >= 0 ? '+' : ''}{pct(s.price_change)}</span> desde que lo guardaste
                    </>
                  )}
                </p>
                {s.review.length > 0 ? (
                  <ul className="small">
                    {s.review.map((c) => (
                      <li key={c.label} className={c.ok ? 'good' : 'bad'}>
                        {c.ok ? '✓' : '✕'} {c.label}: {c.text}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted small">Cuando la empresa publique sus próximas cuentas anuales, aquí verás si tu escenario se está cumpliendo.</p>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
