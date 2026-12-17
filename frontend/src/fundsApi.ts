// Tipos y llamadas de la sección de Fondos y ETFs.

export type FundMetrics = {
  return_1y: number | null
  return_3y: number | null
  return_5y: number | null
  return_max: number | null
  volatility_3y: number | null
  risk_class: number | null
  risk_sentence: string | null
  sharpe_3y: number | null
  max_drawdown: number | null
  tracking_difference: number | null
  tracking_error: number | null
  tracking_correlation: number | null
  benchmark_fit_warning: boolean
  history_start: string | null
  last_date: string | null
  history_years: number
}

export type FundRow = {
  id: number
  name: string
  isin: string | null
  ticker: string
  is_etf: boolean
  transferable: boolean // fondo indexado: se traspasa sin pagar impuestos
  hedged?: boolean // clase cubierta a euros
  distributes?: boolean | null // reparte dividendos (null: no se sabe)
  category: string
  category_label: string
  category_group: string
  index_name: string | null
  benchmark_id: number | null
  benchmark_name: string | null
  family: string | null
  expense_ratio: number | null
  expense_ratio_source: string | null
  total_assets_m: number | null
  morningstar_rating: number | null
  metrics: FundMetrics
  valuation_verdict?: 'barato' | 'normal' | 'caro' | 'muy caro' | null
  identity?: 'ok' | 'dudoso' | null // comprobado con OpenFIGI
}

export type FundDetail = FundRow & {
  calendar_years: Record<string, number>
  benchmark_calendar_years: Record<string, number>
  drawdown: { depth: number; peak: string; trough: string; recovered: string | null } | null
  asset_classes: Record<string, number | null> | null
  sectors: Record<string, number | null> | null
  top_holdings: { symbol: string; name: string; weight: number | null }[] | null
  inception: string | null
  risk_free_3y: number
  chart: { fund: { time: string; value: number }[]; benchmark?: { time: string; value: number }[] }
}

export type Comparison = {
  since: string | null
  series: Record<string, { time: string; value: number }[]>
  correlation: Record<string, number | null>
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { ...init, headers: { 'Content-Type': 'application/json' } })
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    const d = body?.detail
    throw new Error(Array.isArray(d) ? d.map((x) => x.msg).join('; ') : (d ?? `Error ${r.status}`))
  }
  return r.json()
}

export const fundsApi = {
  list: () => call<FundRow[]>('/api/funds'),
  detail: (id: number) => call<FundDetail>(`/api/funds/${id}`),
  groups: () => call<Record<string, Record<string, string>>>('/api/funds/category-groups'),
  add: (isin: string, category: string, index_name?: string) =>
    call<{ id: number; name: string }>('/api/funds', {
      method: 'POST',
      body: JSON.stringify({ isin, category, index_name: index_name || null }),
    }),
  compare: (ids: number[]) => call<Comparison>(`/api/funds/compare?ids=${ids.join(',')}`),
  setExpenseRatio: (id: number, value: number, source: string) =>
    call<{ expense_ratio: number; expense_ratio_source: string }>(`/api/funds/${id}/expense-ratio`, {
      method: 'PUT',
      body: JSON.stringify({ value, source }),
    }),
}

export const SECTOR_LABEL: Record<string, string> = {
  technology: 'Tecnología',
  financial_services: 'Financiero',
  healthcare: 'Salud',
  industrials: 'Industria',
  consumer_cyclical: 'Consumo cíclico',
  communication_services: 'Telecomunicaciones y medios',
  consumer_defensive: 'Consumo básico',
  energy: 'Energía',
  basic_materials: 'Materiales',
  utilities: 'Servicios públicos',
  realestate: 'Inmobiliario',
}

export const ASSET_LABEL: Record<string, string> = {
  stockPosition: 'Acciones',
  bondPosition: 'Bonos',
  cashPosition: 'Liquidez',
  preferredPosition: 'Preferentes',
  convertiblePosition: 'Convertibles',
  otherPosition: 'Otros',
}
