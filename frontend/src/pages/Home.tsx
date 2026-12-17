import { useEffect, useState, type ReactNode } from 'react'
import { api, type Portfolio, type Summary } from '../api'
import { Help } from '../components/Help'
import {
  CompaniesArt,
  ExpensesArt,
  FundsArt,
  GoalsArt,
  HeroArt,
  PortfoliosArt,
  RankingsArt,
  TaxArt,
} from '../components/Illustrations'
import { LineChart } from '../components/LineChart'
import { isExpert } from '../menu'
import { RiskBadge } from '../components/RiskBadge'
import { expensesApi, type ExpensesSummary } from '../expensesApi'
import type { HelpTopic } from '../help'
import { formatDate, formatMoney, formatPercent } from '../format'
import { goalsApi, type Goal } from '../planningApi'
import { PROFILES, rankingsApi, score, type Asset } from '../rankingsApi'

const eur = formatMoney
const sign = (n: number) => (n > 0 ? 'good' : n < 0 ? 'bad' : '')
// La fecha se lee una vez al abrir la app (no en cada repintado).
const NOW = new Date()
const THIS_MONTH = NOW.toISOString().slice(0, 7)
const HOUR = NOW.getHours()
// En el modo sencillo no salen las tarjetas de elegir acciones.
const EXPERT = isExpert()

type Holding = { portfolio: Portfolio; summary: Summary }
type HomeStatus = {
  net_worth: number
  has_wealth: boolean
  wealth_history: { time: string; value: number }[]
  investments: number
  change_today: number
  change_today_pct: number | null
  movers: { id: number; name: string; type: string; pct: number; eur: number; date: string }[]
  market: { key: string; label: string; value: number; date: string; change: number }[]
  alerts: { id: number; title: string; severity: 'grave' | 'aviso'; instrument_id: number | null }[]
}
// La campaña de la renta (abril a junio): solo entonces se destaca Impuestos.
const TAX_SEASON = NOW.getMonth() >= 3 && NOW.getMonth() <= 5
const pct = (v: number) => `${v > 0 ? '+' : ''}${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: 2, minimumFractionDigits: 1 })} %`
const money = (v: number) => `${v > 0 ? '+' : ''}${eur(v)}`

/** Una tarjeta de apartado: dibujo, título con su «?» y lo que hay ahora (sin definiciones). */
function Tile(props: { href?: string; title: string; topic: HelpTopic; art: ReactNode; children: ReactNode; wide?: boolean }) {
  const body = (
    <>
      <div className="tile-art">{props.art}</div>
      <div className="tile-body">
        <h2>
          {props.title} <Help topic={props.topic} />
        </h2>
        {props.children}
      </div>
    </>
  )
  const cls = `tile ${props.wide ? 'wide' : ''}`
  return props.href ? <a className={cls} href={props.href}>{body}</a> : <div className={cls}>{body}</div>
}

