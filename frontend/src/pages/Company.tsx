import { CompanyInsights, PeersTable } from '../components/CompanyInsights'
import { ThesisTest } from '../components/ThesisTest'
import { MoatStars } from '../components/MoatStars'
import { ScenarioCard } from '../components/ScenarioCard'
import { RiskBadge } from '../components/RiskBadge'
import { useEffect, useMemo, useState } from 'react'
import { api, type PricePoint } from '../api'
import {
  analysisApi,
  FACTOR_ORDER,
  formatMetric,
  sectorEs,
  totalScore,
  type CompanyDetail,
  type Definitions,
  type FactorKey,
  type ScoreDetail, type Universe } from '../analysisApi'
import { FollowButton } from '../components/FollowButton'
import { NewsList } from '../components/NewsList'
import { PriceChart } from '../components/PriceChart'
import { formatDate } from '../format'
import { newsApi, type NewsItem } from '../newsApi'
import { Alerts, HistoryCard, ReliabilityCard } from '../components/Reliability'
import { ScorePill } from './Analysis'
import { Help } from '../components/Help'
import { readMetric } from '../help'

const GROUPS: { title: string; metrics: string[] }[] = [
  { title: 'Banco', metrics: ['rote', 'cost_to_income', 'tangible_equity_ratio', 'net_interest_margin', 'nii_growth', 'bank_roa', 'loans_to_assets', 'price_to_tangible_book', 'shareholder_yield'] },
  { title: 'Ahora (últimos trimestres)', metrics: ['revenue_q_yoy', 'net_income_q_yoy', 'pe_ttm', 'fcf_yield_ttm'] },
  { title: 'Previsiones de los analistas', metrics: ['forward_pe', 'eps_growth_next', 'revenue_growth_next', 'eps_revision_30d', 'eps_revision_90d', 'revision_breadth'] },
  { title: 'Valoración', metrics: ['pe', 'ev_to_ebitda', 'price_to_book', 'price_to_sales', 'fcf_yield', 'dividend_yield'] },
  { title: 'Rentabilidad del negocio', metrics: ['roic', 'roe', 'roa', 'gross_margin', 'operating_margin', 'net_margin'] },
  { title: 'Crecimiento', metrics: ['revenue_cagr', 'revenue_growth', 'net_income_growth', 'share_dilution'] },
  { title: 'Deuda y solvencia', metrics: ['net_debt_to_ebitda', 'debt_to_equity', 'interest_coverage', 'current_ratio', 'fcf_to_net_income'] },
  { title: 'Comportamiento del precio', metrics: ['return_6m', 'return_12m', 'volatility_1y', 'max_drawdown_5y'] },
]

const FIVE_YEARS_AGO = (() => {
  const d = new Date()
  d.setFullYear(d.getFullYear() - 5)
  return d.toISOString().slice(0, 10)
})()

const currencySymbol = (c: string) => (c === 'USD' ? '$' : c === 'EUR' ? '€' : c)

