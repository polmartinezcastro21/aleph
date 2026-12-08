// Tipos y llamadas de Noticias.

export type NewsItem = {
  id: number
  title: string
  url: string
  source: string | null
  published_at: string
  analyzed: boolean
  relevant: boolean | null
  sentiment: number | null
  topic: string | null
  topic_label: string | null
  summary: string | null
  instrument_id?: number
  ticker?: string
  company?: string
}

export type NewsSummary = Record<string, { count: number; avg_sentiment: number; positive: number; negative: number }>

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path)
  if (!r.ok) throw new Error(`Error ${r.status}`)
  return r.json()
}

export const newsApi = {
  status: () => get<{ model: string; ai_available: boolean; topics: Record<string, string> }>('/api/news/status'),
  latest: (days: number, mood?: 'pos' | 'neg') => get<NewsItem[]>(`/api/news/latest?days=${days}${mood ? `&mood=${mood}` : ''}`),
  summary: (days = 30) => get<NewsSummary>(`/api/news/summary?days=${days}`),
  company: (id: number) => get<NewsItem[]>(`/api/news/company/${id}`),
}

export function moodOf(s: number | null): { label: string; cls: string } {
  if (s === null) return { label: 'sin analizar', cls: 'muted' }
  if (s >= 0.3) return { label: 'positiva', cls: 'good' }
  if (s <= -0.3) return { label: 'negativa', cls: 'bad' }
  return { label: 'neutra', cls: 'muted' }
}
