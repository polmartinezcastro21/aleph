import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { api, type Instrument, type Portfolio } from '../api'
import { LineChart, type LineData } from '../components/LineChart'
import { Goals } from '../components/Goals'
import { RiskBadge } from '../components/RiskBadge'
import { planningApi, type Move, type PlanState, type SimInput, type SimResult, type Source } from '../planningApi'
import { Help } from '../components/Help'

const eur = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 }).format(v)
const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? '—' : new Intl.NumberFormat('es-ES', { style: 'percent', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v)

const THIS_YEAR = new Date().getFullYear()
const volText = (v: number) => `volatilidad ${(v * 100).toFixed(1).replace('.', ',')} %`

export function Planning() {
  const [portfolios, setPortfolios] = useState<Portfolio[]>([])
  const [pid, setPid] = useState<number | null>(null)
  const [instruments, setInstruments] = useState<Instrument[]>([])

  useEffect(() => {
    api.portfolios().then((p) => {
      setPortfolios(p)
      setPid((x) => x ?? p[0]?.id ?? null)
    })
    // Para el reparto objetivo tienen sentido sobre todo fondos y ETFs (y alguna acción).
    api.instruments().then((list) => setInstruments(list.filter((i) => i.type !== 'index')))
  }, [])

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Planificación <Help topic="planning" /></h2>
            <p className="muted small">
              Decide qué parte de tu dinero quieres en cada fondo, mira cuánto te has desviado y calcula
              cómo repartir cada aportación para volver a tu objetivo <b>sin vender</b> (en España, vender
              tributa).
            </p>
          </div>
          {portfolios.length > 0 && (
            <select value={pid ?? ''} onChange={(e) => setPid(Number(e.target.value))} aria-label="Cartera">
              {portfolios.map((p) => (
                <option key={p.id} value={p.id}>{p.name}{p.kind === 'practice' ? ' (práctica)' : ''}</option>
              ))}
            </select>
          )}
        </div>
        {!portfolios.length && <p className="muted">Crea primero una cartera en la pestaña Carteras.</p>}
        {pid !== null && <TargetsEditor key={pid} pid={pid} instruments={instruments} />}
      </section>
      <Goals portfolios={portfolios} />
      <Simulator />
    </div>
  )
}

