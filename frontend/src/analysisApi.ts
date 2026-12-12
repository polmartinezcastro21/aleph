// Tipos y llamadas del Centro de análisis.

export type MetricFormat = 'pct' | 'x' | 'num' | 'eur'
export type ThesisStatus = 'ok' | 'warn' | 'bad' | 'na'
export type Thesis = {
  verdict: { label: string; tone: 'good' | 'warn' | 'bad'; text: string; ok: number; warn: number; bad: number }
  questions: { key: string; question: string; status: ThesisStatus; answer: string; why: string }[]
}

export type MetricDef = { label: string; format: MetricFormat; better: 'high' | 'low' | null; help: string }
export type FactorKey = 'value' | 'quality' | 'growth' | 'solvency' | 'momentum' | 'stability' | 'revisions'
export type Definitions = {
  metrics: Record<string, MetricDef>
  factors: Record<FactorKey, { label: string; metrics: string[] }>
}

export type Analysts = {
  analyst_count: number | null
  upside: number | null
  target_dispersion: number | null
  recommendation_mean: number | null
  consensus: string | null
  coverage_reliability: string
}

export type ScreenerRow = {
  fair_upside: number | null
  health: number | null
  stars?: number | null
  moat?: string | null
  thesis?: string
  id: number
  ticker: string
  name: string
  sector: string | null
  industry: string | null
  country: string | null
  price: number | null
  currency: string
  metrics: Record<string, number | null>
  piotroski: number | null
  altman: number | null
  altman_zone: string | null
  analysts: Analysts
  factors: Record<FactorKey, number | null>
  data_quality: { score: number; level: 'alta' | 'media' | 'baja' }
  beneish: number | null
  beneish_zone: string | null
  alerts: string[]
}

export type Check = {
  name: string
  status: 'ok' | 'aviso' | 'error' | 'sin_dato'
  ours: number | null
  theirs: number | null
  detail: string
}

export type HistoryCompare = {
  current: number | null
  median: number | null
  min: number | null
  max: number | null
  verdict: string | null
  diff?: number | null
  years: number
}

export type ScoreDetail = {
  score: number | null
  max_score: number
  evaluated: number
  zone: string | null
  note: string | null
  criteria: { name: string; passed: boolean | null; detail: string }[]
}

type FlakeAxis = { label: string; score: number | null; passed: number; known: number }

export type CompanyInsights = {
  fair_value: {
    price: number | null
    value: number | null
    low: number | null
    high: number | null
    upside: number | null
    verdict: string | null
    models: { key: string; name: string; value: number; explanation: string }[]
  }
  health: { score: number | null; label: string | null }
  snowflake: Record<'value' | 'future' | 'past' | 'health' | 'dividend', FlakeAxis>
  strengths: string[]
  weaknesses: string[]
  checks: { axis: string; label: string; passed: boolean | null }[]
  moat?: {
    level: 'amplio' | 'estrecho' | 'ninguno' | null
    trend: 'mejora' | 'estable' | 'empeora' | null
    measure: string
    median: number | null
    years: number
    history: { year: number; value: number }[]
    reasons: string[]
  } | null
  stars?: {
    stars: number | null
    uncertainty: 'baja' | 'media' | 'alta' | 'muy alta' | null
    margin: number | null
    reasons: string[]
    buy_below: number | null
    sell_above: number | null
  } | null
}

export type Peer = {
  id: number
  name: string
  ticker: string
  currency: string
  is_self: boolean
  metrics: Record<string, number | null>
  fair_upside: number | null
  health: number | null
}

