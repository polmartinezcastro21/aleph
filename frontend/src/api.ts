// Llamadas al backend. Los decimales llegan como texto (para no perder precisión).

export type InstrumentType = 'fund' | 'etf' | 'stock'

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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    throw new Error(body?.detail ?? `Error ${r.status}`)
  }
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
}

export const TYPE_LABEL: Record<InstrumentType, string> = {
  fund: 'Fondo',
  etf: 'ETF',
  stock: 'Acción',
}
