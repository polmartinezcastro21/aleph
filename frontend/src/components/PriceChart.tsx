import { AreaSeries, ColorType, createChart, type IChartApi, type ISeriesApi } from 'lightweight-charts'
import { useEffect, useRef } from 'react'
import { onAppearanceChange } from '../appearance'

export type ChartPoint = { time: string; value: number }

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export function PriceChart({ data }: { data: ChartPoint[] }) {
  const container = useRef<HTMLDivElement>(null)
  const chart = useRef<IChartApi | null>(null)
  const series = useRef<ISeriesApi<'Area'> | null>(null)

  useEffect(() => {
    if (!container.current) return
    const accent = cssVar('--accent')
    chart.current = createChart(container.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: cssVar('--muted'),
        fontFamily: 'inherit',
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
      chart.current?.remove()
    }
  }, [])

  useEffect(() => {
    series.current?.setData(data)
    chart.current?.timeScale().fitContent()
  }, [data])

  return <div ref={container} className="chart" />
}
