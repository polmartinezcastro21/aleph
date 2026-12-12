// Indicadores técnicos sencillos: medias móviles y RSI, con su lectura en frases.
import type { ChartPoint } from './components/PriceChart'

/** Media de las últimas `n` sesiones en cada día (empieza cuando hay `n` datos). */
export function sma(points: ChartPoint[], n: number): ChartPoint[] {
  const out: ChartPoint[] = []
  let sum = 0
  points.forEach((p, i) => {
    sum += p.value
    if (i >= n) sum -= points[i - n].value
    if (i >= n - 1) out.push({ time: p.time, value: sum / n })
  })
  return out
}

/** RSI de Wilder (14 sesiones): de 0 a 100. Más de 70 = ha subido muy deprisa; menos de 30, al revés. */
export function rsi(points: ChartPoint[], n = 14): ChartPoint[] {
  const out: ChartPoint[] = []
  let gain = 0
  let loss = 0
  for (let i = 1; i < points.length; i++) {
    const ch = points[i].value - points[i - 1].value
    const g = Math.max(ch, 0)
    const l = Math.max(-ch, 0)
    if (i <= n) {
      gain += g / n
      loss += l / n
    } else {
      gain = (gain * (n - 1) + g) / n
      loss = (loss * (n - 1) + l) / n
    }
    if (i >= n) out.push({ time: points[i].time, value: loss === 0 ? 100 : 100 - 100 / (1 + gain / loss) })
  }
  return out
}

export type Reading = { tone: 'good' | 'warn' | 'bad' | 'neutral'; text: string }

/** Lo que dicen los indicadores hoy, en frases. */
export function readings(points: ChartPoint[]): Reading[] {
  if (points.length < 60) return []
  const out: Reading[] = []
  const price = points[points.length - 1].value
  const m50 = sma(points, 50)
  const m200 = sma(points, 200)
  const last200 = m200[m200.length - 1]?.value
  if (last200) {
    const gap = price / last200 - 1
    out.push(
      gap >= 0
        ? { tone: 'good', text: `Cotiza un ${(gap * 100).toFixed(0)} % por encima de su media de 200 sesiones: tendencia de fondo alcista.` }
        : { tone: 'bad', text: `Cotiza un ${(-gap * 100).toFixed(0)} % por debajo de su media de 200 sesiones: tendencia de fondo bajista.` },
    )
  }
  // Cruce de medias en los últimos 3 meses (63 sesiones).
  if (m200.length > 63) {
    const byTime = new Map(m50.map((p) => [p.time, p.value]))
    const diffs = m200.slice(-64).map((p) => (byTime.get(p.time) ?? p.value) - p.value)
    for (let i = diffs.length - 1; i > 0; i--) {
      if (diffs[i - 1] < 0 && diffs[i] >= 0) {
        out.push({ tone: 'good', text: 'En los últimos 3 meses la media de 50 sesiones ha cruzado hacia arriba la de 200 («cruce dorado»).' })
        break
      }
      if (diffs[i - 1] > 0 && diffs[i] <= 0) {
        out.push({ tone: 'bad', text: 'En los últimos 3 meses la media de 50 sesiones ha cruzado hacia abajo la de 200 («cruce de la muerte»).' })
        break
      }
    }
  }
  const r = rsi(points)
  const lastRsi = r[r.length - 1]?.value
  if (lastRsi !== undefined) {
    const v = lastRsi.toFixed(0)
    out.push(
      lastRsi >= 70
        ? { tone: 'warn', text: `RSI ${v}: ha subido muy deprisa («sobrecompra»). A veces le sigue un respiro.` }
        : lastRsi <= 30
          ? { tone: 'warn', text: `RSI ${v}: ha bajado muy deprisa («sobreventa»). A veces le sigue un rebote.` }
          : { tone: 'neutral', text: `RSI ${v}: ni sobrecomprada ni sobrevendida.` },
    )
  }
  return out
}
