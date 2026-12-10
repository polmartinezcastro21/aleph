import { ColorType, createChart, LineSeries, type IChartApi, type ISeriesApi } from 'lightweight-charts'
import { useEffect, useRef } from 'react'
import { onAppearanceChange } from '../appearance'

export type LineData = {
  name: string
  color: string // nombre de variable CSS, p. ej. '--accent'
  data: { time: string; value: number }[]
  dashed?: boolean
}

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

/** Gráfico de varias líneas con leyenda (p. ej. valor de la cartera vs. dinero aportado). */
export function LineChart({ series, height = 320 }: { series: LineData[]; height?: number }) {
  const container = useRef<HTMLDivElement>(null)
  const chart = useRef<IChartApi | null>(null)
  const lines = useRef<ISeriesApi<'Line'>[]>([])

  useEffect(() => {
    if (!container.current) return
    chart.current = createChart(container.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: cssVar('--muted'),
        fontFamily: 'inherit',
      },
      grid: { vertLines: { visible: false }, horzLines: { color: cssVar('--border') } },
      rightPriceScale: { borderVisible: false },
      timeScale: { borderVisible: false },
      localization: { locale: 'es-ES' },
    })
    const stop = onAppearanceChange(() =>
      chart.current?.applyOptions({
        layout: { textColor: cssVar('--muted') },
        grid: { horzLines: { color: cssVar('--border') } },
      }),
    )
    return () => {
      stop()
      chart.current?.remove()
      chart.current = null
      lines.current = []
    }
  }, [])

  // Al cambiar de estilo se vuelven a pintar las líneas con los colores nuevos.
  const seriesRef = useRef(series)
  useEffect(() => {
    seriesRef.current = series
  }, [series])
  useEffect(
    () =>
      onAppearanceChange(() => {
        lines.current.forEach((l, i) => {
          const s = seriesRef.current[i]
          if (s) l.applyOptions({ color: cssVar(s.color) })
        })
      }),
    [],
  )

  useEffect(() => {
    const c = chart.current
    if (!c) return
    lines.current.forEach((l) => c.removeSeries(l))
    lines.current = series.map((s) => {
      const line = c.addSeries(LineSeries, {
        color: cssVar(s.color),
        lineWidth: 2,
        lineStyle: s.dashed ? 2 : 0,
        priceLineVisible: false,
        lastValueVisible: false,
      })
      line.setData(s.data)
      return line
    })
    c.timeScale().fitContent()
  }, [series])

  return (
    <div>
      <div className="legend">
        {series.map((s) => (
          <span key={s.name}>
            <i style={{ background: `var(${s.color})` }} className={s.dashed ? 'dashed' : ''} />
            {s.name}
          </span>
        ))}
      </div>
      <div ref={container} className="chart" style={{ height }} />
    </div>
  )
}
