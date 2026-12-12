import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import {
  api,
  TX_LABEL,
  type HistoryPoint,
  type Instrument,
  type Portfolio,
  type PortfolioKind,
  type Summary,
  type Transaction,
  type TransactionType,
} from '../api'
import { ImportPanel } from '../components/ImportPanel'
import { LineChart, type LineData } from '../components/LineChart'
import { ModelsCompare } from '../components/ModelsCompare'
import { Xray } from '../components/Xray'
import { RiskBadge } from '../components/RiskBadge'
import { formatDate, formatPercent, formatPrice } from '../format'
import { Help } from '../components/Help'

const eur = (n: number) => formatPrice(n, 'EUR')
const today = () => new Date().toISOString().slice(0, 10)
const sign = (n: number) => (n > 0 ? 'good' : n < 0 ? 'bad' : '')
const num = (s: string) => Number(s.replace(',', '.'))
// Los traspasos tienen su propio formulario (son dos operaciones a la vez).
const MANUAL_TYPES: TransactionType[] = ['buy', 'sell', 'dividend']

export function Portfolios() {
  const [portfolios, setPortfolios] = useState<Portfolio[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [instruments, setInstruments] = useState<Instrument[]>([])
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadPortfolios = useCallback((select?: number) =>
    api
      .portfolios()
      .then((list) => {
        setPortfolios(list)
        setSelectedId((id) => select ?? (list.some((p) => p.id === id) ? id : list[0]?.id ?? null))
      })
      .catch((e: Error) => setError(e.message)),
  [])

  useEffect(() => {
    loadPortfolios()
    api.instruments().then(setInstruments).catch((e: Error) => setError(e.message))
  }, [loadPortfolios])

  const selected = portfolios.find((p) => p.id === selectedId) ?? null

  return (
    <div className="stack">
      {error && <p className="banner bad">{error}</p>}

      <div className="tabs-row">
        {portfolios.map((p) => (
          <button
            key={p.id}
            className={`pill ${p.id === selectedId ? 'active' : ''}`}
            onClick={() => setSelectedId(p.id)}
          >
            {p.name}
            {p.kind === 'practice' && <span className="badge">práctica</span>}
          </button>
        ))}
        <button className="pill ghost" onClick={() => setCreating((c) => !c)}>
          + Nueva cartera
        </button>
      </div>

      {(creating || portfolios.length === 0) && (
        <NewPortfolioForm
          onCreated={(p) => {
            setCreating(false)
            loadPortfolios(p.id)
          }}
        />
      )}

      {selected && (
        <PortfolioDetail
          key={selected.id}
          portfolio={selected}
          instruments={instruments}
          onChanged={() => {
            loadPortfolios(selected.id)
            // Una importación puede dar de alta valores nuevos.
            api.instruments().then(setInstruments).catch(() => {})
          }}
          onDeleted={() => loadPortfolios()}
        />
      )}
    </div>
  )
}

function NewPortfolioForm({ onCreated }: { onCreated: (p: Portfolio) => void }) {
  const [name, setName] = useState('')
  const [broker, setBroker] = useState('')
  const [kind, setKind] = useState<PortfolioKind>('practice')
  const [error, setError] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      onCreated(await api.createPortfolio({ name: name.trim(), broker: broker.trim() || undefined, kind }))
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <section className="card">
      <h2>Nueva cartera</h2>
      <p className="muted small">
        Las carteras de <b>práctica</b> usan dinero ficticio: puedes "comprar" en fechas pasadas y
        ver qué habría pasado. Las <b>reales</b> son para tus inversiones de verdad.
      </p>
      <form className="form-row" onSubmit={submit}>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Nombre" required aria-label="Nombre" />
        <input value={broker} onChange={(e) => setBroker(e.target.value)} placeholder="Bróker (opcional)" aria-label="Bróker" />
        <select value={kind} onChange={(e) => setKind(e.target.value as PortfolioKind)} aria-label="Tipo">
          <option value="practice">Práctica (dinero ficticio)</option>
          <option value="real">Real</option>
        </select>
        <button type="submit">Crear</button>
      </form>
      {error && <p className="small bad">{error}</p>}
    </section>
  )
}

