import { useEffect, useMemo, useState } from 'react'
import {
  analysisApi,
  FACTOR_ORDER,
  FACTOR_SHORT,
  formatMetric,
  sectorEs,
  totalScore,
  type Definitions,
  type FactorKey,
  type ScreenerRow, UNIVERSES, type Universe } from '../analysisApi'
import { Company } from './Company'
import { AddCompany } from '../components/AddCompany'
import { Help } from '../components/Help'
import { ScreenBuilder } from '../components/ScreenBuilder'
import { passes, type Rule } from '../screens'

const DEFAULT_WEIGHTS: Record<FactorKey, number> = {
  value: 1,
  quality: 1,
  growth: 1,
  solvency: 1,
  momentum: 1,
  stability: 1,
  revisions: 1,
}

const WEIGHTS_KEY = 'cartera.analysis.weights'

function loadWeights(): Record<FactorKey, number> {
  try {
    const saved = localStorage.getItem(WEIGHTS_KEY)
    return saved ? { ...DEFAULT_WEIGHTS, ...JSON.parse(saved) } : DEFAULT_WEIGHTS
  } catch {
    return DEFAULT_WEIGHTS
  }
}

type SortKey = 'score' | 'name' | 'sector' | string

const COLUMNS: { key: string; label: string; metric?: string }[] = [
  { key: 'market_cap', label: 'Capitalización', metric: 'market_cap' },
  { key: 'pe', label: 'PER', metric: 'pe' },
  { key: 'ev_to_ebitda', label: 'EV/EBITDA', metric: 'ev_to_ebitda' },
  { key: 'dividend_yield', label: 'Dividendo', metric: 'dividend_yield' },
  { key: 'roic', label: 'ROIC', metric: 'roic' },
  { key: 'net_debt_to_ebitda', label: 'Deuda/EBITDA', metric: 'net_debt_to_ebitda' },
  { key: 'return_12m', label: '12 meses', metric: 'return_12m' },
]

const UNIVERSE_KEY = 'cartera.universe'
function loadUniverse(): Universe {
  try {
    const v = localStorage.getItem(UNIVERSE_KEY)
    if (v === 'es' || v === 'eu' || v === 'us') return v
  } catch {
    /* sin almacenamiento */
  }
  return 'es'
}

