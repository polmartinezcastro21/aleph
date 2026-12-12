import { useEffect, useState, type ReactNode } from 'react'
import { alertsApi, type AlertItem } from '../alertsApi'
import { api, type Portfolio, type Summary } from '../api'
import { Help } from '../components/Help'
import {
  AlertsArt,
  CompaniesArt,
  ExcelArt,
  ExpensesArt,
  FundsArt,
  GoalsArt,
  HeroArt,
  LabArt,
  PortfoliosArt,
  RankingsArt,
  TaxArt,
} from '../components/Illustrations'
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

type Holding = { portfolio: Portfolio; summary: Summary }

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
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [assets, setAssets] = useState<Asset[] | null>(null)
  const [live, setLive] = useState<{ enabled: boolean; last_run: string | null; new_news: number; refreshed: string[] } | null>(null)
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
    goalsApi.list().then(setGoals).catch(() => setGoals([]))
    expensesApi.summary(THIS_MONTH).then(setSpending).catch(() => setSpending(null))
    // Al abrir la app se importan los extractos nuevos de la carpeta vigilada (en silencio).
    fetch('/api/bank/scan', { method: 'POST' }).catch(() => {})
    fetch('/api/export/excel/status')
      .then((r) => (r.ok ? r.json() : null))
      .then(setExcel)
      .catch(() => setExcel(null))
    alertsApi
      .list()
      .then((a) => setAlerts(a.filter((x) => !x.read)))
      .catch(() => setAlerts([]))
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
              <p className="muted small">Tienes invertido</p>
              <h1 className="hero-number">{eur(total)}</h1>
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
          <HeroArt />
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

      <div className="tiles">
        <Tile href="#portfolios" title="Carteras" topic="portfolios" art={<PortfoliosArt />}>
          {holdings && holdings.length > 0 ? (
            <p className="tile-figure">{holdings.length} {holdings.length === 1 ? 'cartera' : 'carteras'} · <span className={sign(gain)}>{gain >= 0 ? '+' : ''}{eur(gain)}</span></p>
          ) : (
            <p className="tile-cta">Crea tu primera cartera →</p>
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

        <Tile href="#tax" title={`Impuestos ${NOW.getFullYear()}`} topic="tax" art={<TaxArt />}>
          <p className="tile-cta">Ver la renta de este año →</p>
        </Tile>

        <Tile href="#alerts" title="Alertas" topic="alerts" art={<AlertsArt />}>
          {alerts.length === 0 ? (
            <p className="tile-cta">Nada nuevo</p>
          ) : (
            <p className="tile-figure">
              {alerts.length} sin leer
              <span className={`small clip ${alerts[0].severity === 'grave' ? 'bad' : 'muted'}`}>{alerts[0].title}</span>
            </p>
          )}
        </Tile>
        <Tile href="#rankings" title="Rankings" topic="rankings" art={<RankingsArt />}>
          {topBalanced ? (
            <p className="tile-figure"><span className="muted small">Nº 1 equilibrado:</span> {topBalanced.name}</p>
          ) : (
            <p className="tile-cta">Ver los rankings →</p>
          )}
        </Tile>

        <Tile href="#analysis" title="Empresas" topic="analysis" art={<CompaniesArt />}>
          <p className="tile-figure">{stocks.length ? `${stocks.length} empresas analizadas` : 'Buscar empresas →'}</p>
        </Tile>

        <Tile href="#funds" title="Fondos" topic="funds" art={<FundsArt />}>
          {topFund ? (
            <p className="tile-figure"><span className="muted small">{funds.length} fondos y ETFs · mejor equilibrio:</span> {topFund.name}</p>
          ) : (
            <p className="tile-cta">Comparar fondos →</p>
          )}
        </Tile>

        <Tile href="#lab" title="Laboratorio" topic="lab" art={<LabArt />}>
          <p className="tile-figure">9 experimentos con datos reales</p>
        </Tile>

        <Tile title="Excel" topic="excel" art={<ExcelArt />}>
          {excel?.enabled && excel.updated_at && <p className="muted small">Actualizado el {formatDate(excel.updated_at)}</p>}
          <a className="button-link" href="/api/export/excel" download>Descargar Excel</a>
        </Tile>
      </div>
    </div>
  )
}