function PortfolioDetail({
  portfolio,
  instruments,
  onChanged,
  onDeleted,
}: {
  portfolio: Portfolio
  instruments: Instrument[]
  onChanged: () => void
  onDeleted: () => void
}) {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [history, setHistory] = useState<HistoryPoint[]>([])
  // undefined = sin elegir (se usa el primer ETF, normalmente un índice mundial); null = ninguno.
  const [chosenBenchmark, setBenchmarkId] = useState<number | null | undefined>(undefined)
  const benchmarkId =
    chosenBenchmark === undefined
      ? (instruments.find((i) => i.type === 'etf')?.id ?? null)
      : chosenBenchmark
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(
    () =>
      Promise.all([api.summary(portfolio.id), api.transactions(portfolio.id)])
        .then(([s, t]) => {
          setSummary(s)
          setTransactions(t)
          setError(null)
        })
        .catch((e: Error) => setError(e.message)),
    [portfolio.id],
  )

  useEffect(() => {
    reload()
  }, [reload])

  useEffect(() => {
    api.history(portfolio.id, benchmarkId).then(setHistory).catch((e: Error) => setError(e.message))
  }, [portfolio.id, benchmarkId, transactions])

  const series = useMemo<LineData[]>(() => {
    const benchName = instruments.find((i) => i.id === benchmarkId)?.name ?? 'Índice'
    const s: LineData[] = [
      { name: 'Valor de la cartera', color: '--accent', data: history.map((h) => ({ time: h.date, value: h.value })) },
      { name: 'Dinero aportado', color: '--muted', dashed: true, data: history.map((h) => ({ time: h.date, value: h.invested })) },
    ]
    if (history.some((h) => h.benchmark_value !== null)) {
      s.push({
        name: `Mismo dinero en ${benchName}`,
        color: '--warn',
        data: history.filter((h) => h.benchmark_value !== null).map((h) => ({ time: h.date, value: h.benchmark_value! })),
      })
    }
    return s
  }, [history, benchmarkId, instruments])

  const afterChange = () => {
    reload()
    onChanged()
  }

  return (
    <>
      {error && <p className="banner bad">{error}</p>}

      {summary && summary.positions.length > 0 && (
        <>
          <Kpis summary={summary} />
          <section className="card">
            <div className="card-head">
              <h2>Evolución <Help topic="evolution" /></h2>
              <label className="small muted">
                Comparar con{' '}
                <select value={benchmarkId ?? ''} onChange={(e) => setBenchmarkId(e.target.value ? Number(e.target.value) : null)}>
                  <option value="">(nada)</option>
                  {instruments.map((i) => (
                    <option key={i.id} value={i.id}>{i.name}</option>
                  ))}
                </select>
              </label>
            </div>
            <LineChart series={series} />
            <p className="muted small">
              La línea del índice muestra cuánto tendrías si cada aportación se hubiera invertido en él
              el mismo día: mismo dinero, mismas fechas, otra inversión.
            </p>
          </section>
          <PositionsTable summary={summary} />
          <Xray portfolioId={portfolio.id} version={transactions} />
          <ModelsCompare portfolioId={portfolio.id} version={transactions} />
        </>
      )}

      <section className="card">
        <div className="card-head">
          <h2>Operaciones <Help topic="operations" /></h2>
          <DeletePortfolio portfolio={portfolio} onDeleted={onDeleted} />
        </div>
        <TransactionForm portfolio={portfolio} instruments={instruments} onAdded={afterChange} />
        <TransferForm portfolio={portfolio} instruments={instruments} onAdded={afterChange} />
        <ImportPanel portfolio={portfolio} onImported={afterChange} />
        <TransactionsTable portfolio={portfolio} transactions={transactions} onDeleted={afterChange} />
      </section>
    </>
  )
}

function Kpis({ summary: s }: { summary: Summary }) {
  const pnlPct = s.invested > 0 ? s.total_pnl / s.invested : null
  return (
    <section className="kpis">
      <Kpi label="Valor actual" value={eur(s.value)} hint={`Desde ${formatDate(s.start_date)}`} />
      <Kpi label="Dinero aportado" value={eur(s.invested)} hint="Compras menos ventas y dividendos cobrados" />
      <Kpi
        label="Ganancia total"
        value={eur(s.total_pnl)}
        className={sign(s.total_pnl)}
        hint={pnlPct !== null ? formatPercent(pnlPct) + ' sobre lo aportado' : ''}
      />
      <Kpi
        label="Rentabilidad (TWR)"
        value={s.twr !== null ? formatPercent(s.twr) : '—'}
        className={sign(s.twr ?? 0)}
        hint={s.twr_annual !== null ? `${formatPercent(s.twr_annual)} al año` : 'Lo bien que lo han hecho tus inversiones'}
        help={<Help topic="twr" value={s.twr} />}
      />
      <Kpi
        label="TIR anual (XIRR)"
        value={s.xirr !== null ? formatPercent(s.xirr) : '—'}
        className={sign(s.xirr ?? 0)}
        hint="Lo que ha rendido tu dinero al año"
        help={<Help topic="xirr" value={s.xirr} />}
      />
      {s.risk && (
        <div className="kpi">
          <span className="muted small">Riesgo (volatilidad)<Help topic="volatility" value={s.risk.volatility} /></span>
          <span className="kpi-value">
            <RiskBadge vol={s.risk.volatility} /> <span className="small">{(s.risk.volatility * 100).toFixed(1).replace('.', ',')} %</span>
          </span>
          <span className="muted small">{s.risk.word}</span>
        </div>
      )}
    </section>
  )
}

