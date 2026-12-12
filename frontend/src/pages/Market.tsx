import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { api, TYPE_LABEL, type Ingestion, type Instrument, type PricePoint } from '../api'
import { PriceChart } from '../components/PriceChart'
import { formatDate, formatPercent, formatPrice } from '../format'
import { Help } from '../components/Help'

const RANGES = [
  { label: '1M', months: 1 },
  { label: '6M', months: 6 },
  { label: '1A', months: 12 },
  { label: '3A', months: 36 },
  { label: '5A', months: 60 },
  { label: 'Máx', months: null },
] as const

type RangeLabel = (typeof RANGES)[number]['label']

function cutoff(lastDate: string, months: number | null): string | null {
  if (months === null) return null
  const d = new Date(lastDate)
  d.setMonth(d.getMonth() - months)
  return d.toISOString().slice(0, 10)
}

export function Market() {
  const [instruments, setInstruments] = useState<Instrument[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [prices, setPrices] = useState<PricePoint[]>([])
  const [range, setRange] = useState<RangeLabel>('1A')
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(
    () =>
      api
        .instruments()
        .then((list) => {
          setInstruments(list)
          setSelectedId((id) => id ?? list[0]?.id ?? null)
          setError(null)
        })
        .catch((e: Error) => setError(e.message)),
    [],
  )

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    if (selectedId === null) return
    api.prices(selectedId).then(setPrices).catch((e: Error) => setError(e.message))
  }, [selectedId])

  const selected = instruments.find((i) => i.id === selectedId) ?? null

  const chartData = useMemo(() => {
    if (!prices.length) return []
    const months = RANGES.find((r) => r.label === range)!.months
    const from = cutoff(prices[prices.length - 1].date, months)
    return prices
      .filter((p) => from === null || p.date >= from)
      .map((p) => ({ time: p.date, value: Number(p.close) }))
  }, [prices, range])
  const fullData = useMemo(() => prices.map((p) => ({ time: p.date, value: Number(p.close) })), [prices])

  const change =
    chartData.length > 1 ? chartData[chartData.length - 1].value / chartData[0].value - 1 : null

  return (
    <div className="market">
      {error && <p className="banner bad">{error}</p>}

      <section className="card">
        <div className="card-head">
          <h2>Instrumentos <Help topic="market" /></h2>
          <UpdateButton onDone={load} />
        </div>
        <InstrumentTable instruments={instruments} selectedId={selectedId} onSelect={setSelectedId} />
        <AddInstrumentForm
          onAdded={(inst) => {
            load()
            setSelectedId(inst.id)
          }}
        />
      </section>

      {selected && (
        <section className="card">
          <div className="card-head">
            <div>
              <h2>{selected.name}</h2>
              <p className="muted small">
                {TYPE_LABEL[selected.type]} · {selected.ticker}
                {selected.isin && ` · ${selected.isin}`} · {selected.currency}
              </p>
            </div>
            <div className="chart-summary">
              <span className="big">{formatPrice(selected.last_close, selected.currency)}</span>
              {change !== null && (
                <span className={change >= 0 ? 'good' : 'bad'}>
                  {formatPercent(change)} <span className="muted">en {range}</span>
                </span>
              )}
            </div>
          </div>
          <div className="segmented" role="group" aria-label="Periodo">
            {RANGES.map((r) => (
              <button
                key={r.label}
                className={r.label === range ? 'active' : ''}
                onClick={() => setRange(r.label)}
              >
                {r.label}
              </button>
            ))}
          </div>
          <PriceChart data={chartData} full={fullData} />
          <p className="muted small">
            Último dato: {formatDate(selected.last_date)}
            {selected.type === 'fund' && ' (los fondos publican su valor liquidativo con 1–3 días de retraso)'}
          </p>
        </section>
      )}
    </div>
  )
}

function InstrumentTable({
  instruments,
  selectedId,
  onSelect,
}: {
  instruments: Instrument[]
  selectedId: number | null
  onSelect: (id: number) => void
}) {
  if (!instruments.length) {
    return <p className="muted">Aún no hay instrumentos. Añade uno con su ISIN o ticker.</p>
  }
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Nombre</th>
            <th>Tipo</th>
            <th>Ticker</th>
            <th className="num">Último precio</th>
            <th className="num">Fecha</th>
            <th className="num">Histórico</th>
          </tr>
        </thead>
        <tbody>
          {instruments.map((i) => (
            <tr
              key={i.id}
              className={i.id === selectedId ? 'selected' : ''}
              onClick={() => onSelect(i.id)}
            >
              <td>{i.name}</td>
              <td>{TYPE_LABEL[i.type]}</td>
              <td className="mono">{i.ticker}</td>
              <td className="num">{formatPrice(i.last_close, i.currency)}</td>
              <td className="num">{formatDate(i.last_date)}</td>
              <td className="num muted">desde {i.first_date?.slice(0, 4) ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function AddInstrumentForm({ onAdded }: { onAdded: (i: Instrument) => void }) {
  const [query, setQuery] = useState('')
  const [isin, setIsin] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!query.trim()) return
    setBusy(true)
    setMessage(null)
    try {
      const inst = await api.addInstrument(query.trim(), isin.trim())
      setMessage({ ok: true, text: `Añadido ${inst.name} con ${inst.price_count} precios.` })
      setQuery('')
      setIsin('')
      onAdded(inst)
    } catch (err) {
      setMessage({ ok: false, text: (err as Error).message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="add-form" onSubmit={submit}>
      <input
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="ISIN o ticker (p. ej. IE00B03HD191 o AMP.MC)"
        aria-label="ISIN o ticker"
      />
      <input
        value={isin}
        onChange={(e) => setIsin(e.target.value)}
        placeholder="ISIN (opcional, si usas ticker)"
        aria-label="ISIN opcional"
      />
      <button type="submit" disabled={busy}>
        {busy ? 'Descargando…' : 'Añadir'}
      </button>
      {message && <p className={`small ${message.ok ? 'good' : 'bad'}`}>{message.text}</p>}
    </form>
  )
}

function UpdateButton({ onDone }: { onDone: () => void }) {
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState<Ingestion[] | null>(null)

  async function run() {
    setBusy(true)
    try {
      setResults(await api.updatePrices())
      onDone()
    } finally {
      setBusy(false)
    }
  }

  const problems = results?.filter((r) => r.status !== 'ok') ?? []

  return (
    <div className="update">
      <button onClick={run} disabled={busy}>
        {busy ? 'Actualizando…' : 'Actualizar precios'}
      </button>
      {results && (
        <span className={`small ${problems.length ? 'bad' : 'good'}`}>
          {problems.length
            ? `${problems.length} con avisos: ${problems.map((p) => p.message).join(' | ')}`
            : `Todo al día (${results.length} instrumentos)`}
        </span>
      )}
    </div>
  )
}
