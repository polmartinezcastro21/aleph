import { RiskBadge } from '../components/RiskBadge'
import { useEffect, useMemo, useState } from 'react'
import { formatMetric } from '../analysisApi'
import { LineChart, type LineData } from '../components/LineChart'
import { fundsApi, type Comparison, type FundRow } from '../fundsApi'
import { FundDetail } from './FundDetail'

const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined
    ? '—'
    : new Intl.NumberFormat('es-ES', { style: 'percent', maximumFractionDigits: digits, minimumFractionDigits: digits }).format(v)

const sign = (v: number | null | undefined) => (v === null || v === undefined ? '' : v >= 0 ? 'good' : 'bad')

export const SERIES_COLORS = ['--accent', '--warn', '--good', '--c4', '--c5', '--c6', '--bad', '--muted']

export function Funds({ fundId, onOpen }: { fundId: number | null; onOpen: (id: number | null) => void }) {
  const [rows, setRows] = useState<FundRow[]>([])
  const [error, setError] = useState<string | null>(null)
  const [category, setCategory] = useState('')
  const [type, setType] = useState<'' | 'fund' | 'etf'>('')
  const [selected, setSelected] = useState<number[]>([])
  const [comparison, setComparison] = useState<Comparison | null>(null)

  const load = () => fundsApi.list().then(setRows).catch((e: Error) => setError(e.message))
  useEffect(() => {
    load()
  }, [])

  useEffect(() => {
    if (selected.length < 2) {
      setComparison(null)
      return
    }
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
    for (const list of by.values()) list.sort((a, b) => (b.metrics.tracking_difference ?? -9) - (a.metrics.tracking_difference ?? -9))
    return [...by.entries()]
  }, [rows, category, type])

  if (fundId !== null) {
    return <FundDetail id={fundId} onBack={() => onOpen(null)} onChanged={load} />
  }

  const toggle = (id: number) =>
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length >= 6 ? s : [...s, id]))

  const names = new Map(rows.map((r) => [r.id, r.name]))

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Fondos indexados y ETFs</h2>
            <p className="muted small">
              Agrupados por lo que invierten. Dentro de cada grupo, ordenados por su <b>coste real</b>:
              cuánto rinden al año más o menos que el ETF que copia su índice (incluye la comisión y
              todos los costes ocultos). Marca varios para compararlos.
            </p>
          </div>
        </div>
        <div className="filters">
          <select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Categoría">
            <option value="">Todas las categorías</option>
            {categories.map(([k, label]) => (
              <option key={k} value={k}>{label}</option>
            ))}
          </select>
          <select value={type} onChange={(e) => setType(e.target.value as typeof type)} aria-label="Tipo">
            <option value="">Fondos y ETFs</option>
            <option value="fund">Solo fondos</option>
            <option value="etf">Solo ETFs</option>
          </select>
        </div>
        {error && <p className="banner bad">{error}</p>}

        {groups.map(([cat, list]) => (
          <div key={cat} className="fund-group">
            <h3>{list[0].category_label}</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th />
                    <th>Nombre</th>
                    <th className="num" title="Comisión anual (TER) según el folleto">Comisión</th>
                    <th className="num">1 año</th>
                    <th className="num" title="Rentabilidad anual media de los últimos 3 años">3 años/año</th>
                    <th className="num" title="Rentabilidad anual media de los últimos 5 años">5 años/año</th>
                    <th className="num" title="Cuánto se mueve el precio (últimos 3 años)">Volatilidad</th>
                    <th title="Nivel de riesgo del 1 al 7, como en el folleto (KID)">Riesgo</th>
                    <th className="num" title="La mayor caída desde un máximo en todo su histórico">Peor caída</th>
                    <th className="num" title="Rentabilidad extra sobre el tipo del BCE por unidad de riesgo (3 años)">Sharpe</th>
                    <th className="num" title="Rentabilidad anual frente al ETF de referencia: el coste real">Coste real</th>
                  </tr>
                </thead>
                <tbody>
                  {list.map((r) => {
                    const m = r.metrics
                    return (
                      <tr key={r.id} className="static">
                        <td>
                          <input
                            type="checkbox"
                            aria-label={`Comparar ${r.name}`}
                            checked={selected.includes(r.id)}
                            onChange={() => toggle(r.id)}
                          />
                        </td>
                        <td>
                          <button className="link plain" onClick={() => onOpen(r.id)}>{r.name}</button>
                          <span className={`badge ${r.is_etf ? 'badge-etf' : ''}`}>{r.is_etf ? 'ETF' : 'Fondo'}</span>
                          <div className="muted small">
                            {r.isin} · {r.index_name}
                            {m.history_start && (
                              <span title="Las métricas solo cubren este periodo: con poca historia, la peor caída o la rentabilidad a 5 años pueden no ser comparables">
                                {' '}· datos desde {m.history_start.slice(0, 4)}
                                {m.history_years < 5 && ' ⓘ'}
                              </span>
                            )}
                          </div>
                        </td>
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
                        <td className={`num ${sign(m.tracking_difference)}`}>
                          {r.benchmark_id === null || r.id === r.benchmark_id ? (
                            <span className="muted small">referencia</span>
                          ) : (
                            <>
                              {m.tracking_difference !== null ? pct(m.tracking_difference, 2) : '—'}
                              {m.benchmark_fit_warning && <span title="El fondo y su referencia se mueven distinto: esta comparación no es fiable"> ⚠</span>}
                            </>
                          )}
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
            <button className="link" onClick={() => setSelected([])}>Quitar todos</button>
          </div>
          {selected.length < 2 ? (
            <p className="muted">Marca al menos dos para compararlos.</p>
          ) : comparison ? (
            <ComparisonView comparison={comparison} ids={selected} names={names} />
          ) : (
            <p className="muted">Calculando…</p>
          )}
        </section>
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
      <h3>Correlación (últimos 3 años)</h3>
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
