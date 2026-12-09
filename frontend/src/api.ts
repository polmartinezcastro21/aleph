// Llamadas al backend. Los decimales llegan como texto (para no perder precisión).

export type InstrumentType = 'fund' | 'etf' | 'stock' | 'index'

export type Instrument = {
  id: number
  type: InstrumentType
  isin: string | null
  ticker: string
  name: string
  currency: string
  market: string | null
  price_count: number
  first_date: string | null
  last_date: string | null
  last_close: string | null
}

export type PricePoint = { date: string; close: string; adj_close: string | null }

export type Ingestion = {
  instrument_id: number
  finished_at: string
  status: 'ok' | 'warning' | 'error'
  rows_saved: number
  message: string | null
}

export type Health = { status: string; database: string }

export type PortfolioKind = 'real' | 'practice'
export type TransactionType = 'buy' | 'sell' | 'dividend' | 'transfer_out' | 'transfer_in'

export type Portfolio = {
  id: number
  name: string
  broker: string | null
  kind: PortfolioKind
  transaction_count: number
}

export type Transaction = {
  id: number
  instrument_id: number
  instrument_name: string
  type: TransactionType
  date: string
  quantity: string
  price: string
  fees: string
  withholding: string
  amount: string
  transfer_group: number | null
  note: string | null
}

export type NewTransaction = {
  instrument_id: number
  type: TransactionType
  date: string
  quantity: number
  price?: number
  fees?: number
  withholding?: number
  note?: string
}

export type NewTransfer = {
  date: string
  from_instrument_id: number
  from_quantity: number
  from_price?: number
  to_instrument_id: number
  to_quantity?: number
  to_price?: number
}

export type ImportPreviewRow = {
  row: number
  date: string | null
  type: TransactionType | null
  type_text: string
  isin: string | null
  name: string
  quantity: number | null
  price: number | null
  fees: number
  withholding: number
  currency: string | null
  instrument_id: number | null
  instrument_name: string | null
  status: 'new' | 'new_instrument' | 'duplicate' | 'skip'
  message: string | null
  pair: number | null
}

export type ImportPreview = {
  columns: string[]
  header_row: number | null
  mapping: Record<string, number[]>
  missing: string[]
  field_labels: Record<string, string>
  rows: ImportPreviewRow[]
}

export type Position = {
  instrument: { id: number; name: string; ticker: string; type: InstrumentType; currency: string }
  quantity: number
  avg_price: number | null
  cost_basis: number
  last_price: number | null
  last_price_date: string | null
  market_value: number
  unrealized_pnl: number
  unrealized_pct: number | null
  weight: number
  realized_pnl: number
  dividends: number
}

export type Summary = {
  as_of: string | null
  start_date: string | null
  value: number
  invested: number
  cost_basis: number
  unrealized_pnl: number
  realized_pnl: number
  dividends: number
  fees: number
  total_pnl: number
  twr: number | null
  twr_annual: number | null
  xirr: number | null
  positions: Position[]
  risk: PortfolioRisk | null
}

export type PortfolioRisk = {
  volatility: number
  risk_class: number
  word: string
  typical_low: number
  typical_high: number
  bad_year: number
  sentence: string
  weeks: number
  diversification: number
  contributions: Record<string, number>
}

export type HistoryPoint = {
  date: string
  value: number
  invested: number
  twr: number
  benchmark_value: number | null
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    const detail = body?.detail
    // FastAPI devuelve una lista de errores cuando falla la validación de los datos.
    const message = Array.isArray(detail) ? detail.map((d) => d.msg).join('; ') : detail
    throw new Error(message ?? `Error ${r.status}`)
  }
  if (r.status === 204) return undefined as T
  return r.json()
}

export const api = {
  health: () => request<Health>('/api/health'),
  instruments: () => request<Instrument[]>('/api/instruments'),
  addInstrument: (query: string, isin?: string) =>
    request<Instrument>('/api/instruments', {
      method: 'POST',
      body: JSON.stringify({ query, isin: isin || null }),
    }),
  prices: (id: number) => request<PricePoint[]>(`/api/instruments/${id}/prices`),
  updatePrices: () => request<Ingestion[]>('/api/prices/update', { method: 'POST' }),
  priceOn: (id: number, on: string) =>
    request<PricePoint>(`/api/instruments/${id}/price?on=${on}`),

  portfolios: () => request<Portfolio[]>('/api/portfolios'),
  createPortfolio: (body: { name: string; broker?: string; kind: PortfolioKind }) =>
    request<Portfolio>('/api/portfolios', { method: 'POST', body: JSON.stringify(body) }),
  deletePortfolio: (id: number) => request<void>(`/api/portfolios/${id}`, { method: 'DELETE' }),
  transactions: (id: number) => request<Transaction[]>(`/api/portfolios/${id}/transactions`),
  addTransaction: (id: number, body: NewTransaction) =>
    request<Transaction>(`/api/portfolios/${id}/transactions`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  addTransfer: (id: number, body: NewTransfer) =>
    request<Transaction[]>(`/api/portfolios/${id}/transfers`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  importPreview: async (id: number, file: File, mapping?: Record<string, number[]>) => {
    // Subida de archivo: sin Content-Type (el navegador pone el del formulario).
    const form = new FormData()
    form.append('file', file)
    if (mapping) form.append('mapping', JSON.stringify(mapping))
    const r = await fetch(`/api/portfolios/${id}/import/preview`, { method: 'POST', body: form })
    if (!r.ok) {
      const body = await r.json().catch(() => null)
      throw new Error(typeof body?.detail === 'string' ? body.detail : `Error ${r.status}`)
    }
    return (await r.json()) as ImportPreview
  },
  importRows: (id: number, rows: object[]) =>
    request<{ created: number; new_instruments: string[] }>(`/api/portfolios/${id}/import`, {
      method: 'POST',
      body: JSON.stringify({ rows }),
    }),
  deleteTransaction: (id: number, txId: number) =>
    request<void>(`/api/portfolios/${id}/transactions/${txId}`, { method: 'DELETE' }),
  summary: (id: number) => request<Summary>(`/api/portfolios/${id}/summary`),
  history: (id: number, benchmarkId?: number | null) =>
    request<HistoryPoint[]>(
      `/api/portfolios/${id}/history${benchmarkId ? `?benchmark_id=${benchmarkId}` : ''}`,
    ),
}

export const TX_LABEL: Record<TransactionType, string> = {
  buy: 'Compra',
  sell: 'Venta',
  dividend: 'Dividendo',
  transfer_out: 'Traspaso (sale)',
  transfer_in: 'Traspaso (entra)',
}

export const TYPE_LABEL: Record<InstrumentType, string> = {
  fund: 'Fondo',
  etf: 'ETF',
  stock: 'Acción',
  index: 'Índice',
}