function RiskNote({ summary: s }: { summary: Summary }) {
  if (!s.risk) return null
  return (
    <p className="small">
      <b>Qué esperar:</b> {s.risk.sentence}
      {s.risk.diversification > 0.02 && (
        <> Al combinar tus inversiones el riesgo es un {Math.round(s.risk.diversification * 100)} % menor que si cada una fuera por
        su lado.</>
      )}{' '}
      <span className="muted">Es una referencia con la historia reciente, no una predicción.</span>
    </p>
  )
}

function Kpi(props: { label: string; value: string; hint?: string; className?: string; help?: ReactNode }) {
  return (
    <div className="kpi">
      <span className="muted small">{props.label}{props.help}</span>
      <span className={`kpi-value ${props.className ?? ''}`}>{props.value}</span>
      {props.hint && <span className="muted small">{props.hint}</span>}
    </div>
  )
}

function PositionsTable({ summary }: { summary: Summary }) {
  const open = summary.positions.filter((p) => p.quantity > 0)
  const closed = summary.positions.filter((p) => p.quantity === 0)
  return (
    <section className="card">
      <h2>Posiciones <Help topic="positions" /></h2>
      <RiskNote summary={summary} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Instrumento</th>
              <th className="num">Participaciones</th>
              <th className="num">Precio medio</th>
              <th className="num">Último precio</th>
              <th className="num">Valor</th>
              <th className="num">Ganancia</th>
              <th>Peso</th>
              <th>Riesgo<Help topic="risk_class" text="Nivel de riesgo de cada inversión (1 a 7) y qué parte del riesgo total de la cartera aporta. A veces algo que pesa poco aporta mucho riesgo." /></th>
            </tr>
          </thead>
          <tbody>
            {open.map((p) => (
              <tr key={p.instrument.id} className="static">
                <td>{p.instrument.name}</td>
                <td className="num">{p.quantity.toLocaleString('es-ES', { maximumFractionDigits: 4 })}</td>
                <td className="num">{formatPrice(p.avg_price, p.instrument.currency)}</td>
                <td className="num" title={`Precio del ${formatDate(p.last_price_date)}`}>
                  {formatPrice(p.last_price, p.instrument.currency)}
                </td>
                <td className="num">{eur(p.market_value)}</td>
                <td className={`num ${sign(p.unrealized_pnl)}`}>
                  {eur(p.unrealized_pnl)}
                  {p.unrealized_pct !== null && <span className="small"> ({formatPercent(p.unrealized_pct)})</span>}
                </td>
                <td>
                  <div className="weight">
                    <div style={{ width: `${(p.weight * 100).toFixed(1)}%` }} />
                    <span className="small">{formatPercent(p.weight).replace('+', '')}</span>
                  </div>
                </td>
                <td className="small">
                  {summary.risk?.contributions[p.instrument.id] !== undefined
                    ? `${Math.round(summary.risk.contributions[p.instrument.id] * 100)} % del riesgo`
                    : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {closed.length > 0 && (
        <p className="muted small">
          Posiciones cerradas:{' '}
          {closed.map((p) => `${p.instrument.name} (${eur(p.realized_pnl)})`).join(', ')}
        </p>
      )}
      {(summary.realized_pnl !== 0 || summary.dividends !== 0) && (
        <p className="muted small">
          Ganancia ya realizada en ventas: {eur(summary.realized_pnl)} · Dividendos: {eur(summary.dividends)} ·
          Comisiones pagadas: {eur(summary.fees)}
        </p>
      )}
    </section>
  )
}

function TransactionForm({
  portfolio,
  instruments,
  onAdded,
}: {
  portfolio: Portfolio
  instruments: Instrument[]
  onAdded: () => void
}) {
  const [instrumentId, setInstrumentId] = useState<number | ''>('')
  const [type, setType] = useState<TransactionType>('buy')
  const [date, setDate] = useState(today())
  const [quantity, setQuantity] = useState('')
  const [price, setPrice] = useState('')
  const [fees, setFees] = useState('')
  const [withholding, setWithholding] = useState('')
  const [priceHint, setPriceHint] = useState<string | null>(null)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)

  // Propone el precio publicado en esa fecha (en fondos, el valor liquidativo).
  useEffect(() => {
    if (!instrumentId || !date) return
    api
      .priceOn(instrumentId, date)
      .then((p) => {
        setPrice(Number(p.close).toString())
        setPriceHint(p.date === date ? 'precio de ese día' : `último precio publicado (${formatDate(p.date)})`)
      })
      .catch(() => setPriceHint('sin precio publicado: escríbelo a mano'))
  }, [instrumentId, date])

  const amount = Number(quantity) * Number(price) || 0

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!instrumentId) return
    try {
      await api.addTransaction(portfolio.id, {
        instrument_id: instrumentId,
        type,
        date,
        quantity: Number(quantity.replace(',', '.')),
        price: price ? Number(price.replace(',', '.')) : undefined,
        fees: fees ? Number(fees.replace(',', '.')) : 0,
        withholding: type === 'dividend' && withholding ? Number(withholding.replace(',', '.')) : 0,
      })
      setMessage({ ok: true, text: 'Operación guardada.' })
      setQuantity('')
      setFees('')
      setWithholding('')
      onAdded()
    } catch (err) {
      setMessage({ ok: false, text: (err as Error).message })
    }
  }

  return (
    <form className="tx-form" onSubmit={submit}>
      <label>
        Instrumento
        <select value={instrumentId} onChange={(e) => setInstrumentId(e.target.value ? Number(e.target.value) : '')} required>
          <option value="">Elige…</option>
          {instruments.map((i) => (
            <option key={i.id} value={i.id}>{i.name}</option>
          ))}
        </select>
      </label>
      <label>
        Tipo
        <select value={type} onChange={(e) => setType(e.target.value as TransactionType)}>
          {MANUAL_TYPES.map((t) => (
            <option key={t} value={t}>{TX_LABEL[t]}</option>
          ))}
        </select>
      </label>
      <label>
        Fecha
        <input type="date" value={date} max={today()} onChange={(e) => setDate(e.target.value)} required />
      </label>
      <label>
        {type === 'dividend' ? 'Participaciones con derecho' : 'Participaciones'}
        <input inputMode="decimal" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
      </label>
      <label>
        {type === 'dividend' ? 'Dividendo bruto por participación' : 'Precio'}
        <input inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} />
        {priceHint && type !== 'dividend' && <span className="muted small">{priceHint}</span>}
      </label>
      <label>
        Comisiones
        <input inputMode="decimal" value={fees} onChange={(e) => setFees(e.target.value)} placeholder="0" />
      </label>
      {type === 'dividend' && (
        <label>
          Retención de Hacienda
          <input inputMode="decimal" value={withholding} onChange={(e) => setWithholding(e.target.value)} placeholder="0" />
          <span className="muted small">lo que te quitan al cobrar (suele ser el 19 %)</span>
        </label>
      )}
      <div className="tx-submit">
        <span className="muted small">Importe: {eur(amount)}</span>
        <button type="submit">Guardar operación</button>
      </div>
      {message && <p className={`small ${message.ok ? 'good' : 'bad'} full`}>{message.text}</p>}
    </form>
  )
}

