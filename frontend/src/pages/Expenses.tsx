import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  expensesApi,
  type BankImport,
  type Category,
  type CategorySummary,
  type ExpensesSummary,
  type Movement,
} from '../expensesApi'
import { BankConnect } from '../components/BankConnect'
import { formatDate, formatMoney } from '../format'
import { Help } from '../components/Help'

const eur = formatMoney
const pct = (n: number) => `${Math.round(n * 100)} %`
const THIS_MONTH = new Date().toISOString().slice(0, 7)
const today = () => new Date().toISOString().slice(0, 10)
const monthName = (m: string) =>
  new Date(`${m}-01T00:00:00`).toLocaleDateString('es-ES', { month: 'short', year: '2-digit' })
const KIND_LABEL = { expense: 'Gastos', income: 'Ingresos', transfer: 'Ahorro e inversión' }
const SOURCE_LABEL = { user: 'tú', rule: 'regla', keyword: 'automático', ai: 'IA' }

/** Filtro de la lista de movimientos: todos, sin categoría o una categoría concreta. */
type Filter = { kind: 'all' } | { kind: 'none' } | { kind: 'category'; id: number }

export function Expenses() {
  const [month, setMonth] = useState(THIS_MONTH)
  const [summary, setSummary] = useState<ExpensesSummary | null>(null)
  const [categories, setCategories] = useState<Category[]>([])
  const [filter, setFilter] = useState<Filter>({ kind: 'all' })
  const [error, setError] = useState<string | null>(null)
  const [version, setVersion] = useState(0) // sube al cambiar algo: recarga todo

  const refresh = useCallback(() => setVersion((v) => v + 1), [])

  useEffect(() => {
    Promise.all([expensesApi.summary(month), expensesApi.categories()])
      .then(([s, c]) => {
        setSummary(s)
        setCategories(c)
        setError(null)
      })
      .catch((e: Error) => setError(e.message))
  }, [month, version])

  if (error) return <p className="banner bad">{error}</p>
  if (!summary) return <p className="muted">Cargando…</p>

  const empty = summary.total_movements === 0
  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Gastos <Help topic="expenses" /></h2>
            <p className="muted small">
              Importa el extracto de tu banco y la app clasifica cada movimiento (supermercado, transporte…).
              Si corriges una categoría, aprende para la próxima vez. Así sabes cuánto puedes invertir cada mes.
            </p>
          </div>
          <input type="month" value={month} max={THIS_MONTH} onChange={(e) => e.target.value && setMonth(e.target.value)} />
        </div>
        <BankImportPanel onImported={refresh} startOpen={empty} />
        {!empty && <MonthKpis s={summary} />}
      </section>

      <BankConnect onChanged={refresh} />

      {!empty && (
        <>
          <MonthBars months={summary.months} selected={month} onSelect={setMonth} />
          <CategoriesCard
            rows={summary.categories}
            categories={categories}
            onChanged={refresh}
            onPick={(id) => setFilter(id === null ? { kind: 'none' } : { kind: 'category', id })}
          />
          {summary.merchants.length > 0 && (
            <section className="card">
              <h2>Dónde más gastas este mes <Help topic="spending_month" /></h2>
              <div className="merchant-list">
                {summary.merchants.map((m) => (
                  <div key={m.name} className="merchant">
                    <span>{m.name}</span>
                    <span className="muted small">{m.count} {m.count === 1 ? 'pago' : 'pagos'}</span>
                    <b>{eur(m.amount)}</b>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}
      <MovementsCard
        month={month}
        categories={categories}
        filter={filter}
        setFilter={setFilter}
        uncategorized={summary.uncategorized}
        version={version}
        onChanged={refresh}
      />
    </div>
  )
}

function MonthKpis({ s }: { s: ExpensesSummary }) {
  const c = s.current
  return (
    <>
      <div className="kpis">
        <Kpi label="Ingresos" value={eur(c.income)} />
        <Kpi label="Gastos" value={eur(c.expenses)} />
        <Kpi
          label="Ahorro del mes"
          value={eur(c.savings)}
          className={c.savings >= 0 ? 'good' : 'bad'}
          hint={c.savings_rate !== null ? `${pct(c.savings_rate)} de lo que entra` : undefined}
        />
        <Kpi label="Enviado a inversión" value={eur(c.invested)} hint="Transferencias a MyInvestor, etc." />
      </div>
      {s.savings_capacity !== null && (
        <p className="small">
          En los últimos meses completos has ahorrado de media <b>{eur(s.savings_capacity)}/mes</b>.{' '}
          {s.savings_capacity > 0 && (
            <a href="#planning">Simula en Planificación cuánto serían invertidos durante años →</a>
          )}
        </p>
      )}
    </>
  )
}

function MonthBars({ months, selected, onSelect }: { months: ExpensesSummary['months']; selected: string; onSelect: (m: string) => void }) {
  const max = Math.max(1, ...months.map((m) => Math.max(m.income, m.expenses)))
  return (
    <section className="card">
      <h2>Últimos 12 meses <Help topic="spending_year" /></h2>
      <div className="month-bars" role="list">
        {months.map((m) => (
          <button
            key={m.month}
            className={`month-bar ${m.month === selected ? 'active' : ''}`}
            onClick={() => onSelect(m.month)}
            title={`${monthName(m.month)}: ingresos ${eur(m.income)}, gastos ${eur(m.expenses)}, ahorro ${eur(m.savings)}`}
          >
            <span className="bars">
              <span className="bar income" style={{ height: `${(m.income / max) * 100}%` }} />
              <span className="bar expense" style={{ height: `${(m.expenses / max) * 100}%` }} />
            </span>
            <span className="small muted">{monthName(m.month)}</span>
          </button>
        ))}
      </div>
      <p className="muted small">
        <span className="swatch income" /> Ingresos <span className="swatch expense" /> Gastos · pulsa un mes para verlo
      </p>
    </section>
  )
}

function CategoriesCard({
  rows,
  categories,
  onChanged,
  onPick,
}: {
  rows: CategorySummary[]
  categories: Category[]
  onChanged: () => void
  onPick: (id: number | null) => void
}) {
  const [editing, setEditing] = useState<number | null>(null)
  const [budget, setBudget] = useState('')
  const [newName, setNewName] = useState('')
  const expenses = rows.filter((r) => r.kind === 'expense' || (r.kind === null && r.amount > 0))
  const others = rows.filter((r) => r.kind === 'income' || r.kind === 'transfer')

  async function saveBudget(id: number) {
    const value = budget.trim() ? Number(budget.replace(',', '.')) : null
    await expensesApi.setBudget(id, value)
    setEditing(null)
    onChanged()
  }

  async function addCategory(e: FormEvent) {
    e.preventDefault()
    await expensesApi.createCategory({ name: newName.trim(), kind: 'expense' })
    setNewName('')
    onChanged()
  }

  return (
    <section className="card">
      <h2>Por categoría <Help topic="categories" /></h2>
      <p className="muted small">
        Pon un presupuesto mensual a las categorías que quieras vigilar. "Media" es lo que gastaste de media los 3
        meses anteriores. Pulsa una categoría para ver sus movimientos.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Categoría</th>
              <th className="num">Este mes</th>
              <th className="num">Media</th>
              <th>Presupuesto</th>
            </tr>
          </thead>
          <tbody>
            {[...expenses, ...others].map((r) => {
              const used = r.budget ? r.amount / r.budget : null
              return (
                <tr key={r.category_id ?? 'none'} onClick={() => onPick(r.category_id)}>
                  <td>
                    {r.name}
                    {r.kind && r.kind !== 'expense' && <span className="muted small"> · {KIND_LABEL[r.kind]}</span>}
                  </td>
                  <td className="num">{eur(r.amount)}</td>
                  <td className="num muted">{eur(r.average)}</td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {r.category_id !== null && r.kind === 'expense' && editing === r.category_id ? (
                      <span className="inline-edit">
                        <input inputMode="decimal" value={budget} onChange={(e) => setBudget(e.target.value)} placeholder="sin límite" autoFocus />
                        <button className="link" onClick={() => saveBudget(r.category_id!)}>Guardar</button>
                      </span>
                    ) : r.category_id !== null && r.kind === 'expense' ? (
                      <span className="budget">
                        {used !== null && (
                          <span className={`budget-bar ${used > 1 ? 'over' : used > 0.85 ? 'near' : ''}`}>
                            <span style={{ width: `${Math.min(used, 1) * 100}%` }} />
                          </span>
                        )}
                        <button
                          className="link small"
                          onClick={() => {
                            setEditing(r.category_id)
                            setBudget(r.budget ? String(r.budget) : '')
                          }}
                        >
                          {r.budget ? `${eur(r.budget)} (${pct(used ?? 0)})` : 'Poner'}
                        </button>
                      </span>
                    ) : null}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <form className="inline-edit" onSubmit={addCategory}>
        <input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Nueva categoría de gasto" maxLength={60} />
        <button type="submit" disabled={!newName.trim()}>Añadir</button>
        <span className="muted small">Tienes {categories.length} categorías.</span>
      </form>
    </section>
  )
}

function MovementsCard({
  month,
  categories,
  filter,
  setFilter,
  uncategorized,
  version,
  onChanged,
}: {
  month: string
  categories: Category[]
  filter: Filter
  setFilter: (f: Filter) => void
  uncategorized: number
  version: number
  onChanged: () => void
}) {
  const [movements, setMovements] = useState<Movement[]>([])
  const [q, setQ] = useState('')
  const [remember, setRemember] = useState(true)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)
  const [aiBusy, setAiBusy] = useState(false)

  useEffect(() => {
    const params =
      filter.kind === 'none'
        ? { uncategorized: true }
        : filter.kind === 'category'
          ? { month, category_id: filter.id }
          : { month }
    expensesApi
      .movements({ ...params, q: q || undefined })
      .then(setMovements)
      .catch((e: Error) => setMessage({ ok: false, text: e.message }))
  }, [month, filter, q, version])

  async function change(m: Movement, value: string) {
    const id = value ? Number(value) : null
    const res = await expensesApi.setCategory(m.id, id, remember)
    setMessage(
      res.also_changed > 0
        ? { ok: true, text: `Aprendido: «${res.pattern}». Cambiados también ${res.also_changed} movimientos parecidos.` }
        : null,
    )
    onChanged()
  }

  async function runAi() {
    setAiBusy(true)
    try {
      const r = await expensesApi.classifyAi()
      setMessage({ ok: true, text: `La IA ha clasificado ${r.classified}. Quedan ${r.remaining} sin categoría.` })
      onChanged()
    } catch (e) {
      setMessage({ ok: false, text: (e as Error).message })
    } finally {
      setAiBusy(false)
    }
  }

  const byKind = (kind: Category['kind']) => categories.filter((c) => c.kind === kind)
  const title =
    filter.kind === 'none'
      ? 'Movimientos sin categoría (todos los meses)'
      : filter.kind === 'category'
        ? `${categories.find((c) => c.id === filter.id)?.name ?? 'Categoría'} · ${monthName(month)}`
        : `Movimientos de ${monthName(month)}`

  return (
    <section className="card">
      <div className="card-head">
        <h2>{title}</h2>
        <div className="tabs-row">
          <button className={`pill ${filter.kind === 'all' ? 'active' : ''}`} onClick={() => setFilter({ kind: 'all' })}>Todos</button>
          <button className={`pill ${filter.kind === 'none' ? 'active' : ''}`} onClick={() => setFilter({ kind: 'none' })}>
            Sin categoría {uncategorized > 0 && <span className="nav-badge">{uncategorized}</span>}
          </button>
        </div>
      </div>
      <div className="inline-edit">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar en el concepto…" />
        <label className="small">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Al corregir, aplicar
          también a los parecidos
        </label>
        {uncategorized > 0 && (
          <button onClick={runAi} disabled={aiBusy}>{aiBusy ? 'Clasificando…' : 'Clasificar con la IA local'}</button>
        )}
      </div>
      {message && <p className={`small ${message.ok ? 'good' : 'bad'}`}>{message.text}</p>}
      <ManualMovement categories={categories} onAdded={onChanged} />
      {!movements.length ? (
        <p className="muted">No hay movimientos.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Concepto</th>
                <th className="num">Importe</th>
                <th>Categoría</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {movements.map((m) => (
                <tr key={m.id} className="static">
                  <td>{formatDate(m.date)}</td>
                  <td>
                    {m.description}
                    {m.account && <div className="muted small">{m.account}</div>}
                  </td>
                  <td className={`num ${m.amount < 0 ? '' : 'good'}`}>{eur(m.amount)}</td>
                  <td>
                    <select value={m.category_id ?? ''} onChange={(e) => change(m, e.target.value)} aria-label="Categoría">
                      <option value="">(sin categoría)</option>
                      {(['expense', 'income', 'transfer'] as const).map((k) => (
                        <optgroup key={k} label={KIND_LABEL[k]}>
                          {byKind(k).map((c) => (
                            <option key={c.id} value={c.id}>{c.name}</option>
                          ))}
                        </optgroup>
                      ))}
                    </select>
                    {m.categorized_by && m.categorized_by !== 'user' && (
                      <span className="muted small"> {SOURCE_LABEL[m.categorized_by]}</span>
                    )}
                  </td>
                  <td className="num">
                    <button
                      className="link muted"
                      onClick={async () => {
                        await expensesApi.deleteMovement(m.id)
                        onChanged()
                      }}
                      title="Borrar el movimiento"
                    >
                      ×
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function ManualMovement({ categories, onAdded }: { categories: Category[]; onAdded: () => void }) {
  const [open, setOpen] = useState(false)
  const [date, setDate] = useState(today())
  const [description, setDescription] = useState('')
  const [amount, setAmount] = useState('')
  const [categoryId, setCategoryId] = useState('')
  if (!open) {
    return (
      <p className="small">
        <button className="link" onClick={() => setOpen(true)}>+ Apuntar un gasto a mano (p. ej. en efectivo)</button>
      </p>
    )
  }
  async function submit(e: FormEvent) {
    e.preventDefault()
    const value = Math.abs(Number(amount.replace(',', '.')))
    await expensesApi.addMovement({
      date,
      description,
      amount: -value,
      category_id: categoryId ? Number(categoryId) : null,
    })
    setDescription('')
    setAmount('')
    onAdded()
  }
  return (
    <form className="tx-form" onSubmit={submit}>
      <label>
        Fecha
        <input type="date" value={date} max={today()} onChange={(e) => setDate(e.target.value)} required />
      </label>
      <label>
        Concepto
        <input value={description} onChange={(e) => setDescription(e.target.value)} required maxLength={500} />
      </label>
      <label>
        Importe gastado
        <input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} required />
      </label>
      <label>
        Categoría
        <select value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
          <option value="">(sin categoría)</option>
          {categories.filter((c) => c.kind === 'expense').map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </label>
      <div className="tx-submit">
        <button type="button" className="link" onClick={() => setOpen(false)}>Cancelar</button>
        <button type="submit">Guardar</button>
      </div>
    </form>
  )
}

function BankImportPanel({ onImported, startOpen }: { onImported: () => void; startOpen: boolean }) {
  const [open, setOpen] = useState(startOpen)
  const [file, setFile] = useState<File | null>(null)
  const [account, setAccount] = useState('')
  const [result, setResult] = useState<BankImport | null>(null)
  const [mapping, setMapping] = useState<Record<string, number[]>>({})
  const [error, setError] = useState<string | null>(null)

  if (!open) {
    return (
      <p className="small">
        <button className="link" onClick={() => setOpen(true)}>⇪ Importar el extracto del banco (Excel o CSV)</button>
      </p>
    )
  }

  async function send(f: File, chosen?: Record<string, number[]>) {
    try {
      const r = await expensesApi.importStatement(f, account, chosen)
      setResult(r)
      setMapping(r.mapping)
      setError(null)
      if (!r.needs_mapping) onImported()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <div className="import-panel">
      <div className="card-head">
        <h3>Importar extracto del banco</h3>
        <button className="link" onClick={() => setOpen(false)}>Cerrar</button>
      </div>
      <p className="muted small">
        Descarga los movimientos de tu cuenta desde la web del banco (normalmente «Movimientos → Exportar» en Excel o
        CSV). Puedes subir el mismo periodo varias veces: lo ya importado no se repite.
      </p>
      <div className="inline-edit">
        <input value={account} onChange={(e) => setAccount(e.target.value)} placeholder="Nombre de la cuenta (opcional)" maxLength={60} />
        <input
          type="file"
          accept=".xls,.xlsx,.csv,.txt,.html"
          onChange={(e) => {
            const f = e.target.files?.[0] ?? null
            setFile(f)
            if (f) send(f)
          }}
        />
      </div>
      {error && <p className="small bad">{error}</p>}
      {result && !result.needs_mapping && (
        <p className="small good">
          {result.created} movimientos nuevos ({result.categorized} clasificados solos), {result.duplicates} ya estaban
          {result.skipped > 0 && `, ${result.skipped} filas no eran movimientos`}.
        </p>
      )}
      {result?.needs_mapping && file && (
        <div>
          <p className="small">No he reconocido las columnas. Indica cuál es cada una (fecha, concepto y el importe, o cargo y abono):</p>
          <div className="sim-grid">
            {Object.entries(result.field_labels).map(([field, label]) => (
              <label key={field}>
                {label}
                <select
                  value={mapping[field]?.[0] ?? ''}
                  onChange={(e) => {
                    const next = { ...mapping }
                    if (e.target.value === '') delete next[field]
                    else next[field] = [Number(e.target.value)]
                    setMapping(next)
                  }}
                >
                  <option value="">(ninguna)</option>
                  {result.columns.map((c, i) => (
                    <option key={i} value={i}>{c || `Columna ${i + 1}`}</option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <button onClick={() => send(file, mapping)}>Importar con estas columnas</button>
        </div>
      )}
    </div>
  )
}

function Kpi(props: { label: string; value: string; hint?: string; className?: string }) {
  return (
    <div className="kpi">
      <span className="muted small">{props.label}</span>
      <span className={`kpi-value ${props.className ?? ''}`}>{props.value}</span>
      {props.hint && <span className="muted small">{props.hint}</span>}
    </div>
  )
}