function TargetsEditor({ pid, instruments }: { pid: number; instruments: Instrument[] }) {
  const [plan, setPlan] = useState<PlanState | null>(null)
  const [draft, setDraft] = useState<{ instrument_id: number; percent: string }[]>([])
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const load = () =>
    planningApi.plan(pid).then((p) => {
      setPlan(p)
      setDraft(p.rows.filter((r) => r.target > 0).map((r) => ({ instrument_id: r.instrument_id, percent: String(Math.round(r.target * 1000) / 10) })))
    })
  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pid])

  const draftSum = draft.reduce((s, d) => s + (Number(d.percent.replace(',', '.')) || 0), 0)

  async function save(e: FormEvent) {
    e.preventDefault()
    try {
      const p = await planningApi.setTargets(
        pid,
        draft.filter((d) => d.instrument_id && Number(d.percent.replace(',', '.')) > 0).map((d) => ({ instrument_id: d.instrument_id, percent: Number(d.percent.replace(',', '.')) })),
      )
      setPlan(p)
      setEditing(false)
      setError(null)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  if (!plan) return <p className="muted">Cargando…</p>
  const hasTarget = plan.target_sum > 0

  return (
    <>
      <h3>Reparto actual frente al objetivo <Help topic="allocation" /></h3>
      {plan.rows.length === 0 ? (
        <p className="muted">Esta cartera está vacía y no tiene objetivo.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Instrumento</th>
                <th className="num">Valor</th>
                <th className="num">Peso actual</th>
                <th className="num">Objetivo</th>
                <th>Desviación</th>
              </tr>
            </thead>
            <tbody>
              {plan.rows.map((r) => (
                <tr key={r.instrument_id} className="static">
                  <td>{r.name}</td>
                  <td className="num">{eur(r.value)}</td>
                  <td className="num">{pct(r.weight)}</td>
                  <td className="num">{pct(r.target)}</td>
                  <td>
                    <div className="drift">
                      <i className={r.drift >= 0 ? 'over' : 'under'} style={{ width: `${Math.min(Math.abs(r.drift) * 250, 50)}%` }} />
                      <span className="small">{r.drift >= 0 ? '+' : ''}{(r.drift * 100).toLocaleString('es-ES', { maximumFractionDigits: 1 })} pp</span>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {hasTarget && (
        <>
        <p className={`small ${plan.max_drift > 0.05 ? 'warn' : 'muted'}`}>
          Mayor desviación: {(plan.max_drift * 100).toLocaleString('es-ES', { maximumFractionDigits: 1 })} puntos.
          {plan.max_drift > 0.05 ? ' Más de 5 puntos: conviene usar las próximas aportaciones para corregirlo.' : ' Dentro de lo razonable.'}
        </p>
        {(plan.risk_now || plan.risk_target) && (
          <p className="small">
            <b>Riesgo:</b>{' '}
            {plan.risk_now && (
              <>ahora <RiskBadge vol={plan.risk_now.volatility} /> ({volText(plan.risk_now.volatility)})</>
            )}
            {plan.risk_now && plan.risk_target && ' · '}
            {plan.risk_target && (
              <>con tu reparto objetivo <RiskBadge vol={plan.risk_target.volatility} /> ({volText(plan.risk_target.volatility)})</>
            )}
            {plan.risk_target && <span className="muted"> {plan.risk_target.sentence}</span>}
          </p>
        )}
        </>
      )}

      {!editing ? (
        <button className="link" onClick={() => setEditing(true)}>{hasTarget ? 'Cambiar el reparto objetivo' : 'Definir el reparto objetivo'}</button>
      ) : (
        <form onSubmit={save} className="targets-form">
          {draft.map((d, i) => (
            <div key={i} className="form-row">
              <select value={d.instrument_id || ''} onChange={(e) => setDraft((x) => x.map((y, j) => (j === i ? { ...y, instrument_id: Number(e.target.value) } : y)))} aria-label="Instrumento">
                <option value="">Elige un fondo o ETF…</option>
                {instruments.map((inst) => <option key={inst.id} value={inst.id}>{inst.name}</option>)}
              </select>
              <input value={d.percent} onChange={(e) => setDraft((x) => x.map((y, j) => (j === i ? { ...y, percent: e.target.value } : y)))} inputMode="decimal" aria-label="Porcentaje" style={{ maxWidth: 90 }} />
              <span className="small muted">%</span>
              <button type="button" className="link bad" onClick={() => setDraft((x) => x.filter((_, j) => j !== i))}>Quitar</button>
            </div>
          ))}
          <div className="form-row">
            <button type="button" onClick={() => setDraft((x) => [...x, { instrument_id: 0, percent: '' }])}>+ Añadir</button>
            <span className={`small ${Math.abs(draftSum - 100) < 0.05 ? 'good' : 'warn'}`}>Suma: {draftSum.toLocaleString('es-ES', { maximumFractionDigits: 1 })} % {Math.abs(draftSum - 100) < 0.05 ? '✓' : '(debe sumar 100 %)'}</span>
            <button type="submit" disabled={draftSum > 100.01}>Guardar</button>
            <button type="button" onClick={() => setEditing(false)}>Cancelar</button>
          </div>
          {error && <p className="small bad">{error}</p>}
        </form>
      )}

      {Math.abs(plan.target_sum - 1) < 0.001 && <ContributionCalc pid={pid} />}
    </>
  )
}

function ContributionCalc({ pid }: { pid: number }) {
  const [amount, setAmount] = useState('500')
  const [allowSells, setAllowSells] = useState(false)
  const [moves, setMoves] = useState<Move[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function calc(e: FormEvent) {
    e.preventDefault()
    try {
      setMoves((await planningApi.contribution(pid, Number(amount.replace(',', '.')) || 0, allowSells)).moves)
      setError(null)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <>
      <h3>¿Cómo reparto mi aportación? <Help topic="contribution" /></h3>
      <form className="form-row" onSubmit={calc}>
        <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" aria-label="Aportación" style={{ maxWidth: 140 }} />
        <span className="small muted">€</span>
        <label className="check"><input type="checkbox" checked={allowSells} onChange={(e) => setAllowSells(e.target.checked)} /> Permitir ventas (rebalanceo completo)</label>
        <button type="submit">Calcular</button>
      </form>
      {error && <p className="small bad">{error}</p>}
      {moves && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Instrumento</th>
                <th className="num">Comprar / vender</th>
                <th className="num">Peso antes</th>
                <th className="num">Peso después</th>
                <th className="num">Objetivo</th>
              </tr>
            </thead>
            <tbody>
              {moves.map((m) => (
                <tr key={m.instrument_id} className="static">
                  <td>{m.name}</td>
                  <td className={`num ${m.amount < -0.5 ? 'bad' : m.amount > 0.5 ? 'good' : 'muted'}`}>
                    {Math.abs(m.amount) < 0.5 ? '—' : `${m.amount > 0 ? 'Comprar' : 'Vender'} ${eur(Math.abs(m.amount))}`}
                  </td>
                  <td className="num">{pct(m.weight_before)}</td>
                  <td className="num">{pct(m.weight_after)}</td>
                  <td className="num">{pct(m.target)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {allowSells && <p className="small warn">Ojo: vender tributa. Entre fondos, en España se puede hacer un <b>traspaso</b> sin pagar impuestos.</p>}
        </div>
      )}
    </>
  )
}

function Simulator() {
  const [sources, setSources] = useState<Source[]>([])
  const [input, setInput] = useState<SimInput>({ index_id: 0, initial: 1000, monthly: 300, years: 20, annual_increase: 0.02, equity_share: 0.8, bond_return: 0.025, bond_volatility: 0.05, costs: 0.002, inflation: 0.02, goal: 100000 })
  const [result, setResult] = useState<SimResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    planningApi.sources().then((s) => {
      setSources(s)
      // Por defecto, el índice mundial (más prudente que EE. UU. solo).
      const world = s.find((x) => x.name.includes('MSCI World')) ?? s[0]
      if (world) setInput((i) => ({ ...i, index_id: world.id }))
    })
  }, [])

  const set = <K extends keyof SimInput>(k: K, v: SimInput[K]) => setInput((i) => ({ ...i, [k]: v }))
  const source = sources.find((s) => s.id === input.index_id)

  async function run(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      setResult(await planningApi.simulate(input))
      setError(null)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const series = useMemo<LineData[]>(() => {
    if (!result) return []
    const y0 = THIS_YEAR
    const t = (i: number) => `${y0 + result.years[i]}-12-31`
    const line = (p: string) => result.percentiles_real[p].map((v, i) => ({ time: t(i), value: v }))
    return [
      { name: 'Caso bueno (1 de cada 10 acaba mejor)', color: '--good', data: line('90') },
      { name: 'Caso normal (mediana)', color: '--accent', data: line('50') },
      { name: 'Caso malo (1 de cada 10 acaba peor)', color: '--bad', data: line('10') },
      { name: 'Dinero aportado (sin descontar inflación)', color: '--muted', dashed: true, data: result.contributed.map((v, i) => ({ time: t(i), value: v })) },
    ]
  }, [result])

  const last = (p: string) => (result ? result.percentiles_real[p][result.percentiles_real[p].length - 1] : null)

  return (
    <section className="card">
      <h2>Simulador: ¿cuánto podría tener? <Help topic="simulator" /></h2>
      <p className="muted small">
        Simula 3.000 futuros posibles encadenando trozos de 12 meses del pasado real del índice que elijas
        (así las crisis entran enteras). La parte de bonos se simula con la rentabilidad y el riesgo que
        indiques. Resultados en <b>euros de hoy</b> (descontada la inflación). No es una predicción: es el
        abanico de lo que podría pasar si el futuro se pareciera al pasado.
      </p>
      <form className="sim-grid" onSubmit={run}>
        <label>Dinero inicial (€)<input type="number" min={0} step={100} value={input.initial} onChange={(e) => set('initial', Number(e.target.value))} /></label>
        <label>Aportación mensual (€)<input type="number" min={0} step={50} value={input.monthly} onChange={(e) => set('monthly', Number(e.target.value))} /></label>
        <label>Años<input type="number" min={1} max={60} value={input.years} onChange={(e) => set('years', Number(e.target.value))} /></label>
        <label>Subir la aportación cada año (%)<input type="number" min={0} max={20} step={0.5} value={input.annual_increase * 100} onChange={(e) => set('annual_increase', Number(e.target.value) / 100)} /></label>
        <label>En bolsa (%) — el resto en bonos<input type="number" min={0} max={100} step={5} value={Math.round(input.equity_share * 100)} onChange={(e) => set('equity_share', Number(e.target.value) / 100)} /></label>
        <label>Historia de la bolsa
          <select value={input.index_id} onChange={(e) => set('index_id', Number(e.target.value))}>
            {sources.map((s) => <option key={s.id} value={s.id}>{s.name} ({pct(s.annual_return)}/año)</option>)}
          </select>
        </label>
        <label>Bonos: rentabilidad anual (%)<input type="number" step={0.5} value={input.bond_return * 100} onChange={(e) => set('bond_return', Number(e.target.value) / 100)} /></label>
        <label>Comisiones anuales (%)<input type="number" min={0} max={5} step={0.05} value={input.costs * 100} onChange={(e) => set('costs', Number(e.target.value) / 100)} /></label>
        <label>Inflación (%)<input type="number" min={0} max={20} step={0.5} value={input.inflation * 100} onChange={(e) => set('inflation', Number(e.target.value) / 100)} /></label>
        <label>Objetivo (€ de hoy)<input type="number" min={0} step={10000} value={input.goal ?? 0} onChange={(e) => set('goal', Number(e.target.value) || null)} /></label>
        <div className="sim-submit"><button type="submit" disabled={busy || !input.index_id}>{busy ? 'Simulando…' : 'Simular'}</button></div>
      </form>
      {source && (
        <p className="muted small">
          {source.name}: {source.years} años de historia, {pct(source.annual_return)} al año de media
          compuesta, {source.with_dividends ? 'con dividendos' : 'sin dividendos (más pesimista)'}, en {source.currency}.
          {source.name.includes('S&P') && source.with_dividends && ' Ojo: 1988-2026 fue una época excepcional para la bolsa de EE. UU.; usarla sola da un futuro optimista.'}
        </p>
      )}
      {error && <p className="banner bad">{error}</p>}
      {result && (
        <>
          <div className="kpis">
            <div className="kpi"><span className="muted small">Aportarás</span><span className="kpi-value">{eur(result.contributed[result.contributed.length - 1])}</span></div>
            <div className="kpi"><span className="muted small">Caso malo</span><span className="kpi-value bad">{eur(last('10'))}</span><span className="muted small">1 de cada 10 acaba peor</span></div>
            <div className="kpi"><span className="muted small">Caso normal</span><span className="kpi-value">{eur(last('50'))}</span><span className="muted small">la mitad acaba por encima</span></div>
            <div className="kpi"><span className="muted small">Caso bueno</span><span className="kpi-value good">{eur(last('90'))}</span><span className="muted small">1 de cada 10 acaba mejor</span></div>
            {result.prob_goal !== null && <div className="kpi"><span className="muted small">Llegar a {eur(input.goal)}</span><span className="kpi-value">{pct(result.prob_goal, 0)}</span><span className="muted small">de los futuros</span></div>}
          </div>
          <LineChart series={series} />
          <p className="small">
            En algún momento del camino, lo normal es ver una caída de un <b>{pct(-result.median_worst_drawdown, 0)}</b> desde
            el máximo: saber que pasa ayuda a no vender por miedo. Probabilidad de acabar con menos de lo
            aportado: <b>{pct(result.prob_loss)}</b>.
          </p>
        </>
      )}
    </section>
  )
}