/** Traspaso entre fondos: no tributa y el fondo nuevo hereda la fecha y el coste del antiguo. */
function TransferForm({
  portfolio,
  instruments,
  onAdded,
}: {
  portfolio: Portfolio
  instruments: Instrument[]
  onAdded: () => void
}) {
  const funds = instruments.filter((i) => i.type === 'fund')
  const [open, setOpen] = useState(false)
  const [fromId, setFromId] = useState<number | ''>('')
  const [toId, setToId] = useState<number | ''>('')
  const [date, setDate] = useState(today())
  const [quantity, setQuantity] = useState('')
  const [toQuantity, setToQuantity] = useState('')
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)

  if (!open) {
    return (
      <p className="small">
        <button className="link" onClick={() => setOpen(true)}>+ Registrar un traspaso entre fondos</button>
      </p>
    )
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!fromId || !toId) return
    try {
      await api.addTransfer(portfolio.id, {
        date,
        from_instrument_id: fromId,
        from_quantity: num(quantity),
        to_instrument_id: toId,
        to_quantity: toQuantity ? num(toQuantity) : undefined,
      })
      setMessage({ ok: true, text: 'Traspaso guardado.' })
      setQuantity('')
      setToQuantity('')
      onAdded()
    } catch (err) {
      setMessage({ ok: false, text: (err as Error).message })
    }
  }

  const options = funds.map((i) => (
    <option key={i.id} value={i.id}>{i.name}</option>
  ))
  return (
    <form className="tx-form" onSubmit={submit}>
      <p className="muted small full">
        Traspaso entre fondos: el dinero pasa de un fondo a otro sin tributar. Solo vale para fondos de
        inversión (no para ETF ni acciones). Los precios se toman del valor liquidativo de ese día.
      </p>
      <label>
        Fondo de origen
        <select value={fromId} onChange={(e) => setFromId(e.target.value ? Number(e.target.value) : '')} required>
          <option value="">Elige…</option>
          {options}
        </select>
      </label>
      <label>
        Participaciones que salen
        <input inputMode="decimal" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
      </label>
      <label>
        Fondo de destino
        <select value={toId} onChange={(e) => setToId(e.target.value ? Number(e.target.value) : '')} required>
          <option value="">Elige…</option>
          {options}
        </select>
      </label>
      <label>
        Participaciones que entran
        <input inputMode="decimal" value={toQuantity} onChange={(e) => setToQuantity(e.target.value)} placeholder="se calculan solas" />
      </label>
      <label>
        Fecha
        <input type="date" value={date} max={today()} onChange={(e) => setDate(e.target.value)} required />
      </label>
      <div className="tx-submit">
        <button type="button" className="link" onClick={() => setOpen(false)}>Cancelar</button>
        <button type="submit">Guardar traspaso</button>
      </div>
      {message && <p className={`small ${message.ok ? 'good' : 'bad'} full`}>{message.text}</p>}
    </form>
  )
}

