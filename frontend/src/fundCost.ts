import type { FundRow } from './fundsApi'

/**
 * Lo que te cuesta de verdad un fondo al año (más bajo es mejor): lo que se queda por detrás del
 * ETF de referencia de su índice, más la comisión de esa referencia (si no, la referencia
 * parecería gratis). Si no se puede medir bien, su comisión (TER).
 */
export function realCost(r: FundRow, all: FundRow[]): number | null {
  const ter = r.expense_ratio !== null ? r.expense_ratio / 100 : null
  const m = r.metrics
  if (r.benchmark_id === null || r.id === r.benchmark_id) return ter
  const td = m.tracking_difference
  const ref = all.find((x) => x.id === r.benchmark_id)
  // Solo vale comparar con la referencia si copian exactamente el mismo índice: un FTSE frente a
  // un MSCI, o una versión cubierta a euros, rinden distinto aunque no cuesten más.
  const sameIndex = !!ref && !!r.index_name && r.index_name === ref.index_name
  if (!sameIndex || td === null || td === undefined || m.benchmark_fit_warning || m.history_years < 2) return ter
  const refTer = ref.expense_ratio != null ? ref.expense_ratio / 100 : 0.002
  return Math.max(refTer - td, 0)
}
