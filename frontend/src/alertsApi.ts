// Alertas, lista de seguimiento e informes.

export type AlertItem = {
  id: number
  kind: string
  severity: 'info' | 'aviso' | 'grave'
  title: string
  detail: string | null
  instrument_id: number | null
  instrument_name: string | null
  instrument_type: 'stock' | 'fund' | 'etf' | 'index' | null
  created_at: string
  read: boolean
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { ...init, headers: { 'Content-Type': 'application/json' } })
  if (!r.ok) {
    const body = await r.json().catch(() => null)
    throw new Error(body?.detail ?? `Error ${r.status}`)
  }
  return r.status === 204 ? (undefined as T) : r.json()
}

export const alertsApi = {
  list: () => call<AlertItem[]>('/api/alerts'),
  unread: () => call<{ unread: number }>('/api/alerts/unread'),
  markRead: (ids?: number[]) => call<{ marked: number }>('/api/alerts/read', { method: 'POST', body: JSON.stringify({ ids: ids ?? null }) }),
  check: () => call<{ new: number }>('/api/alerts/check', { method: 'POST' }),
  watchlist: () => call<number[]>('/api/watchlist'),
  follow: (id: number) => call<void>(`/api/watchlist/${id}`, { method: 'PUT' }),
  unfollow: (id: number) => call<void>(`/api/watchlist/${id}`, { method: 'DELETE' }),
  reports: () => call<{ name: string; size_kb: number }[]>('/api/reports'),
  createReport: (year: number, month: number) => call<{ name: string }>('/api/reports', { method: 'POST', body: JSON.stringify({ year, month }) }),
}

export const KIND_LABEL: Record<string, string> = {
  caida_dia: 'Caída en un día',
  caida_maximo: 'Caída desde máximos',
  analistas: 'Analistas',
  riesgo: 'Señal de riesgo',
  noticia: 'Noticia',
  sistema: 'Actualización de datos',
}