function TransactionsTable({
  portfolio,
  transactions,
  onDeleted,
}: {
  portfolio: Portfolio
  transactions: Transaction[]
  onDeleted: () => void
}) {
  const [confirmId, setConfirmId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  if (!transactions.length) return <p className="muted">Aún no hay operaciones en esta cartera.</p>

  async function remove(id: number) {
    try {
      await api.deleteTransaction(portfolio.id, id)
      setError(null)
      onDeleted()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setConfirmId(null)
    }
  }

  return (
    <>
      {error && <p className="small bad">{error}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Tipo</th>
              <th>Instrumento</th>
              <th className="num">Participaciones</th>
              <th className="num">Precio</th>
              <th className="num">Comisiones</th>
              <th className="num">Importe</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {transactions.map((t) => (
              <tr key={t.id} className="static">
                <td>{formatDate(t.date)}</td>
                <td>{TX_LABEL[t.type]}</td>
                <td>{t.instrument_name}</td>
                <td className="num">{Number(t.quantity).toLocaleString('es-ES', { maximumFractionDigits: 4 })}</td>
                <td className="num">{formatPrice(t.price)}</td>
                <td className="num">{formatPrice(t.fees)}</td>
                <td className="num">{formatPrice(t.amount)}</td>
                <td className="num">
                  {confirmId === t.id ? (
                    <>
                      <button className="link bad" onClick={() => remove(t.id)}>Sí, borrar</button>{' '}
                      <button className="link" onClick={() => setConfirmId(null)}>No</button>
                    </>
                  ) : (
                    <button className="link" onClick={() => setConfirmId(t.id)}>Borrar</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function DeletePortfolio({ portfolio, onDeleted }: { portfolio: Portfolio; onDeleted: () => void }) {
  const [confirm, setConfirm] = useState(false)
  if (!confirm) {
    return (
      <button className="link muted" onClick={() => setConfirm(true)}>
        Borrar cartera
      </button>
    )
  }
  return (
    <span className="small">
      ¿Borrar «{portfolio.name}» y todas sus operaciones?{' '}
      <button
        className="link bad"
        onClick={async () => {
          await api.deletePortfolio(portfolio.id)
          onDeleted()
        }}
      >
        Sí, borrar
      </button>{' '}
      <button className="link" onClick={() => setConfirm(false)}>Cancelar</button>
    </span>
  )
}
