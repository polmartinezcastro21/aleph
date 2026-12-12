import type { ScreenerRow, Universe } from './analysisApi'

// Las mismas reglas que el servidor (backend/app/screens.py): si se cambia una, hay que cambiar la otra.
export type Rule = { field: string; op: 'gte' | 'lte' | 'eq' | 'ne'; value: number | string | null }
export type Screen = { id: number; name: string; universe: Universe; rules: Rule[]; alert: boolean }

export type Row = ScreenerRow & { thesis?: string }

function valueOf(row: Row, field: string): unknown {
  if (field.includes('.')) {
    const [group, key] = field.split('.', 2)
    return ((row as unknown as Record<string, Record<string, unknown> | undefined>)[group] ?? {})[key]
  }
  return (row as unknown as Record<string, unknown>)[field]
}

export function passes(row: Row, rule: Rule): boolean {
  const v = valueOf(row, rule.field)
  if (rule.op === 'ne') return v !== rule.value
  if (v === null || v === undefined) return false
  if (rule.op === 'eq') return v === rule.value
  if (typeof v !== 'number' || typeof rule.value !== 'number') return false
  return rule.op === 'gte' ? v >= rule.value : v <= rule.value
}

