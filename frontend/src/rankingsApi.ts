// Rankings y comparador: cifras comparables de acciones, ETFs y fondos, y cómo ordenarlas.

export type AssetKind = 'stock' | 'etf' | 'fund'

export type Asset = {
  id: number
  kind: AssetKind
  name: string
  ticker: string
  group: string | null
  sector: string | null
  data_quality: string
  /** Veredicto de la Prueba de la tesis (solo acciones). */
  thesis?: string
  stats: Partial<Record<CriterionKey, number | null>> & { risk_class?: number | null; market_cap?: number | null }
}

export type CriterionKey =
  | 'return_1y'
  | 'return_3y'
  | 'return_5y'
  | 'volatility_3y'
  | 'max_drawdown_5y'
  | 'sharpe_3y'
  | 'ter'
  | 'tracking_difference'
  | 'fair_upside'
  | 'health'
  | 'quality'
  | 'dividend_yield'
  | 'pe'
  | 'thesis_score'

export type Criterion = {
  key: CriterionKey
  label: string
  /** Qué busca quien prioriza esto (para el comparador). */
  goal: string
  better: 'high' | 'low'
  format: 'pct' | 'num' | 'x' | 'score5' | 'score100'
  /** Solo tiene sentido para estos tipos (por defecto, todos). */
  kinds?: AssetKind[]
  /** Explicación breve en lenguaje sencillo. */
  plain: string
}

export const CRITERIA: Criterion[] = [
  { key: 'return_3y', label: 'Rentabilidad 3 años', goal: 'la que más ha crecido', better: 'high', format: 'pct', plain: 'Lo que ha ganado al año, de media, los últimos 3 años.' },
  { key: 'return_5y', label: 'Rentabilidad 5 años', goal: 'la que más ha crecido a largo plazo', better: 'high', format: 'pct', plain: 'Lo que ha ganado al año, de media, los últimos 5 años: más fiable que 1 año.' },
  { key: 'return_1y', label: 'Rentabilidad 1 año', goal: 'la que mejor va ahora', better: 'high', format: 'pct', plain: 'Lo que ha ganado el último año. Cambia mucho de un año a otro.' },
  { key: 'volatility_3y', label: 'Volatilidad', goal: 'la más tranquila', better: 'low', format: 'pct', plain: 'Cuánto sube y baja en un año normal. Menos = menos sustos.' },
  { key: 'max_drawdown_5y', label: 'Peor caída (5 años)', goal: 'la que menos ha caído en lo peor', better: 'high', format: 'pct', plain: 'Lo máximo que llegó a caer desde un máximo. Más cerca de 0 = mejor.' },
  { key: 'sharpe_3y', label: 'Sharpe', goal: 'la que mejor paga el riesgo', better: 'high', format: 'num', plain: 'Ganancia por cada unidad de riesgo. Más de 1 es muy bueno.' },
  { key: 'ter', label: 'Comisión (TER)', goal: 'la más barata', better: 'low', format: 'pct', kinds: ['etf', 'fund'], plain: 'Lo que te cobra al año. En indexados, menos de 0,20 % es barato.' },
  { key: 'tracking_difference', label: 'Diferencia con su índice', goal: 'la que mejor copia su índice', better: 'high', format: 'pct', kinds: ['etf', 'fund'], plain: 'Lo que rinde al año frente a un ETF de su mismo índice. Más cerca de 0 (o positivo) = mejor.' },
  { key: 'fair_upside', label: 'Margen sobre valor justo', goal: 'la más barata según sus números', better: 'high', format: 'pct', kinds: ['stock'], plain: 'Cuánto por encima (+) o por debajo (−) del precio está su valor justo.' },
  { key: 'health', label: 'Salud financiera', goal: 'la más sólida', better: 'high', format: 'score5', kinds: ['stock'], plain: 'Nota de 1 a 5: deuda, caja, riesgo de quiebra.' },
  { key: 'quality', label: 'Calidad del negocio', goal: 'el mejor negocio', better: 'high', format: 'score100', kinds: ['stock'], plain: 'Puntuación de 0 a 100: rentable y con beneficios de verdad.' },
  { key: 'dividend_yield', label: 'Dividendo', goal: 'la que más renta paga', better: 'high', format: 'pct', kinds: ['stock'], plain: 'Lo que paga al año en dividendos sobre su precio.' },
  { key: 'thesis_score', label: 'Prueba de la tesis', goal: 'la que mejor pasa la Prueba de la tesis', better: 'high', format: 'num', kinds: ['stock'], plain: 'Preguntas de la Prueba de la tesis que salen bien menos las que salen mal (de −10 a +10). En el Laboratorio, las que la pasaban mejor lo hicieron mejor después.' },
  { key: 'pe', label: 'PER', goal: 'la más barata frente a sus beneficios', better: 'low', format: 'x', kinds: ['stock'], plain: 'Años de beneficio que pagas al comprarla. Bajo = barata (o dudosa).' },
]

