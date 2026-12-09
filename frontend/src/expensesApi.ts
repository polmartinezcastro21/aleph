// Gestor de gastos: movimientos del banco, categorías, presupuestos y ahorro.

export type CategoryKind = 'expense' | 'income' | 'transfer'

export type Category = { id: number; name: string; kind: CategoryKind; monthly_budget: number | null }

export type Movement = {
  id: number
  date: string
  description: string
  amount: number
  account: string | null
  category_id: number | null
  categorized_by: 'user' | 'rule' | 'keyword' | 'ai' | null
}

export type MonthTotals = {
  month: string
  income: number
  expenses: number
  invested: number
  savings: number
  savings_rate: number | null
}

export type CategorySummary = {
  category_id: number | null
  name: string
  kind: CategoryKind | null
  amount: number
  average: number
  budget: number | null
}

export type ExpensesSummary = {
  month: string
  months: MonthTotals[]
  current: MonthTotals
  categories: CategorySummary[]
  merchants: { name: string; amount: number; count: number }[]
  savings_capacity: number | null
  uncategorized: number
  total_movements: number
}

export type BankImport = {
  needs_mapping: boolean
  columns: string[]
  mapping: Record<string, number[]>
  field_labels: Record<string, string>
  created: number
  duplicates: number
  categorized: number
  skipped: number
}

export type Rule = { id: number; pattern: string; category_id: number }

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const json = typeof init?.body === 'string'
  const r = await fetch(path, { ...init, headers: json ? { 'Content-Type': 'application/json' } : undefined })
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    const d = body?.detail
    throw new Error(Array.isArray(d) ? d.map((x) => x.msg).join('; ') : (d ?? `Error ${r.status}`))
  }
  if (r.status === 204) return undefined as T
  return r.json()
}

export const expensesApi = {
  categories: () => call<Category[]>('/api/expenses/categories'),
  createCategory: (body: { name: string; kind: CategoryKind; monthly_budget?: number | null }) =>
    call<Category>('/api/expenses/categories', { method: 'POST', body: JSON.stringify(body) }),
  setBudget: (id: number, budget: number | null) =>
    call<Category>(`/api/expenses/categories/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(budget === null ? { clear_budget: true } : { monthly_budget: budget }),
    }),
  deleteCategory: (id: number) => call<void>(`/api/expenses/categories/${id}`, { method: 'DELETE' }),
  rules: () => call<Rule[]>('/api/expenses/rules'),
  deleteRule: (id: number) => call<void>(`/api/expenses/rules/${id}`, { method: 'DELETE' }),
  movements: (params: { month?: string; category_id?: number; uncategorized?: boolean; q?: string }) => {
    const qs = new URLSearchParams()
    if (params.month) qs.set('month', params.month)
    if (params.category_id !== undefined) qs.set('category_id', String(params.category_id))
    if (params.uncategorized) qs.set('uncategorized', 'true')
    if (params.q) qs.set('q', params.q)
    return call<Movement[]>(`/api/expenses/movements?${qs}`)
  },
  addMovement: (body: { date: string; description: string; amount: number; category_id: number | null }) =>
    call<Movement>('/api/expenses/movements', { method: 'POST', body: JSON.stringify(body) }),
  setCategory: (id: number, category_id: number | null, remember: boolean) =>
    call<{ movement: Movement; also_changed: number; pattern: string }>(`/api/expenses/movements/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ category_id, remember }),
    }),
  deleteMovement: (id: number) => call<void>(`/api/expenses/movements/${id}`, { method: 'DELETE' }),
  importStatement: (file: File, account: string, mapping?: Record<string, number[]>) => {
    const form = new FormData()
    form.append('file', file)
    if (account) form.append('account', account)
    if (mapping) form.append('mapping', JSON.stringify(mapping))
    return call<BankImport>('/api/expenses/import', { method: 'POST', body: form })
  },
  classifyAi: () => call<{ classified: number; remaining: number }>('/api/expenses/classify-ai', { method: 'POST' }),
  summary: (month: string) => call<ExpensesSummary>(`/api/expenses/summary?month=${month}`),
}
