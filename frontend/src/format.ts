const dateFmt = new Intl.DateTimeFormat('es-ES', { day: '2-digit', month: 'short', year: 'numeric' })

export function formatPrice(value: number | string | null, currency = 'EUR'): string {
  if (value === null) return '—'
  const n = Number(value)
  return new Intl.NumberFormat('es-ES', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: Math.abs(n) < 10 ? 4 : 2,
  }).format(n)
}

export function formatPercent(value: number): string {
  return new Intl.NumberFormat('es-ES', {
    style: 'percent',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
    signDisplay: 'exceptZero',
  }).format(value)
}

export function formatDate(iso: string | null): string {
  return iso ? dateFmt.format(new Date(iso)) : '—'
}

/** Importes de dinero: siempre con 2 decimales (los precios de fondos usan formatPrice). */
export function formatMoney(value: number): string {
  return new Intl.NumberFormat('es-ES', {
    style: 'currency',
    currency: 'EUR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value)
}
