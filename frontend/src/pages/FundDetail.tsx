import { RiskBadge } from '../components/RiskBadge'
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { FollowButton } from '../components/FollowButton'
import { LineChart } from '../components/LineChart'
import { formatDate } from '../format'
import { ASSET_LABEL, fundsApi, SECTOR_LABEL, type FundDetail as Detail } from '../fundsApi'
import { Help } from '../components/Help'

const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined
    ? '—'
    : new Intl.NumberFormat('es-ES', { style: 'percent', maximumFractionDigits: digits, minimumFractionDigits: digits }).format(v)
const eur = (v: number) => new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 }).format(v)
const sign = (v: number | null | undefined) => (v === null || v === undefined ? '' : v >= 0 ? 'good' : 'bad')

export function FundDetail({ id, onBack, onChanged }: { id: number; onBack: () => void; onChanged: () => void }) {
  const [f, setF] = useState<Detail | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = () => fundsApi.detail(id).then(setF).catch((e: Error) => setError(e.message))
  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  if (error) return <p className="banner bad">{error}</p>
  if (!f) return <p className="muted">Cargando…</p>
  const m = f.metrics

  const chart = [{ name: f.name, color: '--accent', data: f.chart.fund }]
  if (f.chart.benchmark && f.benchmark_id !== f.id) {
    chart.push({ name: `Referencia: ${f.benchmark_name}`, color: '--muted', data: f.chart.benchmark })
  }
  const years = Object.keys(f.calendar_years).sort().reverse()

  return (
    <div className="stack">
      <button className="link" onClick={onBack}>← Volver a fondos</button>

      <section className="card">
        <div className="card-head">
          <div>
            <h2>
              {f.name} <FollowButton id={f.id} />
            </h2>
            <p className="muted small">
              {f.is_etf ? 'ETF' : 'Fondo indexado'} · {f.isin} · {f.category_label} · índice {f.index_name}
              {f.family && ` · ${f.family}`}
              {f.inception && ` · desde ${formatDate(f.inception)}`}
            </p>
          </div>
          {f.morningstar_rating && (
            <span className="muted small" title="Valoración de Morningstar (1 a 5 estrellas) según la fuente">
              Morningstar {'★'.repeat(f.morningstar_rating)}{'☆'.repeat(5 - f.morningstar_rating)}
            </span>
          )}
        </div>
        <div className="kpis">
          <Kpi label="Rentabilidad 1 año" value={pct(m.return_1y)} cls={sign(m.return_1y)} />
          <Kpi label="3 años (anual)" value={pct(m.return_3y)} cls={sign(m.return_3y)} />
          <Kpi label="5 años (anual)" value={pct(m.return_5y)} cls={sign(m.return_5y)} />
          <Kpi label="Volatilidad 3 años" value={pct(m.volatility_3y)} hint={m.risk_class ? `Riesgo ${m.risk_class}/7` : undefined} />
          <Kpi label="Peor caída" value={pct(m.max_drawdown, 0)} cls="bad"
            hint={f.drawdown ? `${formatDate(f.drawdown.peak)} → ${formatDate(f.drawdown.trough)}${f.drawdown.recovered ? `, recuperado en ${formatDate(f.drawdown.recovered)}` : ', aún sin recuperar'}` : undefined} />
          <Kpi label="Sharpe 3 años" value={m.sharpe_3y !== null ? m.sharpe_3y.toLocaleString('es-ES', { maximumFractionDigits: 2 }) : '—'}
            hint={`Sobre el tipo del BCE (media ${pct(f.risk_free_3y)})`} />
        </div>
        {m.risk_sentence && (
          <p className="small">
            <RiskBadge vol={m.volatility_3y} /> <b>Qué esperar:</b> {m.risk_sentence}{' '}
            <span className="muted">Referencia con los últimos 3 años, no una predicción.</span>
          </p>
        )}
        <LineChart series={chart} />
        <p className="muted small">
          Evolución de 100 € (últimos 5 años o desde que hay datos). Precios ajustados: incluyen los
          dividendos reinvertidos.
        </p>
      </section>

      <div className="two-col">
        <CostCard f={f} onSaved={() => { load(); onChanged() }} />
        <section className="card">
          <h2>Año a año <Help topic="fund_years" /></h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Año</th>
                  <th className="num">Este fondo</th>
                  {f.benchmark_id !== f.id && <th className="num">Referencia</th>}
                  {f.benchmark_id !== f.id && <th className="num">Diferencia</th>}
                </tr>
              </thead>
              <tbody>
                {years.map((y) => {
                  const a = f.calendar_years[y]
                  const b = f.benchmark_calendar_years[y]
                  return (
                    <tr key={y} className="static">
                      <td>{y}{Number(y) === new Date().getFullYear() && <span className="muted small"> (en curso)</span>}</td>
                      <td className={`num ${sign(a)}`}>{pct(a)}</td>
                      {f.benchmark_id !== f.id && <td className="num muted">{pct(b)}</td>}
                      {f.benchmark_id !== f.id && <td className={`num ${b !== undefined ? sign(a - b) : ''}`}>{b !== undefined ? pct(a - b, 2) : '—'}</td>}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <div className="two-col">
        <Composition title="Sectores" data={f.sectors} labels={SECTOR_LABEL} />
        <section className="card">
          <h2>Principales posiciones <Help topic="fund_holdings" /></h2>
          {f.top_holdings?.length ? (
            <table>
              <tbody>
                {f.top_holdings.map((h) => (
                  <tr key={h.symbol} className="static">
                    <td>{h.name}</td>
                    <td className="num">{pct(h.weight, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="muted">La fuente no da las posiciones de este fondo.</p>
          )}
          <Composition title="Tipo de activo" data={f.asset_classes} labels={ASSET_LABEL} inline />
        </section>
      </div>
    </div>
  )
}

function Kpi({ label, value, hint, cls }: { label: string; value: string; hint?: string; cls?: string }) {
  return (
    <div className="kpi">
      <span className="muted small">{label}</span>
      <span className={`kpi-value ${cls ?? ''}`}>{value}</span>
      {hint && <span className="muted small">{hint}</span>}
    </div>
  )
}

function Composition({ title, data, labels, inline }: { title: string; data: Record<string, number | null> | null; labels: Record<string, string>; inline?: boolean }) {
  const entries = Object.entries(data ?? {})
    .filter(([, v]) => v !== null && v > 0.001)
    .sort((a, b) => (b[1] ?? 0) - (a[1] ?? 0)) as [string, number][]
  const body = entries.length ? (
    <div className="bars">
      {entries.map(([k, v]) => (
        <div key={k} className="bar-row">
          <span className="small">{labels[k] ?? k}</span>
          <span className="pct-bar"><i style={{ width: `${Math.min(v * 100, 100)}%` }} /></span>
          <span className="small num">{pct(v)}</span>
        </div>
      ))}
    </div>
  ) : (
    <p className="muted">Sin datos.</p>
  )
  if (inline) {
    return (
      <>
        <h3>{title}</h3>
        {body}
      </>
    )
  }
  return (
    <section className="card">
      <h2>{title}</h2>
      {body}
    </section>
  )
}

function CostCard({ f, onSaved }: { f: Detail; onSaved: () => void }) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState('')
  const [source, setSource] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [amount, setAmount] = useState(10000)
  const [years, setYears] = useState(25)
  const [altTer, setAltTer] = useState(1.5)

  const ter = f.expense_ratio
  const growth = 0.07 // rentabilidad bruta supuesta, antes de comisiones
  const sim = useMemo(() => {
    if (ter === null) return null
    const mine = amount * (1 + growth - ter / 100) ** years
    const alt = amount * (1 + growth - altTer / 100) ** years
    return { mine, alt, diff: mine - alt }
  }, [ter, amount, years, altTer])

  async function save(e: FormEvent) {
    e.preventDefault()
    try {
      await fundsApi.setExpenseRatio(f.id, Number(value.replace(',', '.')), source)
      setEditing(false)
      setError(null)
      onSaved()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <section className="card">
      <h2>Costes <Help topic="costs" /></h2>
      <div className="kpis">
        <div className="kpi">
          <span className="muted small">Comisión anual (TER)</span>
          <span className="kpi-value">{ter !== null ? `${ter.toLocaleString('es-ES', { maximumFractionDigits: 2 })} %` : '—'}</span>
          <span className="muted small">{f.expense_ratio_source ? `Fuente: ${f.expense_ratio_source}` : 'La fuente no la da'}</span>
        </div>
        <div className="kpi">
          <span className="muted small">Diferencia con su referencia</span>
          <span className={`kpi-value ${sign(f.metrics.tracking_difference)}`}>
            {f.benchmark_id === f.id ? '—' : pct(f.metrics.tracking_difference, 2)}
          </span>
          <span className="muted small">
            {f.benchmark_id === f.id ? 'Es el ETF de referencia de su grupo' : `al año, frente a ${f.benchmark_name}`}
          </span>
        </div>
      </div>
      {f.metrics.benchmark_fit_warning && (
        <p className="small warn">
          ⚠ Este fondo y su referencia se mueven de forma bastante distinta (correlación{' '}
          {f.metrics.tracking_correlation?.toLocaleString('es-ES', { maximumFractionDigits: 2 })}): puede
          que no copien el mismo índice, así que el coste real no es fiable.
        </p>
      )}
      <p className="muted small">
        El <b>coste real</b> es lo que el fondo rinde al año más o menos que un ETF que copia el mismo
        índice. Incluye la comisión y otros costes que no aparecen en ella. Si es positivo, el fondo lo
        ha hecho algo mejor (a veces pasa por diferencias en cómo tributan los dividendos). El
        "tracking error" ({pct(f.metrics.tracking_error)}) sale inflado con datos gratuitos porque el
        fondo y el ETF cierran a horas distintas: úsalo solo para comparar fondos del mismo grupo.
      </p>

      {!editing ? (
        <button className="link" onClick={() => { setEditing(true); setValue(ter?.toString() ?? ''); setSource('') }}>
          {ter === null ? 'Añadir la comisión del folleto' : 'Corregir la comisión'}
        </button>
      ) : (
        <form className="form-row" onSubmit={save}>
          <input value={value} onChange={(e) => setValue(e.target.value)} placeholder="Comisión en % (p. ej. 0,12)" aria-label="Comisión" inputMode="decimal" required />
          <input value={source} onChange={(e) => setSource(e.target.value)} placeholder="Fuente (p. ej. KID de oct. 2026)" aria-label="Fuente" required />
          <button type="submit">Guardar</button>
          <button type="button" onClick={() => setEditing(false)}>Cancelar</button>
          {error && <p className="small bad full">{error}</p>}
        </form>
      )}

      {sim && (
        <>
          <h3>¿Cuánto cuesta la comisión con el tiempo?</h3>
          <div className="sim">
            <label>Inviertes <input type="number" min={100} step={1000} value={amount} onChange={(e) => setAmount(Number(e.target.value) || 0)} /> €</label>
            <label>durante <input type="number" min={1} max={50} value={years} onChange={(e) => setYears(Number(e.target.value) || 1)} /> años</label>
            <label>frente a un fondo con <input type="number" min={0} max={3} step={0.1} value={altTer} onChange={(e) => setAltTer(Number(e.target.value) || 0)} /> % de comisión</label>
          </div>
          <p className="small">
            Suponiendo un 7 % anual antes de comisiones: con este fondo tendrías <b>{eur(sim.mine)}</b>; con el
            otro, <b>{eur(sim.alt)}</b>. Diferencia: <b className={sign(sim.diff)}>{eur(sim.diff)}</b>.
          </p>
          <p className="muted small">Es una simulación con una rentabilidad fija inventada: sirve para ver el efecto de la comisión, no para predecir.</p>
        </>
      )}
    </section>
  )
}
