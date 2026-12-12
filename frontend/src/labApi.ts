// Tipos y llamadas del Laboratorio.

export type Summary = {
  n: number
  mean?: number
  median?: number
  p10?: number
  p90?: number
  min?: number
  max?: number
  pct_positive?: number
}

export type LabIndex = {
  id: number
  ticker: string
  name: string
  currency: string
  first: string
  last: string
  years: number
  with_dividends: boolean | null
  note: string | null
}

export type DrawdownResult = {
  episodes: {
    date: string
    peak_date: string
    further_fall: number
    bottom_date: string
    recovered: string | null
    days_to_recover: number | null
    forward: Record<string, number | null>
  }[]
  horizons: Record<string, { after_drop: Summary; any_day: Summary; p_value: number | null }>
}

export type HoldingResult = Record<string, Summary & { worst_start: string; best_start: string }>

export type LumpResult = {
  cases: number
  lump_wins: number | null
  advantage: Summary
  series: { start: string; lump_advantage: number }[]
  worst_for_lump: { start: string; lump: number; dca: number; lump_advantage: number } | null
}

export type SeasonalityResult = {
  months: (Summary & { month: number; name: string; t_stat: number | null })[]
  sell_in_may: {
    years: { year: number; winter: number; summer: number; diff: number }[]
    mean_winter: number | null
    mean_summer: number | null
    winter_better: number | null
    t_stat: number | null
    ci90: [number, number] | null
  }
}

export type MomentumResult = {
  months: number
  avg_stocks: number | null
  annual_top: number | null
  annual_bottom: number | null
  annual_all: number | null
  top_beats_bottom: number | null
  cost: number
  avg_turnover: number | null
  t_stat: number | null
  ci90_monthly_spread: [number, number] | null
  curves: { date: string; top: number; bottom: number; all: number }[]
}

export type ScoresResult = {
  periods: {
    start: string
    end: string
    companies: number
    ic: Record<string, number | null>
    quantiles: Record<string, number>
    ic_by_size: Record<string, { n: number; ic: number | null }>
  }[]
  summary: Record<string, {
    mean_ic: number | null
    positive_periods: number
    periods: number
    t_stat: number | null
    pooled_ic: number | null
    pooled_ci90: [number, number] | null
  }>
  avg_quantile_return: Record<string, number | null>
  by_size: Record<string, { mean_ic: number | null; periods: number; positive_periods: number; min_ic: number | null; max_ic: number | null }>
}

export type FairValueGroup = { n: number; mean: number | null; excess?: number | null; median?: number | null }
export type FairValueResult = {
  periods: {
    start: string
    end: string
    companies: number
    ic: number | null
    hit_rate: number | null
    groups: Record<string, FairValueGroup>
  }[]
  summary: {
    mean_ic: number | null
    positive_periods: number
    periods: number
    t_stat: number | null
    hit_rate: number | null
    spread: number | null
    spread_positive: number
  }
  groups: Record<string, FairValueGroup>
}

export type ThesisLabResult = {
  periods: { start: string; end: string; companies: number; ic: number | null; groups: Record<string, { n: number; mean: number | null }> }[]
  summary: {
    mean_ic: number | null
    positive_periods: number
    periods: number
    spread: number | null
    spread_positive: number
    spread_periods: number
    danger_underperform: number | null
  }
  groups: Record<string, { n: number; mean: number | null; median: number | null; excess: number | null }>
}

export type MoatLabResult = {
  periods: { start: string; end: string; companies: number; ic: number | null; groups: Record<string, { n: number; mean: number | null }> }[]
  summary: {
    moat_spread: number | null
    moat_spread_positive: number
    moat_periods: number
    stars_ic: number | null
    stars_ic_positive: number
    stars_periods: number
    stars_spread: number | null
    stars_spread_positive: number
    stars_spread_periods: number
  }
  groups: Record<string, { n: number; mean: number | null; median: number | null; excess: number | null }>
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path)
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    throw new Error(body?.detail ?? `Error ${r.status}`)
  }
  return r.json()
}

export const labApi = {
  indices: () => get<LabIndex[]>('/api/lab/indices'),
  drawdown: (id: number, threshold: number) => get<DrawdownResult>(`/api/lab/drawdown?index_id=${id}&threshold=${threshold}`),
  holding: (id: number) => get<HoldingResult>(`/api/lab/holding?index_id=${id}`),
  lumpDca: (id: number, spread: number, horizon: number) =>
    get<LumpResult>(`/api/lab/lump-dca?index_id=${id}&spread_months=${spread}&horizon_years=${horizon}`),
  seasonality: (id: number) => get<SeasonalityResult>(`/api/lab/seasonality?index_id=${id}`),
  momentum: (lookback: number, cost = 0) =>
    get<MomentumResult>(`/api/lab/momentum?lookback=${lookback}&cost=${cost}`),
  scores: () => get<ScoresResult>('/api/lab/scores'),
  fairValue: () => get<FairValueResult>('/api/lab/fair-value'),
  thesis: () => get<ThesisLabResult>('/api/lab/thesis'),
  moat: () => get<MoatLabResult>('/api/lab/moat'),
}
