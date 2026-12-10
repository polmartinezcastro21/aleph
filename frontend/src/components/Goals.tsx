import { useEffect, useState, type FormEvent } from 'react'
import type { Portfolio } from '../api'
import { formatDate, formatMoney } from '../format'
import { goalsApi, type Goal, type GoalInput } from '../planningApi'
import { Help } from './Help'

const eur = formatMoney

function yearsMonths(m: number): string {
  const y = Math.floor(m / 12)
  const r = m % 12
  const parts = []
  if (y) parts.push(`${y} ${y === 1 ? 'año' : 'años'}`)
  if (r) parts.push(`${r} ${r === 1 ? 'mes' : 'meses'}`)
  return parts.join(' y ') || 'menos de un mes'
}

/** Objetivos de ahorro: cuánto hay que aportar y si vas a buen ritmo. */
export function Goals({ portfolios }: { portfolios: Portfolio[] }) {
  const [goals, setGoals] = useState<Goal[] | null>(null)
  const [editing, setEditing] = useState<Goal | 'new' | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = () =>
    goalsApi
      .list()
      .then(setGoals)
      .catch((e: Error) => setError(e.message))

  useEffect(() => {
    load()
  }, [])

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Objetivos de ahorro <Help topic="goals" /></h2>
          <p className="muted small">
            Ponte una meta (por ejemplo, 20.000 € para 2030) y mira cuánto tienes que aportar al mes y si llegas al
            ritmo actual.
          </p>
        </div>
        {editing === null && <button onClick={() => setEditing('new')}>Nuevo objetivo</button>}
      </div>
      {error && <p className="small bad">{error}</p>}
      {editing !== null && (
        <GoalForm
          goal={editing === 'new' ? null : editing}
          portfolios={portfolios.filter((p) => p.kind === 'real')}
          onDone={() => {
            setEditing(null)
            load()
          }}
          onCancel={() => setEditing(null)}
        />
      )}
      {goals?.length === 0 && editing === null && <p className="muted">Aún no tienes objetivos.</p>}
      <div className="goal-list">
        {goals?.map((g) => (
          <article key={g.id} className="goal">
            <div className="goal-head">
              <h3>{g.name}</h3>
              <span className="muted small">
                {eur(g.target_amount)} para el {formatDate(g.target_date)}; quedan {yearsMonths(g.months_left)}
              </span>
            </div>
            <div className="goal-bar" aria-label={`Llevas un ${Math.round(g.progress * 100)} %`}>
              <span style={{ width: `${g.progress * 100}%` }} />
            </div>
            <p className="small">
              Llevas <b>{eur(g.current)}</b> ({Math.round(g.progress * 100)} %)
              {g.portfolio_name ? ` en ${g.portfolio_name}` : ' entre tus carteras reales'}.
            </p>
            {g.reached ? (
              <p className="good">Objetivo conseguido.</p>
            ) : (
              <>
                <p className="small">
                  Para llegar necesitas aportar <b>{eur(g.required_monthly)} al mes</b> (suponiendo un{' '}
                  {Math.round(g.expected_return * 100)} % al año).{' '}
                  {g.pace_source === 'plan' ? 'Tienes previsto' : 'Vienes aportando'} {eur(g.pace_monthly)} al mes:{' '}
                  <b className={g.on_track ? 'good' : 'warn'}>{g.on_track ? 'vas bien' : 'te quedarías corto'}</b>.
                </p>
                <p className="muted small">
                  A ese ritmo llegarías a unos {eur(g.projected)} (si va mal, {eur(g.projected_bad)}; si va bien,{' '}
                  {eur(g.projected_good)}).
                </p>
              </>
            )}
            <div className="inline-edit">
              <button className="link small" onClick={() => setEditing(g)}>Cambiar</button>
              <button
                className="link small muted"
                onClick={async () => {
                  await goalsApi.remove(g.id)
                  load()
                }}
              >
                Borrar
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}

function GoalForm({
  goal,
  portfolios,
  onDone,
  onCancel,
}: {
  goal: Goal | null
  portfolios: Portfolio[]
  onDone: () => void
  onCancel: () => void
}) {
  const [name, setName] = useState(goal?.name ?? '')
  const [amount, setAmount] = useState(goal ? String(goal.target_amount) : '')
  const [date, setDate] = useState(goal?.target_date ?? '')
  const [portfolioId, setPortfolioId] = useState(goal?.portfolio_id ? String(goal.portfolio_id) : '')
  const [monthly, setMonthly] = useState(goal && goal.monthly_plan !== null ? String(goal.monthly_plan) : '')
  const [ret, setRet] = useState(String(Math.round((goal?.expected_return ?? 0.05) * 100)))
  const [error, setError] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const body: GoalInput = {
      name,
      target_amount: Number(amount.replace(/\./g, '').replace(',', '.')),
      target_date: date,
      portfolio_id: portfolioId ? Number(portfolioId) : null,
      monthly_plan: monthly ? Number(monthly.replace(',', '.')) : null,
      expected_return: Number(ret.replace(',', '.')) / 100,
    }
    try {
      if (goal) await goalsApi.update(goal.id, body)
      else await goalsApi.create(body)
      onDone()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <form className="sim-grid" onSubmit={submit}>
      <label>
        Nombre
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Entrada del piso" required maxLength={100} />
      </label>
      <label>
        Cantidad (€)
        <input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} required />
      </label>
      <label>
        Para cuándo
        <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
      </label>
      <label>
        Cuenta el dinero de
        <select value={portfolioId} onChange={(e) => setPortfolioId(e.target.value)}>
          <option value="">Todas mis carteras reales</option>
          {portfolios.map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>
      </label>
      <label>
        Aportación mensual prevista (€)
        <input inputMode="decimal" value={monthly} onChange={(e) => setMonthly(e.target.value)} placeholder="la de los últimos meses" />
      </label>
      <label>
        Rentabilidad esperada (% al año)
        <input inputMode="decimal" value={ret} onChange={(e) => setRet(e.target.value)} />
      </label>
      <div className="sim-submit inline-edit">
        <button type="submit">{goal ? 'Guardar cambios' : 'Crear objetivo'}</button>
        <button type="button" className="link" onClick={onCancel}>Cancelar</button>
      </div>
      {error && <p className="small bad">{error}</p>}
    </form>
  )
}