/** Inicio: lo importante de un vistazo y la puerta a cada apartado. */
export function Home({ name }: { name: string }) {
  const [holdings, setHoldings] = useState<Holding[] | null>(null)
  const [goals, setGoals] = useState<Goal[]>([])
  const [spending, setSpending] = useState<ExpensesSummary | null>(null)
  const [assets, setAssets] = useState<Asset[] | null>(null)
  const [live, setLive] = useState<{ enabled: boolean; last_run: string | null; new_news: number; refreshed: string[] } | null>(null)
  const [status, setStatus] = useState<HomeStatus | null>(null)
  const [excel, setExcel] = useState<{ enabled: boolean; path?: string; updated_at?: string | null } | null>(null)

  useEffect(() => {
    api
      .portfolios()
      .then(async (list) => {
        const real = list.filter((p) => p.kind === 'real' && p.transaction_count > 0)
        const sums = await Promise.all(real.map((p) => api.summary(p.id)))
        setHoldings(real.map((p, i) => ({ portfolio: p, summary: sums[i] })))
      })
      .catch(() => setHoldings([]))
    fetch('/api/home')
      .then((r) => (r.ok ? r.json() : null))
      .then(setStatus)
      .catch(() => setStatus(null))
    goalsApi.list().then(setGoals).catch(() => setGoals([]))
    expensesApi.summary(THIS_MONTH).then(setSpending).catch(() => setSpending(null))
    // Al abrir la app se importan los extractos nuevos de la carpeta vigilada (en silencio).
    fetch('/api/bank/scan', { method: 'POST' }).catch(() => {})
    fetch('/api/export/excel/status')
      .then((r) => (r.ok ? r.json() : null))
      .then(setExcel)
      .catch(() => setExcel(null))
    rankingsApi.assets().then(setAssets).catch(() => setAssets([]))
    fetch('/api/live')
      .then((r) => (r.ok ? r.json() : null))
      .then(setLive)
      .catch(() => setLive(null))
  }, [])

  const total = holdings?.reduce((s, h) => s + h.summary.value, 0) ?? 0
  const invested = holdings?.reduce((s, h) => s + h.summary.invested, 0) ?? 0
  const gain = total - invested
  const main = holdings?.slice().sort((a, b) => b.summary.value - a.summary.value)[0]
  const hello = HOUR < 14 ? 'Buenos días' : HOUR < 21 ? 'Buenas tardes' : 'Buenas noches'

  const stocks = assets?.filter((a) => a.kind === 'stock' && a.data_quality !== 'baja') ?? []
  const funds = assets?.filter((a) => a.kind !== 'stock') ?? []
  const topOf = (pool: Asset[], id: string) => {
    const s = score(pool, PROFILES.find((p) => p.id === id)!.weights)
    const best = [...s.entries()].sort((x, y) => y[1].score - x[1].score)[0]
    return pool.find((a) => a.id === best?.[0])
  }
  const topBalanced = assets?.length ? topOf(assets.filter((a) => a.data_quality !== 'baja'), 'balanced') : undefined
  const topFund = funds.length ? topOf(funds, 'balanced') : undefined
  const goal = goals[0]

  return (
    <div className="home">
      <section className="home-hero">
        <div className="hero-text">
          <p className="hero-hello">{hello}, {name.split(' ')[0]}</p>
          {holdings === null ? (
            <p className="muted">Cargando…</p>
          ) : holdings.length === 0 ? (
            <>
              <h1>Empieza por tu cartera</h1>
              <p className="muted">Apunta tus compras o importa el extracto de MyInvestor y aquí verás cuánto tienes.</p>
              <a className="button-link primary" href="#portfolios">Crear mi cartera</a>
            </>
          ) : (
            <>
              <p className="muted small">{status?.has_wealth ? 'Tu patrimonio neto' : 'Tienes invertido'}</p>
              <h1 className="hero-number">{eur(status?.has_wealth ? status.net_worth : total)}</h1>
              {status && status.change_today_pct !== null && (
                <p className="hero-today">
                  Hoy <b className={sign(status.change_today)}>{money(status.change_today)}</b>{' '}
                  <span className={sign(status.change_today)}>({pct(status.change_today_pct)})</span>
                </p>
              )}
              <p className="hero-sub">
                <span className={sign(gain)}>{gain >= 0 ? '+' : ''}{eur(gain)}</span>
                <span className="muted"> sobre {eur(invested)} aportados</span>
                {main?.summary.twr_annual !== null && main?.summary.twr_annual !== undefined && (
                  <span className="muted"> · {formatPercent(main.summary.twr_annual)} al año</span>
                )}
              </p>
              {main?.summary.risk && (
                <p className="small muted">
                  Riesgo de {main.portfolio.name}: <RiskBadge vol={main.summary.risk.volatility} /> {main.summary.risk.word}
                </p>
              )}
            </>
          )}
        </div>
        <div className="hero-side">
          {status?.has_wealth && status.wealth_history.length > 1 ? (
            <div className="hero-chart">
              <LineChart height={140} series={[{ name: 'Patrimonio', color: '--accent', data: status.wealth_history }]} />
            </div>
          ) : (
            <HeroArt />
          )}
          {live?.enabled && (
            <p className="live-badge" title="Mientras Aleph está abierta, busca noticias cada hora y pone al día los datos de las empresas que salen en ellas.">
              <span className="live-dot" />
              {live.last_run
                ? `Al día · revisado a las ${new Date(live.last_run).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })}${live.new_news ? ` · ${live.new_news} noticias nuevas` : ''}`
                : 'Buscando noticias en segundo plano…'}
            </p>
          )}
        </div>
      </section>

      {status && (status.movers.length > 0 || status.market.length > 0 || status.alerts.length > 0) && (
        <section className="today">
          {status.movers.length > 0 && (
            <div className="today-card">
              <h2>Tus inversiones, hoy</h2>
              <ul>
                {status.movers.map((m) => (
                  <li key={m.id}>
                    <a href={m.type === 'stock' ? `#analysis/${m.id}` : `#funds/${m.id}`}>{m.name}</a>
                    <span className={sign(m.pct)}>{pct(m.pct)}</span>
                    <span className={`small ${sign(m.eur)}`}>{money(m.eur)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {status.market.length > 0 && (
            <div className="today-card">
              <h2>El mercado</h2>
              <ul>
                {status.market.map((m) => (
                  <li key={m.key}>
                    <span>{m.label}</span>
                    <span className="muted small">{m.value.toLocaleString('es-ES', { maximumFractionDigits: m.key === 'eurusd' ? 4 : 0 })}</span>
                    <span className={sign(m.key === 'eurusd' ? 0 : m.change)}>{pct(m.change)}</span>
                  </li>
                ))}
              </ul>
              <a className="small" href="#macro">Ver la economía →</a>
            </div>
          )}
          {status.alerts.length > 0 && (
            <div className="today-card important">
              <h2>Importante</h2>
              <ul>
                {status.alerts.map((a) => (
                  <li key={a.id}>
                    <span className={`sev ${a.severity}`} aria-hidden="true" />
                    <a href="#alerts">{a.title}</a>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      <div className="tiles">
        <Tile href="#portfolios" title="Carteras" topic="portfolios" art={<PortfoliosArt />}>
          {holdings && holdings.length > 0 ? (
            <p className="tile-figure">{holdings.length} {holdings.length === 1 ? 'cartera' : 'carteras'} · <span className={sign(gain)}>{gain >= 0 ? '+' : ''}{eur(gain)}</span></p>
          ) : (
            <p className="tile-cta">Crea tu primera cartera →</p>
          )}
        </Tile>

        <Tile href="#wealth" title="Patrimonio" topic="wealth" art={<GoalsArt />}>
          {status?.has_wealth ? (
            <p className="tile-figure">{eur(status.net_worth)} netos</p>
          ) : (
            <p className="tile-cta">Apunta cuentas, casa y deudas →</p>
          )}
        </Tile>

        <Tile href="#funds" title="Fondos y ETFs" topic="funds" art={<FundsArt />}>
          {topFund ? (
            <p className="tile-figure"><span className="muted small">{funds.length} fondos y ETFs · mejor equilibrio:</span> {topFund.name}</p>
          ) : (
            <p className="tile-cta">Comparar fondos →</p>
          )}
        </Tile>

        <Tile href="#planning" title="Objetivos" topic="goals" art={<GoalsArt />}>
          {goal ? (
            <>
              <p className="tile-figure">{goal.name} · {Math.round(goal.progress * 100)} %</p>
              <div className="goal-bar"><span style={{ width: `${goal.progress * 100}%` }} /></div>
              <p className={`small ${goal.reached || goal.on_track ? 'good' : 'warn'}`}>
                {goal.reached ? 'Conseguido' : goal.on_track ? 'Vas a buen ritmo' : 'Vas por detrás'}
              </p>
            </>
          ) : (
            <p className="tile-cta">Ponte una meta →</p>
          )}
        </Tile>

        <Tile href="#expenses" title="Gastos" topic="expenses" art={<ExpensesArt />}>
          {spending && spending.total_movements > 0 ? (
            <>
              <p className="tile-figure">{eur(spending.current.expenses)} este mes</p>
              {spending.savings_capacity !== null && <p className="muted small">Ahorras de media {eur(spending.savings_capacity)}/mes</p>}
            </>
          ) : (
            <p className="tile-cta">Conecta o importa tu banco →</p>
          )}
        </Tile>

        {TAX_SEASON && (
          <Tile href="#tax" title={`Renta ${NOW.getFullYear() - 1}`} topic="tax" art={<TaxArt />}>
            <p className="tile-cta">Prepara tu declaración →</p>
          </Tile>
        )}

        {EXPERT && (
          <>
        <Tile href="#rankings" title="Explorar" topic="rankings" art={<RankingsArt />}>
          {topBalanced ? (
            <p className="tile-figure"><span className="muted small">Nº 1 equilibrado:</span> {topBalanced.name}</p>
          ) : (
            <p className="tile-cta">Ver los rankings →</p>
          )}
        </Tile>

        <Tile href="#analysis" title="Empresas" topic="analysis" art={<CompaniesArt />}>
          <p className="tile-figure">{stocks.length ? `${stocks.length} empresas analizadas` : 'Buscar empresas →'}</p>
        </Tile>
          </>
        )}


      </div>
      <p className="home-footer small muted">
        {EXPERT && (
          <>
            <a href="#lab">Laboratorio: 9 experimentos con datos reales</a> ·{' '}
          </>
        )}
        <a href="/api/export/excel" download>
          Descargar el Excel{excel?.enabled && excel.updated_at ? ` (actualizado el ${formatDate(excel.updated_at)})` : ''}
        </a>
      </p>
    </div>
  )
}
