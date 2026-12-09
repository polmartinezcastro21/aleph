// Planificación: reparto objetivo, aportaciones y simulador.

export type PlanRow = { instrument_id: number; name: string; value: number; weight: number; target: number; drift: number }
export type PlanRisk = { volatility: number; risk_class: number; word: string; sentence: string }
export type PlanState = {
  total: number
  target_sum: number
  max_drift: number
  rows: PlanRow[]
  risk_now: PlanRisk | null
  risk_target: PlanRisk | null
}
export type Move = { instrument_id: number; name: string; amount: number; weight_before: number; weight_after: number; target: number }
export type Source = { id: number; name: string; currency: string; years: number; with_dividends: boolean | null; annual_return: number; annual_volatility: number }

export type SimInput = {
  index_id: number
  initial: number
  monthly: number
  years: number
  annual_increase: number
  equity_share: number
  bond_return: number
  bond_volatility: number
  costs: number
  inflation: number
  goal: number | null
}

export type SimResult = {
  years: number[]
  contributed: number[]
  percentiles: Record<string, number[]>
  percentiles_real: Record<string, number[]>
  prob_goal: number | null
  prob_loss: number
  median_worst_drawdown: number
  history_months: number
  history_from: string | null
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

export const planningApi = {
  plan: (pid: number) => call<PlanState>(`/api/portfolios/${pid}/plan`),
  setTargets: (pid: number, targets: { instrument_id: number; percent: number }[]) =>
    call<PlanState>(`/api/portfolios/${pid}/targets`, { method: 'PUT', body: JSON.stringify(targets) }),
  contribution: (pid: number, amount: number, allowSells: boolean) =>
    call<{ amount: number; moves: Move[] }>(`/api/portfolios/${pid}/contribution`, {
      method: 'POST',
      body: JSON.stringify({ amount, allow_sells: allowSells }),
    }),
  sources: () => call<Source[]>('/api/planning/sources'),
  simulate: (input: SimInput) => call<SimResult>('/api/planning/simulate', { method: 'POST', body: JSON.stringify(input) }),
}
