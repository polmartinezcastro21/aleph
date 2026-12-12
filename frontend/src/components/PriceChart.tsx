import { AreaSeries, ColorType, createChart, LineSeries, type IChartApi, type ISeriesApi } from 'lightweight-charts'
import { useEffect, useMemo, useRef, useState } from 'react'
import { onAppearanceChange } from '../appearance'
import { readings, rsi, sma } from '../technical'
import { Help } from './Help'

export type ChartPoint = { time: string; value: number }

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

type Toggles = { m50: boolean; m200: boolean; rsi: boolean }

function loadToggles(): Toggles {
  try {
    return { m50: false, m200: false, rsi: false, ...JSON.parse(localStorage.getItem('aleph.technical') ?? '{}') }
  } catch {
    return { m50: false, m200: false, rsi: false }
  }
}

/**
 * Gráfico de precio. Con `full` (toda la historia) se pueden añadir medias móviles y RSI: se
 * calculan con la historia completa para que existan desde el primer día que se ve.
 */
export function PriceChart({ data, full }: { data: ChartPoint[]; full?: ChartPoint[] }) {
  const container = useRef<HTMLDivElement>(null)
  const chart = useRef<IChartApi | null>(null)
  const series = useRef<ISeriesApi<'Area'> | null>(null)
  const lines = useRef<{ m50?: ISeriesApi<'Line'>; m200?: ISeriesApi<'Line'>; rsi?: ISeriesApi<'Line'> }>({})
  const [on, setOn] = useState<Toggles>(loadToggles)

  useEffect(() => {
    if (!container.current) return
    const accent = cssVar('--accent')
    chart.current = createChart(container.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: cssVar('--muted'),
        fontFamily: 'inherit',
        panes: { separatorColor: cssVar('--border') },
      },
      grid: {
        vertLines: { visible: false },
        horzLines: { color: cssVar('--border') },
      },
      rightPriceScale: { borderVisible: false },
      timeScale: { borderVisible: false },
      localization: { locale: 'es-ES' },
    })
    series.current = chart.current.addSeries(AreaSeries, {
      lineColor: accent,
      lineWidth: 2,
      topColor: `${accent}55`,
      bottomColor: `${accent}05`,
      priceLineVisible: false,
    })
    const stop = onAppearanceChange(() => {
      const a = cssVar('--accent')
      chart.current?.applyOptions({
        layout: { textColor: cssVar('--muted') },
        grid: { horzLines: { color: cssVar('--border') } },
      })
      series.current?.applyOptions({ lineColor: a, topColor: `${a}55`, bottomColor: `${a}05` })
    })
    return () => {
      stop()
      lines.current = {}
      chart.current?.remove()
    }
  }, [])

  const from = data[0]?.time
  const indicators = useMemo(() => {
    if (!full || full.length < 60) return null
    const cut = (s: ChartPoint[]) => s.filter((p) => !from || p.time >= from)
    return { m50: cut(sma(full, 50)), m200: cut(sma(full, 200)), rsi: cut(rsi(full)), readings: readings(full) }
  }, [full, from])

  useEffect(() => {
    series.current?.setData(data)
    const c = chart.current
    if (!c) return
    const specs = [
      { key: 'm50', color: '--warn', pane: 0 },
      { key: 'm200', color: '--good', pane: 0 },
      { key: 'rsi', color: '--accent', pane: 1 },
    ] as const
    for (const s of specs) {
      const show = !!indicators && on[s.key]
      const existing = lines.current[s.key]
      if (!show && existing) {
        c.removeSeries(existing)
        delete lines.current[s.key]
      }
      if (show) {
        const line =
          existing ??
          c.addSeries(LineSeries, { color: cssVar(s.color), lineWidth: s.key === 'rsi' ? 1 : 2, priceLineVisible: false, lastValueVisible: false }, s.pane)
        lines.current[s.key] = line
        line.setData(indicators[s.key])
        if (s.key === 'rsi' && !existing) {
          for (const level of [30, 70]) line.createPriceLine({ price: level, color: cssVar('--muted'), lineStyle: 2, lineWidth: 1, axisLabelVisible: true, title: '' })
        }
      }
    }
    const panes = c.panes()
    if (panes.length > 1) panes[1].setHeight(90)
    c.timeScale().fitContent()
  }, [data, indicators, on])

  const toggle = (k: keyof Toggles) => {
    const next = { ...on, [k]: !on[k] }
    setOn(next)
    try {
      localStorage.setItem('aleph.technical', JSON.stringify(next))
    } catch {
      // sin almacenamiento: se olvida al cerrar
    }
  }

  return (
    <>
      <div ref={container} className={`chart ${on.rsi && indicators ? 'with-pane' : ''}`} />
      {indicators && (
        <div className="tech-bar">
          <span className="small muted">
            Indicadores <Help topic="technical" />
          </span>
          <label className="small">
            <input type="checkbox" checked={on.m50} onChange={() => toggle('m50')} /> <span className="tech-dot warn" /> Media 50 sesiones
          </label>
          <label className="small">
            <input type="checkbox" checked={on.m200} onChange={() => toggle('m200')} /> <span className="tech-dot good" /> Media 200
          </label>
          <label className="small">
            <input type="checkbox" checked={on.rsi} onChange={() => toggle('rsi')} /> RSI
          </label>
          {(on.m50 || on.m200 || on.rsi) && indicators.readings.length > 0 && (
            <ul className="tech-readings small">
              {indicators.readings.map((r) => (
                <li key={r.text} className={r.tone}>
                  {r.text}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </>
  )
}