export function Analysis({ companyId, onOpen }: { companyId: number | null; onOpen: (id: number | null) => void }) {
  const [rows, setRows] = useState<ScreenerRow[]>([])
  const [defs, setDefs] = useState<Definitions | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [sector, setSector] = useState('')
  const [minQuality, setMinQuality] = useState<'baja' | 'media' | 'alta'>('media')
  const [weights, setWeights] = useState(loadWeights)
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: 'score', desc: true })
  const [showWeights, setShowWeights] = useState(false)
  const [hideAlerts, setHideAlerts] = useState(false)
  const [rules, setRules] = useState<Rule[]>([])
  const [universe, setUniverse] = useState<Universe>(loadUniverse)

  useEffect(() => {
    Promise.all([analysisApi.screener(universe), analysisApi.definitions()])
      .then(([r, d]) => {
        setRows(r)
        setDefs(d)
        setError(null)
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false))
    try {
      localStorage.setItem(UNIVERSE_KEY, universe)
    } catch {
      /* sin almacenamiento: no se recuerda el mercado elegido */
    }
  }, [universe])

  useEffect(() => {
    try {
      localStorage.setItem(WEIGHTS_KEY, JSON.stringify(weights))
    } catch {
      /* sin almacenamiento: los pesos no se recuerdan, pero todo funciona */
    }
  }, [weights])

  const sectors = useMemo(
    () => [...new Set(rows.map((r) => r.sector).filter(Boolean) as string[])].sort((a, b) => sectorEs(a).localeCompare(sectorEs(b))),
    [rows],
  )

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase()
    const qualityRank = { baja: 0, media: 1, alta: 2 }
    const list = rows
      .filter((r) => !q || r.name.toLowerCase().includes(q) || r.ticker.toLowerCase().includes(q))
      .filter((r) => !sector || r.sector === sector)
      .filter((r) => qualityRank[r.data_quality.level] >= qualityRank[minQuality])
      .filter((r) => !hideAlerts || r.alerts.length === 0)
      .filter((r) => rules.every((rule) => passes(r, rule)))
      .map((r) => ({ ...r, score: totalScore(r.factors, weights) }))
    const value = (r: (typeof list)[number]): number | string | null => {
      if (sort.key === 'score') return r.score
      if (sort.key === 'name') return r.name
      if (sort.key === 'sector') return sectorEs(r.sector)
      if (sort.key === 'piotroski') return r.piotroski
      if (sort.key === 'analysts') return r.analysts.analyst_count
      if (sort.key === 'alerts') return r.alerts.length
      if (sort.key in r.factors) return r.factors[sort.key as FactorKey]
      return r.metrics[sort.key] ?? null
    }
    return list.sort((a, b) => {
      const va = value(a)
      const vb = value(b)
      if (va === null) return 1 // los que no tienen dato, siempre al final
      if (vb === null) return -1
      const cmp = typeof va === 'string' ? va.localeCompare(vb as string) : va - (vb as number)
      return sort.desc ? -cmp : cmp
    })
  }, [rows, search, sector, minQuality, hideAlerts, rules, weights, sort])

  if (companyId !== null) {
    return <Company id={companyId} universe={universe} defs={defs} weights={weights} onBack={() => onOpen(null)} onOpenPeer={(id) => onOpen(id)} />
  }

  const header = (key: SortKey, label: string, num = true, title?: string) => (
    <th
      key={key}
      className={`sortable ${num ? 'num' : ''} ${sort.key === key ? 'sorted' : ''}`}
      onClick={() => setSort((s) => ({ key, desc: s.key === key ? !s.desc : key !== 'name' && key !== 'sector' }))}
    >
      {label}
      {sort.key === key ? (sort.desc ? ' ↓' : ' ↑') : ''}
      {title && <Help title={label} text={title} />}
    </th>
  )

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>
              Buscador de empresas:{' '}
              <select value={universe} onChange={(e) => { setSector(''); setUniverse(e.target.value as Universe) }} aria-label="Mercado">
                {(Object.keys(UNIVERSES) as Universe[]).map((u) => (
                  <option key={u} value={u}>{UNIVERSES[u]}</option>
                ))}
              </select>
            </h2>
            <p className="muted small">
              {visible.length} de {rows.length} empresas. Las puntuaciones son percentiles (0–100) frente
              al resto: 80 significa "mejor que el 80 % de las empresas". No son recomendaciones.
            </p>
          </div>
          <button onClick={() => setShowWeights((s) => !s)}>
            {showWeights ? 'Ocultar pesos' : 'Ajustar pesos'}
          </button>
        </div>
        <AddCompany
          onAdded={(id) => {
            setUniverse('mine')
            onOpen(id)
          }}
        />

        {showWeights && defs && (
          <div className="weights">
            <p className="muted small full">
              ¿Qué te importa más? La puntuación total es la media de los factores con estos pesos
              (0 = no cuenta).
            </p>
            {FACTOR_ORDER.map((f) => (
              <label key={f} title={`Métricas: ${defs.factors[f].metrics.map((m) => defs.metrics[m]?.label ?? m).join(', ')}`}>
                <span>
                  {defs.factors[f].label} <b>{weights[f]}</b>
                </span>
                <input
                  type="range"
                  min={0}
                  max={3}
                  step={1}
                  value={weights[f]}
                  onChange={(e) => setWeights((w) => ({ ...w, [f]: Number(e.target.value) }))}
                />
              </label>
            ))}
            <button className="link" onClick={() => setWeights(DEFAULT_WEIGHTS)}>
              Restablecer
            </button>
          </div>
        )}

        <div className="filters">
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Buscar empresa o ticker" aria-label="Buscar" />
          <select value={sector} onChange={(e) => setSector(e.target.value)} aria-label="Sector">
            <option value="">Todos los sectores</option>
            {sectors.map((s) => (
              <option key={s} value={s}>{sectorEs(s)}</option>
            ))}
          </select>
          <select value={minQuality} onChange={(e) => setMinQuality(e.target.value as typeof minQuality)} aria-label="Calidad de datos">
            <option value="baja">Todas (también con pocos datos)</option>
            <option value="media">Datos suficientes</option>
            <option value="alta">Solo datos completos</option>
          </select>
          <label className="check">
            <input type="checkbox" checked={hideAlerts} onChange={(e) => setHideAlerts(e.target.checked)} />
            Ocultar empresas con alertas
          </label>
        </div>
        {defs && <ScreenBuilder defs={defs} rows={rows} universe={universe} rules={rules} onRules={setRules} matching={visible.length} />}

        {error && <p className="banner bad">{error}</p>}
        {loading && <p className="muted">Analizando empresas…</p>}

        {!loading && (
          <div className="table-wrap">
            <table className="screener">
              <thead>
                <tr>
                  {header('name', 'Empresa', false)}
                  {header('sector', 'Sector', false)}
                  {header('score', 'Puntuación', true, 'Media ponderada de los factores')}
                  <th>Factores</th>
                  <th className="num">Valor justo<Help topic="fair_value" /></th>
                  <th>Salud<Help topic="health" /></th>
                  <th>Foso<Help topic="moat" /></th>
                  {COLUMNS.map((c) => header(c.key, c.label, true, c.metric && defs ? defs.metrics[c.metric]?.help : undefined))}
                  {header('piotroski', 'Piotroski', true, defs?.metrics.piotroski.help)}
                  {header('analysts', 'Analistas', true, 'Número de analistas y potencial hasta su precio objetivo medio')}
                  {header('alerts', 'Alertas', true, 'Señales a revisar: riesgo de quiebra, posible maquillaje contable, datos que no cuadran…')}
                </tr>
              </thead>
              <tbody>
                {visible.map((r) => (
                  <tr key={r.id} onClick={() => onOpen(r.id)}>
                    <td>
                      <span className="company-name">{r.name}</span>
                      <span className="muted small mono"> {r.ticker.replace('.MC', '')}</span>
                      {r.data_quality.level === 'baja' && <span className="badge" title="Pocos datos: el análisis es poco fiable">pocos datos</span>}
                    </td>
                    <td className="muted small">{sectorEs(r.sector)}</td>
                    <td className="num"><ScorePill value={r.score} /></td>
                    <td><FactorBars factors={r.factors} /></td>
                    <td className={`num ${r.fair_upside === null ? '' : r.fair_upside > 0.2 ? 'good' : r.fair_upside < -0.2 ? 'bad' : ''}`}>
                      {r.fair_upside === null ? '—' : `${r.fair_upside > 0 ? '+' : ''}${formatMetric(r.fair_upside, 'pct')}`}
                    </td>
                    <td>{r.health ? `${r.health}/5` : '—'}</td>
                    <td className="small" title={r.stars ? `${r.stars} de 5 estrellas` : undefined}>
                      {r.moat === 'amplio' ? 'Amplio' : r.moat === 'estrecho' ? 'Estrecho' : r.moat === 'ninguno' ? <span className="muted">No</span> : '—'}
                      {r.stars ? <span className="stars-mini"> {'★'.repeat(r.stars)}</span> : null}
                    </td>
                    {COLUMNS.map((c) => (
                      <td key={c.key} className="num">
                        {formatMetric(r.metrics[c.key], defs?.metrics[c.metric!]?.format ?? 'num')}
                      </td>
                    ))}
                    <td className="num">{r.piotroski ?? '—'}</td>
                    <td className="num">
                      {r.analysts.analyst_count ? (
                        <>
                          {r.analysts.analyst_count}
                          {r.analysts.upside !== null && (
                            <span className={`small ${r.analysts.upside >= 0 ? 'good' : 'bad'}`}>
                              {' '}({formatMetric(r.analysts.upside, 'pct')})
                            </span>
                          )}
                        </>
                      ) : (
                        <span className="muted">—</span>
                      )}
                    </td>
                    <td className="num" title={r.alerts.join('\n')}>
                      {r.alerts.length ? <span className="alert-count">⚠ {r.alerts.length}</span> : <span className="muted">—</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}

export function ScorePill({ value }: { value: number | null }) {
  if (value === null) return <span className="muted">—</span>
  const level = value >= 66 ? 'high' : value >= 33 ? 'mid' : 'low'
  return <span className={`score score-${level}`}>{Math.round(value)}</span>
}

export function FactorBars({ factors }: { factors: Record<FactorKey, number | null> }) {
  return (
    <div className="factor-bars" aria-label="Factores">
      {FACTOR_ORDER.map((f) => (
        <span key={f} title={`${FACTOR_SHORT[f]}: ${factors[f] === null ? 'sin datos' : Math.round(factors[f]!)}`}>
          <i style={{ height: factors[f] === null ? '2px' : `${Math.max(factors[f]!, 4) * 0.22}px` }} className={factors[f] === null ? 'none' : ''} />
        </span>
      ))}
    </div>
  )
}
