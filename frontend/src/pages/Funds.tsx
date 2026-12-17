import { CompareBar } from './Rankings'
import { RiskBadge } from '../components/RiskBadge'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { formatMetric } from '../analysisApi'
import { LineChart, type LineData } from '../components/LineChart'
import { fundsApi, type Comparison, type FundRow } from '../fundsApi'
import { FundDetail } from './FundDetail'
import { Help } from '../components/Help'
import { AddFund, FundPicks } from '../components/FundPicks'
import { FundSheet, ValuationBadge } from '../components/FundSheet'
import { PortfolioBuilder } from '../components/PortfolioBuilder'
import { FundPortfolios } from '../components/FundPortfolios'
import { realCost } from '../fundCost'

const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined
    ? '—'
    : new Intl.NumberFormat('es-ES', { style: 'percent', maximumFractionDigits: digits, minimumFractionDigits: digits }).format(v)

const sign = (v: number | null | undefined) => (v === null || v === undefined ? '' : v >= 0 ? 'good' : 'bad')

const SERIES_COLORS = ['--accent', '--warn', '--good', '--c4', '--c5', '--c6', '--bad', '--muted']

export function Funds({ fundId, onOpen }: { fundId: number | null; onOpen: (id: number | null) => void }) {
  const [rows, setRows] = useState<FundRow[]>([])
  const [error, setError] = useState<string | null>(null)
  const [category, setCategory] = useState('')
  const [type, setType] = useState<'' | 'fund' | 'etf'>('')
  // La lista completa (126 fondos) se despliega al pedirla o al elegir una categoría.
  const [showAll, setShowAll] = useState(false)
  const [selected, setSelected] = useState<number[]>([])
  const [comparison, setComparison] = useState<Comparison | null>(null)
  const [sheet, setSheet] = useState<number | null>(null)
  const [catGroups, setCatGroups] = useState<Record<string, Record<string, string>>>({})

  const load = () => fundsApi.list().then(setRows).catch((e: Error) => setError(e.message))
  useEffect(() => {
    load()
    fundsApi.groups().then(setCatGroups).catch(() => setCatGroups({}))
  }, [])

  useEffect(() => {
    if (selected.length < 2) return
    fundsApi.compare(selected).then(setComparison).catch((e: Error) => setError(e.message))
  }, [selected])

  const categories = useMemo(() => {
    const seen = new Map<string, string>()
    rows.forEach((r) => seen.set(r.category, r.category_label))
    return [...seen.entries()]
  }, [rows])

  const groups = useMemo(() => {
    const visible = rows
      .filter((r) => !category || r.category === category)
      .filter((r) => !type || (type === 'etf' ? r.is_etf : !r.is_etf))
    const by = new Map<string, FundRow[]>()
    for (const r of visible) by.set(r.category, [...(by.get(r.category) ?? []), r])
    for (const list of by.values()) list.sort((a, b) => (realCost(a, rows) ?? 9) - (realCost(b, rows) ?? 9))
    const order = Object.values(catGroups).flatMap((c) => Object.keys(c))
    return [...by.entries()].sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0]))
  }, [rows, category, type, catGroups])

  const closeSheet = useCallback(() => setSheet(null), [])

  if (fundId !== null) {
    return <FundDetail id={fundId} onBack={() => onOpen(null)} onChanged={load} />
  }

  const toggle = (id: number) =>
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length >= 6 ? s : [...s, id]))

  const names = new Map(rows.map((r) => [r.id, r.name]))

  return (
    <div className="stack">
      {rows.length > 0 && <PortfolioBuilder rows={rows} onOpenSheet={(id) => setSheet(id)} />}
      {rows.length > 0 && <FundPortfolios />}
      {rows.length > 0 && <FundPicks rows={rows} groups={catGroups} onOpen={(id) => setSheet(id)} />}
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Todos los fondos indexados y ETFs ({rows.length}) <Help topic="funds" /></h2>
            <p className="muted small">
              Agrupados por lo que invierten y, dentro de cada grupo, del más barato al más caro según su <b>coste
              real</b> (comisión y costes ocultos). Marca varios para compararlos.
            </p>
          </div>
        </div>
        <div className="filters">
          <select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Categoría">
            <option value="">Todas las categorías</option>
            {Object.entries(catGroups).map(([g, cats]) => (
              <optgroup key={g} label={g}>
                {Object.entries(cats)
                  .filter(([k]) => categories.some(([c]) => c === k))
                  .map(([k, label]) => (
                    <option key={k} value={k}>{label}</option>
                  ))}
              </optgroup>
            ))}
          </select>
          <select value={type} onChange={(e) => setType(e.target.value as typeof type)} aria-label="Tipo">
            <option value="">Fondos y ETFs</option>
            <option value="fund">Solo fondos indexados (traspasables)</option>
            <option value="etf">Solo ETFs</option>
          </select>
        </div>
        {error && <p className="banner bad">{error}</p>}

        {!showAll && !category && (
          <button onClick={() => setShowAll(true)}>Ver los {rows.length} fondos y ETFs, por categorías</button>
        )}
        {(showAll || category) && groups.map(([cat, list]) => (
          <div key={cat} className="fund-group">
            <h3>{list[0].category_label}</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th className="compare-col">
                      Comparar
                      <Help title="Comparar" text="Marca de 2 a 4 fondos o ETFs y pulsa «Comparar» en la barra de abajo. Debajo de la tabla también verás su correlación." />
                    </th>
                    <th>Nombre</th>
                    <th>¿Precio?<Help topic="fund_valuation" /></th>
                    <th className="num">Comisión<Help topic="ter" /></th>
                    <th className="num">1 año</th>
                    <th className="num" title="Rentabilidad anual media de los últimos 3 años">3 años/año</th>
                    <th className="num" title="Rentabilidad anual media de los últimos 5 años">5 años/año</th>
                    <th className="num">Volatilidad<Help topic="volatility" /></th>
                    <th>Riesgo<Help topic="risk_class" /></th>
                    <th className="num">Peor caída<Help topic="max_drawdown" /></th>
                    <th className="num">Sharpe<Help topic="sharpe" /></th>
                    <th className="num">Coste real<Help topic="real_cost" /></th>
                  </tr>
                </thead>
                <tbody>
                  {list.map((r) => {
                    const m = r.metrics
                    return (
                      <tr key={r.id} className="static">
                        <td className="compare-col">
                          <input
                            title="Marcar para comparar"
                            type="checkbox"
                            aria-label={`Comparar ${r.name}`}
                            checked={selected.includes(r.id)}
                            onChange={() => toggle(r.id)}
                          />
                        </td>
                        <td>
                          <button className="link plain" onClick={() => setSheet(r.id)}>{r.name}</button>
                          <button className="sheet-button" onClick={() => setSheet(r.id)} title="Ver su ficha: en qué invierte, si está caro…">Ficha</button>
                          <span className={`badge ${r.is_etf ? 'badge-etf' : ''}`} title={r.is_etf ? 'Se compra en bolsa; al venderlo se pagan impuestos' : 'Se puede traspasar a otro fondo sin pagar impuestos'}>{r.is_etf ? 'ETF' : 'Fondo · traspasable'}</span>
                          <div className="muted small">
                            {r.identity === 'dudoso' && <span title="El ISIN no cuadra del todo con los datos de Yahoo: mira su ficha">⚠ </span>}
                            {r.isin} · {r.index_name}
                            {m.history_start && (
                              <span title="Las métricas solo cubren este periodo: con poca historia, la peor caída o la rentabilidad a 5 años pueden no ser comparables">
                                {' '}· datos desde {m.history_start.slice(0, 4)}
                                {m.history_years < 5 && ' ⓘ'}
                              </span>
                            )}
                          </div>
                        </td>
                        <td><ValuationBadge verdict={r.valuation_verdict} /></td>
                        <td className="num">
                          {r.expense_ratio !== null ? `${r.expense_ratio.toLocaleString('es-ES', { maximumFractionDigits: 2 })} %` : <span className="muted" title="Yahoo no la da: añádela desde la ficha">falta</span>}
                        </td>
                        <td className={`num ${sign(m.return_1y)}`}>{pct(m.return_1y)}</td>
                        <td className={`num ${sign(m.return_3y)}`}>{pct(m.return_3y)}</td>
                        <td className={`num ${sign(m.return_5y)}`}>{pct(m.return_5y)}</td>
                        <td className="num">{pct(m.volatility_3y)}</td>
                        <td><RiskBadge vol={m.volatility_3y} hint={m.risk_sentence ?? undefined} /></td>
                        <td className="num bad">{pct(m.max_drawdown, 0)}</td>
                        <td className="num">{m.sharpe_3y !== null ? formatMetric(m.sharpe_3y, 'num') : '—'}</td>
                        <td className="num" title="Lo que te cuesta al año de verdad: más bajo es mejor">
                          {pct(realCost(r, rows), 2)}
                          {m.benchmark_fit_warning && <span title="El fondo y su referencia se mueven distinto: se usa su comisión"> ⚠</span>}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </section>

      {selected.length > 0 && (
        <section className="card">
          <div className="card-head">
            <h2>Comparar ({selected.length})</h2>
            <div className="inline-edit">
              {selected.length >= 2 && (
                <a className="button-link" href={`#compare?ids=${selected.slice(0, 4).join(',')}`}>Abrir en el Comparador →</a>
              )}
              <button className="link" onClick={() => setSelected([])}>Quitar todos</button>
            </div>
          </div>
          {selected.length < 2 ? (
            <p className="muted">Marca al menos dos para compararlos.</p>
          ) : comparison ? (
            <>
              <Explain ids={selected.slice(0, 4)} />
              <ComparisonView comparison={comparison} ids={selected} names={names} />
            </>
          ) : (
            <p className="muted">Calculando…</p>
          )}
        </section>
      )}
      {sheet !== null && <FundSheet id={sheet} all={rows} onClose={closeSheet} onOpenFull={(id) => { setSheet(null); onOpen(id) }} />}
      <AddFund groups={catGroups} onAdded={(id) => { load(); onOpen(id) }} />
      {selected.length > 0 && (
        <CompareBar ids={selected.slice(0, 4)} names={selected.slice(0, 4).map((id) => names.get(id) ?? '')} onClear={() => setSelected([])} />
      )}
    </div>
  )
}

function ComparisonView({ comparison, ids, names }: { comparison: Comparison; ids: number[]; names: Map<number, string> }) {
  const series: LineData[] = ids
    .filter((id) => comparison.series[id])
    .map((id, i) => ({ name: names.get(id) ?? String(id), color: SERIES_COLORS[i % SERIES_COLORS.length], data: comparison.series[id] }))

  return (
    <>
      <p className="muted small">
        Evolución de 100 € invertidos el {comparison.since} (la primera fecha en que existen todos, como
        mucho hace 5 años).
      </p>
      <LineChart series={series} />
      <h3>Correlación (últimos 3 años) <Help topic="correlation" /></h3>
      <p className="muted small">
        1 = se mueven exactamente igual; 0 = no tienen relación. Dos fondos muy correlacionados (más de
        0,95) aportan poca diversificación juntos: en la práctica estás comprando casi lo mismo.
      </p>
      <div className="table-wrap">
        <table className="corr">
          <thead>
            <tr>
              <th />
              {ids.map((id, i) => (
                <th key={id} className="num" title={names.get(id)}>{i + 1}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ids.map((a, i) => (
              <tr key={a} className="static">
                <td><b>{i + 1}</b> {names.get(a)}</td>
                {ids.map((b) => {
                  const v = comparison.correlation[`${a}-${b}`]
                  const level = v === null || v === undefined ? '' : v > 0.95 ? 'corr-high' : v > 0.8 ? 'corr-mid' : 'corr-low'
                  return (
                    <td key={b} className={`num ${a === b ? 'muted' : level}`}>
                      {v === null || v === undefined ? '—' : v.toLocaleString('es-ES', { maximumFractionDigits: 2, minimumFractionDigits: 2 })}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

/** «Explícame la diferencia»: la IA local compara los fondos marcados con sus datos reales. */
function Explain({ ids }: { ids: number[] }) {
  const [state, setState] = useState<{ key: string; text?: string; error?: string; busy?: boolean } | null>(null)
  const key = ids.join(',')
  const current = state?.key === key ? state : null

  async function ask() {
    setState({ key, busy: true })
    try {
      const r = await fetch('/api/funds/explain', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ids }) })
      const body = await r.json().catch(() => null)
      if (!r.ok) throw new Error(body?.detail ?? `Error ${r.status}`)
      setState({ key, text: body.text })
    } catch (e) {
      setState({ key, error: (e as Error).message })
    }
  }

  return (
    <div className="explain">
      {!current?.text && (
        <button onClick={ask} disabled={current?.busy}>
          {current?.busy ? 'Pensando… (la IA de tu ordenador tarda medio minuto)' : '🤖 Explícame la diferencia'}
        </button>
      )}
      {current?.error && <p className="small bad">{current.error}</p>}
      {current?.text && (
        <div className="explain-text">
          {current.text.split(/\n+/).map((p, i) => (
            <p key={i}>{p}</p>
          ))}
          <p className="muted small">Explicación de la IA local con los datos de Aleph. Puede equivocarse: comprueba las cifras en la tabla.</p>
        </div>
      )}
    </div>
  )
}