export type CompanyDetail = ScreenerRow & {
  insights: CompanyInsights
  thesis?: Thesis
  estimates?: {
    period: string
    label: string
    date: string
    currency: string | null
    analysts: number | null
    eps: number | null
    eps_low: number | null
    eps_high: number | null
    eps_growth: number | null
    revenue: number | null
    revenue_growth: number | null
    eps_30d: number | null
    eps_90d: number | null
    up_30d: number | null
    down_30d: number | null
  }[]
  calendar?: { next_earnings: string | null; ex_dividend_date: string | null }
  insiders?: { date: string; insider: string; position: string | null; kind: 'compra' | 'venta' | 'recompra' | 'otra'; shares: number | null; value: number | null; text: string | null }[]
  peers: Peer[]
  profile: {
    industry: string | null
    employees: number | null
    website: string | null
    summary: string | null
    financial_currency: string | null
  }
  sector_median: Record<string, number | null>
  sector_peers: number
  factor_details: Record<FactorKey, { score: number | null; metrics: Record<string, number | null> }>
  piotroski_detail: ScoreDetail
  altman_detail: ScoreDetail
  beneish_detail: ScoreDetail | null
  internal_checks: Check[]
  provider_checks: Check[]
  source_checks: Check[]
  source_year: string | null
  lei: string | null
  checks_summary: { checked: number; errors: number; warnings: number; level: string }
  valuation_years: Record<string, number | string | null>[]
  valuation_vs_history: Record<string, HistoryCompare>
  data_quality: ScreenerRow['data_quality'] & {
    notes: string[]
    metrics_available: number
    metrics_total: number
    years: number
    last_period: string | null
  }
  statement_years: string[]
  statements: { concept: string; label: string; values: (number | null)[] }[]
  analyst_history: {
    date: string
    price: number | null
    target_mean: number | null
    target_low: number | null
    target_high: number | null
    analyst_count: number | null
    recommendation_mean: number | null
  }[]
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path)
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    throw new Error(body?.detail ?? `Error ${r.status}`)
  }
  return r.json()
}

export type Universe = 'es' | 'eu' | 'us' | 'mine'
export const UNIVERSES: Record<Universe, string> = {
  es: 'Bolsa española',
  eu: 'Europa (Euro Stoxx 50)',
  us: 'EE. UU. (las mayores)',
  mine: 'Añadidas por mí',
}

export const analysisApi = {
  definitions: () => get<Definitions>('/api/analysis/definitions'),
  screener: (universe: Universe, refresh = false) =>
    get<ScreenerRow[]>(`/api/analysis/screener?universe=${universe}${refresh ? '&refresh=true' : ''}`),
  company: (id: number, universe: Universe) =>
    get<CompanyDetail>(`/api/analysis/companies/${id}?universe=${universe}`),
}

export const FACTOR_ORDER: FactorKey[] = ['value', 'quality', 'growth', 'solvency', 'momentum', 'stability', 'revisions']
export const FACTOR_SHORT: Record<FactorKey, string> = {
  value: 'Valor',
  quality: 'Calidad',
  growth: 'Crecimiento',
  solvency: 'Solvencia',
  momentum: 'Momento',
  stability: 'Estabilidad',
  revisions: 'Revisiones',
}

// Traducción de los sectores que da Yahoo.
export const SECTOR_ES: Record<string, string> = {
  'Basic Materials': 'Materiales',
  'Communication Services': 'Telecomunicaciones y medios',
  'Consumer Cyclical': 'Consumo cíclico',
  'Consumer Defensive': 'Consumo básico',
  Energy: 'Energía',
  'Financial Services': 'Financiero',
  Healthcare: 'Salud',
  Industrials: 'Industria',
  'Real Estate': 'Inmobiliario',
  Technology: 'Tecnología',
  Utilities: 'Servicios públicos (luz, gas, agua)',
}

export const sectorEs = (s: string | null) => (s ? (SECTOR_ES[s] ?? s) : 'Sin sector')

/** Puntuación total: media de los factores disponibles, ponderada con los pesos del usuario. */
export function totalScore(
  factors: Record<FactorKey, number | null>,
  weights: Record<FactorKey, number>,
): number | null {
  let sum = 0
  let w = 0
  for (const f of FACTOR_ORDER) {
    const v = factors[f]
    if (v !== null && weights[f] > 0) {
      sum += v * weights[f]
      w += weights[f]
    }
  }
  return w > 0 ? sum / w : null
}

export function formatMetric(value: number | null | undefined, format: MetricFormat, currency = 'EUR'): string {
  if (value === null || value === undefined) return '—'
  switch (format) {
    case 'pct':
      return new Intl.NumberFormat('es-ES', { style: 'percent', maximumFractionDigits: 1 }).format(value)
    case 'x':
      return `${value.toLocaleString('es-ES', { maximumFractionDigits: 1 })}×`
    case 'eur':
      return new Intl.NumberFormat('es-ES', {
        style: 'currency',
        currency,
        notation: 'compact',
        maximumFractionDigits: 1,
      }).format(value)
    default:
      return value.toLocaleString('es-ES', { maximumFractionDigits: 2 })
  }
}