export function Company({
  id,
  universe,
  defs,
  weights,
  onBack,
  onOpenPeer,
}: {
  id: number
  universe: Universe
  defs: Definitions | null
  weights: Record<FactorKey, number>
  onBack: () => void
  onOpenPeer: (id: number) => void
}) {
  const [c, setC] = useState<CompanyDetail | null>(null)
  const [prices, setPrices] = useState<PricePoint[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    analysisApi.company(id, universe).then(setC).catch((e: Error) => setError(e.message))
    api.prices(id).then(setPrices).catch(() => setPrices([]))
  }, [id, universe])

  const chartData = useMemo(() => {
    const cut = FIVE_YEARS_AGO
    return prices.filter((p) => p.date >= cut).map((p) => ({ time: p.date, value: Number(p.close) }))
  }, [prices])
  const fullData = useMemo(() => prices.map((p) => ({ time: p.date, value: Number(p.close) })), [prices])

  if (error) return <p className="banner bad">{error}</p>
  if (!c || !defs) return <p className="muted">Cargando ficha…</p>

  const score = totalScore(c.factors, weights)
  const m = (key: string) => formatMetric(c.metrics[key], defs.metrics[key]?.format ?? 'num', c.currency)
  const sym = currencySymbol(c.currency)

  return (
    <div className="stack">
      <button className="link" onClick={onBack}>← Volver al buscador</button>

      <section className="card">
        <div className="card-head">
          <div>
            <h2>
              {c.name} <FollowButton id={c.id} />
            </h2>
            <p className="muted small">
              {c.ticker} · {sectorEs(c.sector)}
              {c.profile.industry && ` · ${c.profile.industry}`}
              {c.country && ` · ${c.country}`}
              {c.profile.employees && ` · ${c.profile.employees.toLocaleString('es-ES')} empleados`}
            </p>
          </div>
          <div className="chart-summary">
            <span className="big">{c.price !== null ? `${formatMetric(c.price, 'num')} ${sym}` : '—'}</span>
            <span className="muted small">Capitalización {m('market_cap')}</span>
            <span className="small">Riesgo <RiskBadge vol={c.metrics['volatility_1y'] as number | null} /></span>
          </div>
        </div>
        <DataQuality c={c} />
        <Alerts alerts={c.alerts} />
        {chartData.length > 0 && <PriceChart data={chartData} full={fullData} />}
        <p className="muted small">Precio de los últimos 5 años.</p>
      </section>

      {c.insights && <CompanyInsights ins={c.insights} currency={c.currency} />}
      {c.thesis && <ThesisTest thesis={c.thesis} />}
      {c.insights && <MoatStars ins={c.insights} currency={c.currency} />}
      <ScenarioCard instrumentId={c.id} />
      {c.peers && <PeersTable peers={c.peers} onOpen={onOpenPeer} />}

      <section className="card">
        <div className="card-head">
          <h2>Puntuación por factores <Help topic="factors" /></h2>
          <span>
            Total con tus pesos: <ScorePill value={score} />
          </span>
        </div>
        <p className="muted small">
          Percentil frente a las {''}empresas de la bolsa española: 100 = la mejor, 0 = la peor. Pasa
          el ratón por cada métrica para ver qué significa.
        </p>
        <div className="factor-grid">
          {FACTOR_ORDER.map((f) => (
            <div key={f} className="factor-card">
              <div className="factor-head">
                <span>{defs.factors[f].label}</span>
                <ScorePill value={c.factor_details[f].score} />
              </div>
              {Object.entries(c.factor_details[f].metrics).map(([metric, pct]) => (
                <div key={metric} className="pct-row" title={defs.metrics[metric]?.help}>
                  <span className="small">{defs.metrics[metric]?.label ?? metric}</span>
                  <span className="pct-bar">
                    <i style={{ width: pct === null ? 0 : `${pct}%` }} />
                  </span>
                  <span className="small num muted">{pct === null ? 'sin dato' : Math.round(pct)}</span>
                </div>
              ))}
            </div>
          ))}
        </div>
      </section>

      <section className="card">
        <h2>Métricas <Help topic="metrics" /></h2>
        <p className="muted small">
          Calculadas por nosotros con las últimas cuentas anuales y el precio actual. "Sector" es la
          mediana de las {c.sector_peers} empresas de su sector.
        </p>
        <div className="metric-groups">
          {GROUPS.filter((g) => g.metrics.some((k) => c.metrics[k] !== null && c.metrics[k] !== undefined)).map((g) => (
            <div key={g.title}>
              <h3>{g.title}</h3>
              <table className="metric-table">
                <tbody>
                  {g.metrics.map((key) => (
                    <tr key={key} className="static">
                      <td>
                        {defs.metrics[key]?.label ?? key}
                        <Help
                          title={defs.metrics[key]?.label ?? key}
                          guide={`m-${key}`}
                          metric={key}
                          text={defs.metrics[key]?.help}
                          reading={readMetric(key, c.metrics[key], c.sector_median[key], defs.metrics[key]?.better,
                            (v) => formatMetric(v, defs.metrics[key]?.format ?? 'num', c.currency))}
                        />
                      </td>
                      <td className="num">{m(key)}</td>
                      <td className="num muted small">
                        sector {formatMetric(c.sector_median[key], defs.metrics[key]?.format ?? 'num')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      </section>

      <HistoryCard c={c} defs={defs} />

      <div className="three-col">
        <ScoreCard
          title="Piotroski F-score"
          subtitle="¿Está mejorando la empresa respecto al año anterior? Un punto por criterio."
          detail={c.piotroski_detail}
          display={c.piotroski_detail.score !== null ? `${c.piotroski_detail.score} / 9` : '—'}
        />
        <ScoreCard
          title="Altman Z-score"
          subtitle="Riesgo de quiebra en los próximos ~2 años."
          detail={c.altman_detail}
          display={c.altman_detail.score !== null ? formatMetric(c.altman_detail.score, 'num') : '—'}
        />
        {c.beneish_detail && (
          <ScoreCard
            title="Beneish M-score"
            subtitle="¿Hay señales de que maquille sus beneficios? Por encima de -1,78 conviene investigar. Es una señal, no una prueba."
            detail={c.beneish_detail}
            display={c.beneish_detail.score !== null ? formatMetric(c.beneish_detail.score, 'num') : '—'}
          />
        )}
      </div>

      <ReliabilityCard c={c} />
      <NewsCard id={id} />
      <AnalystsCard c={c} />
      <InsidersCard c={c} />
      <StatementsCard c={c} />

      {c.profile.summary && (
        <section className="card">
          <h2>A qué se dedica</h2>
          <p className="small">{c.profile.summary}</p>
          <p className="muted small">
            Descripción de Yahoo Finance (en inglés).
            {c.profile.website && (
              <>
                {' '}Web: <a href={c.profile.website} target="_blank" rel="noreferrer">{c.profile.website}</a>
              </>
            )}
          </p>
        </section>
      )}
    </div>
  )
}

function DataQuality({ c }: { c: CompanyDetail }) {
  const q = c.data_quality
  return (
    <div className={`quality quality-${q.level}`}>
      <b>Fiabilidad de los datos: {q.level}</b> ({q.metrics_available} de {q.metrics_total} métricas,
      {' '}{q.years} años de cuentas{q.last_period && `, últimas de ${formatDate(q.last_period)}`})
      {q.notes.length > 0 && (
        <ul>
          {q.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
    </div>
  )
}

function ScoreCard({ title, subtitle, detail, display }: { title: string; subtitle: string; detail: ScoreDetail; display: string }) {
  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>{title}</h2>
          <p className="muted small">{subtitle}</p>
        </div>
        <div className="chart-summary">
          <span className="big">{display}</span>
          {detail.zone && <span className={`small zone-${detail.zone.split(' ')[0]}`}>{detail.zone}</span>}
        </div>
      </div>
      {detail.note && <p className="muted small">{detail.note}</p>}
      <ul className="criteria">
        {detail.criteria.map((cr) => (
          <li key={cr.name} className={cr.passed === null ? 'muted' : cr.passed ? 'good' : 'bad'}>
            <span>{cr.passed === null ? '·' : cr.passed ? '✓' : '✗'}</span> {cr.name}
            <span className="muted small"> — {cr.detail}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}

function AnalystsCard({ c }: { c: CompanyDetail }) {
  const sym = currencySymbol(c.currency)
  const a = c.analysts
  const last = c.analyst_history.at(-1)
  return (
    <section className="card">
      <h2>Analistas <Help topic="analysts" /></h2>
      {!a.analyst_count ? (
        <p className="muted">Ningún analista cubre esta empresa en la fuente de datos.</p>
      ) : (
        <>
          <div className="kpis">
            <div className="kpi">
              <span className="muted small">Analistas</span>
              <span className="kpi-value">{a.analyst_count}</span>
              <span className="muted small">Fiabilidad: {a.coverage_reliability}</span>
            </div>
            <div className="kpi">
              <span className="muted small">Consenso</span>
              <span className="kpi-value">{a.consensus ?? '—'}</span>
              <span className="muted small">
                {a.recommendation_mean !== null && `${formatMetric(a.recommendation_mean, 'num')} (1 = compra fuerte, 5 = venta fuerte)`}
              </span>
            </div>
            <div className="kpi">
              <span className="muted small">Precio objetivo medio</span>
              <span className="kpi-value">{last?.target_mean !== null && last?.target_mean !== undefined ? `${formatMetric(last.target_mean, 'num')} ${sym}` : '—'}</span>
              <span className={`small ${(a.upside ?? 0) >= 0 ? 'good' : 'bad'}`}>
                {a.upside !== null && `${formatMetric(a.upside, 'pct')} desde el precio actual`}
              </span>
            </div>
            <div className="kpi">
              <span className="muted small">Rango de objetivos</span>
              <span className="kpi-value">
                {last?.target_low != null && last?.target_high != null
                  ? `${formatMetric(last.target_low, 'num')}–${formatMetric(last.target_high, 'num')} ${sym}`
                  : '—'}
              </span>
              <span className="muted small">
                {a.target_dispersion !== null && `Discrepancia: ${formatMetric(a.target_dispersion, 'pct')} del objetivo medio`}
              </span>
            </div>
          </div>
          <p className="muted small">
            Ojo: los analistas aciertan bastante menos de lo que parece y suelen ser optimistas. Con
            menos de 3 analistas, el "consenso" es la opinión de una o dos personas. La app guarda una
            foto diaria para que, con el tiempo, veas cómo cambian sus opiniones
            ({c.analyst_history.length} {c.analyst_history.length === 1 ? 'foto' : 'fotos'} hasta ahora).
          </p>
        </>
      )}
      <EstimatesBlock c={c} />
    </section>
  )
}

const KIND_LABEL: Record<string, string> = { compra: '🟢 Compra', venta: '🔴 Venta', recompra: '🔁 Recompra de la empresa', otra: '• Otra' }

/** Compras y ventas de acciones por directivos y consejeros. */
function InsidersCard({ c }: { c: CompanyDetail }) {
  const rows = c.insiders ?? []
  if (!rows.length) return null
  const buys = rows.filter((r) => r.kind === 'compra').length
  const sells = rows.filter((r) => r.kind === 'venta').length
  return (
    <section className="card">
      <h2>Directivos <Help topic="insiders" /></h2>
      <p className="small">
        En el último año: <b className="good">{buys} {buys === 1 ? 'compra' : 'compras'}</b> y{' '}
        <b className="bad">{sells} {sells === 1 ? 'venta' : 'ventas'}</b> de directivos y consejeros
        {rows.some((r) => r.kind === 'recompra') && ', además de recompras de la propia empresa'}.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Quién</th>
              <th>Operación</th>
              <th className="num">Acciones</th>
              <th className="num">Importe</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="static">
                <td>{formatDate(r.date)}</td>
                <td>{r.insider}{r.position && <span className="muted small"> · {r.position}</span>}</td>
                <td title={r.text ?? undefined}>{KIND_LABEL[r.kind]}</td>
                <td className="num">{r.shares !== null ? r.shares.toLocaleString('es-ES', { maximumFractionDigits: 0 }) : '—'}</td>
                <td className="num">{r.value ? formatMetric(r.value, 'eur', c.currency) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Los directivos venden por muchos motivos (impuestos, comprarse una casa…), pero compran por uno: creen que la acción
        va a subir. Por eso las compras son la señal más útil. Fuente: registros oficiales recogidos por Yahoo (CNMV, SEC…).
      </p>
    </section>
  )
}

const pctOrDash = (v: number | null | undefined) => (v === null || v === undefined ? '—' : formatMetric(v, 'pct'))
const fmtDay = (d: string | null | undefined) => (d ? new Date(d).toLocaleDateString('es-ES', { day: 'numeric', month: 'short', year: 'numeric' }) : null)

/** Lo que esperan los analistas, cómo ha cambiado y el calendario de la empresa. */
function EstimatesBlock({ c }: { c: CompanyDetail }) {
  const rows = c.estimates ?? []
  const cal = c.calendar
  const earnings = fmtDay(cal?.next_earnings)
  const exdiv = fmtDay(cal?.ex_dividend_date)
  if (!rows.length && !earnings && !exdiv) return null
  return (
    <>
      <h3>
        Lo que esperan <Help topic="estimates" />
      </h3>
      {(earnings || exdiv) && (
        <p className="small">
          {earnings && <>📅 Próximos resultados: <b>{earnings}</b></>}
          {earnings && exdiv && ' · '}
          {exdiv && <>Fecha sin derecho a dividendo: <b>{exdiv}</b></>}
        </p>
      )}
      {rows.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Ejercicio</th>
                <th className="num">Beneficio por acción</th>
                <th className="num">Crecimiento</th>
                <th className="num">Ventas</th>
                <th className="num">Crecimiento</th>
                <th className="num">Cambio en 30 días</th>
                <th className="num">Cambio en 90 días</th>
                <th className="num">Suben / bajan (30 días)</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const ch = (b: number | null) => (r.eps !== null && b ? (r.eps - b) / Math.abs(b) : null)
                const c30 = ch(r.eps_30d)
                const c90 = ch(r.eps_90d)
                return (
                  <tr key={r.period} className="static">
                    <td>{r.label} <span className="muted small">({r.analysts ?? '?'} analistas)</span></td>
                    <td className="num">{r.eps !== null ? formatMetric(r.eps, 'num') : '—'} {r.currency ?? ''}</td>
                    <td className="num">{pctOrDash(r.eps_growth)}</td>
                    <td className="num">{r.revenue ? formatMetric(r.revenue, 'eur', r.currency ?? undefined) : '—'}</td>
                    <td className="num">{pctOrDash(r.revenue_growth)}</td>
                    <td className={`num ${c30 === null ? '' : c30 > 0.001 ? 'good' : c30 < -0.001 ? 'bad' : ''}`}>{pctOrDash(c30)}</td>
                    <td className={`num ${c90 === null ? '' : c90 > 0.001 ? 'good' : c90 < -0.001 ? 'bad' : ''}`}>{pctOrDash(c90)}</td>
                    <td className="num"><span className="good">▲{r.up_30d ?? 0}</span> / <span className="bad">▼{r.down_30d ?? 0}</span></td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted small">
        Si los analistas van subiendo sus previsiones de beneficio, suele ser buena señal (y al revés). Aleph guarda
        estas previsiones cada día para comprobarlo en el Laboratorio cuando tenga historia suficiente.
      </p>
    </>
  )
}

function StatementsCard({ c }: { c: CompanyDetail }) {
  if (!c.statement_years.length) return null
  const fmt = (v: number | null, concept: string) => {
    if (v === null) return '—'
    if (concept === 'shares') return (v / 1e6).toLocaleString('es-ES', { maximumFractionDigits: 1 }) + ' M'
    return (v / 1e6).toLocaleString('es-ES', { maximumFractionDigits: 1 })
  }
  return (
    <section className="card">
      <h2>Cuentas anuales <Help topic="accounts" /></h2>
      <p className="muted small">
        En millones de {c.profile.financial_currency ?? 'EUR'}. Fuente: Yahoo Finance.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th />
              {c.statement_years.map((y) => (
                <th key={y} className="num">{y.slice(0, 4)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {c.statements.map((s) => (
              <tr key={s.concept} className="static">
                <td>{s.label}</td>
                {s.values.map((v, i) => (
                  <td key={i} className={`num ${v !== null && v < 0 ? 'bad' : ''}`}>{fmt(v, s.concept)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function NewsCard({ id }: { id: number }) {
  const [items, setItems] = useState<NewsItem[] | null>(null)
  useEffect(() => {
    newsApi.company(id).then(setItems).catch(() => setItems([]))
  }, [id])
  if (!items) return null
  const relevant = items.filter((i) => i.relevant)
  const avg = relevant.length ? relevant.reduce((s, i) => s + (i.sentiment ?? 0), 0) / relevant.length : null
  return (
    <section className="card">
      <h2>Noticias (últimos 3 meses) <Help topic="company_news" /></h2>
      <p className="muted small">
        Analizadas por la IA local a partir del titular. Tono medio:{' '}
        {avg === null ? '—' : <b className={avg >= 0.15 ? 'good' : avg <= -0.15 ? 'bad' : ''}>{avg.toLocaleString('es-ES', { maximumFractionDigits: 2 })}</b>}
        {' '}(de -1 a 1) en {relevant.length} noticias relevantes.
      </p>
      <NewsList items={items} />
    </section>
  )
}
