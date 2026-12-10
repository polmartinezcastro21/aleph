import { useEffect, useState } from 'react'
import { alertsApi, type AlertItem } from '../alertsApi'
import { api, type Portfolio, type Summary } from '../api'
import { RiskBadge } from '../components/RiskBadge'
import { expensesApi, type ExpensesSummary } from '../expensesApi'
import { formatDate, formatMoney, formatPercent } from '../format'
import { goalsApi, type Goal } from '../planningApi'
import { Help } from '../components/Help'

const eur = formatMoney
const sign = (n: number) => (n > 0 ? 'good' : n < 0 ? 'bad' : '')
// La fecha se lee una vez al abrir la app (no en cada repintado).
const NOW = new Date()
const THIS_MONTH = NOW.toISOString().slice(0, 7)
const HOUR = NOW.getHours()

type Holding = { portfolio: Portfolio; summary: Summary }

/** Inicio: lo importante de un vistazo, con enlaces a cada sección. */
export function Home({ name }: { name: string }) {
  const [holdings, setHoldings] = useState<Holding[] | null>(null)
  const [goals, setGoals] = useState<Goal[]>([])
  const [spending, setSpending] = useState<ExpensesSummary | null>(null)
  const [alerts, setAlerts] = useState<AlertItem[]>([])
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
      .then((a) => setAlerts(a.filter((x) => !x.read).slice(0, 4)))
      .catch(() => setAlerts([]))
  }, [])

  const total = holdings?.reduce((s, h) => s + h.summary.value, 0) ?? 0
  const invested = holdings?.reduce((s, h) => s + h.summary.invested, 0) ?? 0
  const gain = total - invested
  const main = holdings?.slice().sort((a, b) => b.summary.value - a.summary.value)[0]
  const hello = HOUR < 14 ? 'Buenos días' : HOUR < 21 ? 'Buenas tardes' : 'Buenas noches'

  return (
    <div className="stack home">
      <section className="home-hero">
        <p className="muted">{hello}, {name.split(' ')[0]}</p>
        {holdings === null ? (
          <p className="muted">Cargando…</p>
        ) : holdings.length === 0 ? (
          <>
            <h1>Empieza por tu cartera</h1>
            <p className="muted">
              Apunta tus compras o importa el extracto de MyInvestor y aquí verás cuánto tienes y cómo va.
            </p>
            <a className="button-link" href="#portfolios">Ir a Carteras</a>
          </>
        ) : (
          <>
            <p className="muted small">Tienes invertido</p>
            <h1 className="hero-number">{eur(total)}</h1>
            <p>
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
      </section>

      <div className="home-grid">
        <a className="home-card" href="#planning">
          <h2>Objetivos <Help topic="goals" /></h2>
          {goals.length === 0 ? (
            <p className="muted small">Ponte una meta de ahorro y mira si vas a buen ritmo.</p>
          ) : (
            goals.slice(0, 3).map((g) => (
              <div key={g.id} className="home-goal">
                <div className="home-goal-row">
                  <span>{g.name}</span>
                  <span className={g.reached || g.on_track ? 'good small' : 'warn small'}>
                    {g.reached ? 'conseguido' : g.on_track ? 'vas bien' : 'te quedas corto'}
                  </span>
                </div>
                <div className="goal-bar"><span style={{ width: `${g.progress * 100}%` }} /></div>
                <span className="muted small">{Math.round(g.progress * 100)} % de {eur(g.target_amount)}</span>
              </div>
            ))
          )}
        </a>

        <a className="home-card" href="#expenses">
          <h2>Este mes <Help topic="spending_month" /></h2>
          {!spending || spending.total_movements === 0 ? (
            <p className="muted small">Importa el extracto del banco para ver en qué se va el dinero.</p>
          ) : (
            <>
              <p className="home-figure">{eur(spending.current.expenses)}</p>
              <p className="muted small">
                gastado · ingresos {eur(spending.current.income)}
                {spending.savings_capacity !== null && <> · ahorras de media {eur(spending.savings_capacity)}/mes</>}
              </p>
              {spending.categories
                .filter((c) => c.kind === 'expense' && c.budget && c.amount > c.budget)
                .slice(0, 2)
                .map((c) => (
                  <p key={c.name} className="warn small">Te has pasado en {c.name}</p>
                ))}
            </>
          )}
        </a>

        <a className="home-card" href="#alerts">
          <h2>Alertas <Help topic="alerts" /></h2>
          {alerts.length === 0 ? (
            <p className="muted small">Nada nuevo. Sigue (☆) empresas y fondos para recibir avisos.</p>
          ) : (
            <ul className="home-list">
              {alerts.map((a) => (
                <li key={a.id}>
                  <span className={a.severity === 'grave' ? 'bad' : a.severity === 'aviso' ? 'warn' : ''}>{a.title}</span>
                  <span className="muted small"> · {formatDate(a.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </a>

        <div className="home-card">
          <h2>Excel <Help topic="excel" /></h2>
          <p className="muted small">
            Todo en una hoja de cálculo: cuánto tienes, cómo avanza mes a mes, operaciones, impuestos y gastos.
            {excel?.enabled && ' Se actualiza solo después de cada cambio y cada tarde.'}
          </p>
          {excel?.enabled && excel.path && (
            <p className="small">
              Tu archivo: <code>{excel.path}</code>
              {excel.updated_at && <span className="muted"> · actualizado el {formatDate(excel.updated_at)}</span>}
            </p>
          )}
          <a className="button-link" href="/api/export/excel" download>Descargar Excel</a>
        </div>

        <a className="home-card" href="#tax">
          <h2>Impuestos {NOW.getFullYear()} <Help topic="tax" /></h2>
          <p className="muted small">Ventas, dividendos y cuánto pagarías. Simula una venta antes de hacerla.</p>
        </a>
      </div>
    </div>
  )
}
