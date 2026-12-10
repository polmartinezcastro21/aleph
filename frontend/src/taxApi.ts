// Fiscalidad: ganancias por FIFO, resumen del IRPF y simulador de ventas.

import type { InstrumentType } from './api'

export type TaxRef = { id: number; name: string; ticker: string; isin: string | null; type: InstrumentType }
export type TaxLot = { acquired: string; quantity: number; cost: number; origin_instrument_id: number }

export type TaxDisposal = {
  id: number
  date: string
  instrument: TaxRef
  category: string
  quantity: number
  proceeds: number
  cost: number
  gain: number
  blocked_loss: number
  released_loss: number
  taxable: number
  lots: TaxLot[]
}

export type TaxDividend = {
  id: number
  date: string
  instrument: TaxRef
  gross: number
  fees: number
  withholding: number
  spanish: boolean
}

export type TaxTransfer = {
  date: string
  source: TaxRef
  target: TaxRef
  value: number
  cost: number
  deferred_gain: number
}

export type Carry = { year: number; bucket: 'gp' | 'rcm'; amount: number }

export type TaxYear = {
  year: number
  gains: number
  dividends: number
  cross_compensation: number
  carry_used: Carry[]
  carry_expired: Carry[]
  carry_out: Carry[]
  gp_balance: number
  rcm_balance: number
  base: number
  tax: number
  double_taxation: number
  withholding_es: number
  to_pay: number
  marginal_rate: number
}

export type TaxPosition = {
  instrument: TaxRef
  quantity: number
  cost: number
  value: number | null
  gain: number | null
  price_date: string | null
  recent_buy: string | null
  window_months: number
  deferred_loss: number
  lots: { acquired: string; quantity: number; cost: number; deferred_loss: number }[]
}

export type TaxReport = {
  years: TaxYear[]
  disposals: TaxDisposal[]
  dividends: TaxDividend[]
  transfers: TaxTransfer[]
  positions: TaxPosition[]
  warnings: string[]
}

export type SaleSimulation = {
  instrument: TaxRef
  quantity: number
  price_eur: number
  proceeds: number
  cost: number
  gain: number
  taxable: number
  lots: TaxLot[]
  year: number
  tax_before: number
  tax_after: number
  extra_tax: number
  blocked: boolean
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

export type TaxMonth = {
  month: string
  gains: number
  dividends: number
  withholding: number
  ytd_base_items: number
  ytd_tax: number
}

export const taxApi = {
  months: () => call<TaxMonth[]>('/api/tax/months'),
  report: () => call<TaxReport>('/api/tax/report'),
  priorLosses: () => call<Carry[]>('/api/tax/prior-losses'),
  savePriorLosses: (rows: Carry[]) =>
    call<Carry[]>('/api/tax/prior-losses', { method: 'PUT', body: JSON.stringify(rows) }),
  simulate: (instrument_id: number, quantity: number) =>
    call<SaleSimulation>('/api/tax/simulate', {
      method: 'POST',
      body: JSON.stringify({ instrument_id, quantity }),
    }),
}