export const CRITERION: Record<CriterionKey, Criterion> = Object.fromEntries(CRITERIA.map((c) => [c.key, c])) as Record<CriterionKey, Criterion>

export type Weights = Partial<Record<CriterionKey, number>>

export const PROFILES: { id: string; name: string; description: string; weights: Weights; kinds?: AssetKind[] }[] = [
  {
    id: 'growth',
    name: 'Máximo crecimiento',
    description: 'Lo que más ha subido y más margen tiene. Más ganancia posible, pero con más sustos.',
    weights: { return_3y: 35, return_5y: 25, return_1y: 15, fair_upside: 10, quality: 10, thesis_score: 5, ter: 10 },
  },
  {
    id: 'balanced',
    name: 'Equilibrado',
    description: 'La mejor relación entre lo que gana y el riesgo que corre.',
    weights: { sharpe_3y: 30, return_5y: 20, max_drawdown_5y: 15, volatility_3y: 10, health: 5, thesis_score: 10, ter: 10 },
  },
  {
    id: 'safe',
    name: 'Lo más seguro',
    description: 'Lo que menos sube y baja y menos ha caído en los peores momentos.',
    weights: { volatility_3y: 30, max_drawdown_5y: 25, sharpe_3y: 15, health: 10, thesis_score: 10, ter: 10 },
  },
  {
    id: 'income',
    name: 'Rentas (dividendos)',
    description: 'Empresas sólidas que pagan buenos dividendos. Solo acciones.',
    weights: { dividend_yield: 40, health: 15, thesis_score: 15, volatility_3y: 15, quality: 15 },
    kinds: ['stock'],
  },
]

export const KIND_LABEL: Record<AssetKind, string> = { stock: 'Acción', etf: 'ETF', fund: 'Fondo' }

export function formatStat(c: Criterion, v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  switch (c.format) {
    case 'pct':
      return `${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: c.key === 'ter' ? 2 : 1 })} %`
    case 'x':
      return `${v.toLocaleString('es-ES', { maximumFractionDigits: 1 })}×`
    case 'score5':
      return `${Math.round(v)}/5`
    case 'score100':
      return `${Math.round(v)}`
    default:
      return v.toLocaleString('es-ES', { maximumFractionDigits: 2 })
  }
}

/** ¿El criterio se aplica a este tipo de inversión? */
export const applies = (c: Criterion, kind: AssetKind) => !c.kinds || c.kinds.includes(kind)

/** Puntuación de 0 a 100 de cada inversión: media ponderada de su posición (percentil) en cada
 *  criterio frente a las demás del grupo. Los criterios sin dato no cuentan (se reparte su peso). */
export function score(assets: Asset[], weights: Weights): Map<number, { score: number; coverage: number }> {
  const active = CRITERIA.filter((c) => (weights[c.key] ?? 0) > 0)
  const pct = new Map<CriterionKey, Map<number, number>>()
  for (const c of active) {
    // El PER negativo (pérdidas) no es «barato»: queda fuera.
    const vals = assets
      .map((a) => ({ id: a.id, v: a.stats[c.key] }))
      .filter((x): x is { id: number; v: number } => x.v !== null && x.v !== undefined && !Number.isNaN(x.v) && !(c.key === 'pe' && x.v <= 0))
    vals.sort((a, b) => (c.better === 'high' ? a.v - b.v : b.v - a.v))
    const m = new Map<number, number>()
    vals.forEach((x, i) => m.set(x.id, vals.length > 1 ? (100 * i) / (vals.length - 1) : 50))
    pct.set(c.key, m)
  }
  const out = new Map<number, { score: number; coverage: number }>()
  const total = active.reduce((s, c) => s + (weights[c.key] ?? 0), 0)
  for (const a of assets) {
    let sum = 0
    let w = 0
    for (const c of active) {
      const p = pct.get(c.key)?.get(a.id)
      if (p === undefined) continue
      sum += p * (weights[c.key] ?? 0)
      w += weights[c.key] ?? 0
    }
    if (w > 0) out.set(a.id, { score: sum / w, coverage: total ? w / total : 0 })
  }
  return out
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path)
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    throw new Error(body?.detail ?? `Error ${r.status}`)
  }
  return r.json()
}

export const rankingsApi = {
  assets: () => get<Asset[]>('/api/rankings'),
  history: (ids: number[], years = 3) =>
    get<Record<string, { time: string; value: number }[]>>(`/api/rankings/history?${ids.map((i) => `ids=${i}`).join('&')}&years=${years}`),
}
