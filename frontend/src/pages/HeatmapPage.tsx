import { useEffect, useMemo, useRef, useState } from 'react'
import { sectorEs } from '../analysisApi'
import { Help } from '../components/Help'
import { squarify } from '../treemap'

type Period = '1d' | '1w' | '1m' | 'ytd' | '1y'
type Cell = { id: number; name: string; ticker: string; sector: string | null; market_cap_eur: number; date: string; changes: Record<Period, number | null> }

const UNIVERSES = { es: 'España', eu: 'Europa', us: 'EE. UU.', mine: 'Añadidas por mí' } as const
const PERIODS: Record<Period, { label: string; scale: number }> = {
  '1d': { label: 'Hoy', scale: 0.03 },
  '1w': { label: 'Semana', scale: 0.06 },
  '1m': { label: 'Mes', scale: 0.1 },
  ytd: { label: 'Este año', scale: 0.3 },
  '1y': { label: '1 año', scale: 0.4 },
}
const HEIGHT = 560

/** Verde si sube, rojo si baja; más intenso cuanto más se mueve (hasta `scale`). */
function color(v: number | null, scale: number): string {
  if (v === null) return 'var(--hover)'
  const t = Math.min(Math.abs(v) / scale, 1)
  const base = v >= 0 ? 'var(--good)' : 'var(--bad)'
  return `color-mix(in srgb, ${base} ${Math.round(18 + t * 72)}%, var(--surface))`
}

const pct = (v: number | null) =>
  v === null ? '—' : `${v > 0 ? '+' : ''}${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: 1, minimumFractionDigits: 1 })} %`
const short = (name: string) =>
  name.replace(/,?\s+(S\.A\.?|SA|S\.E\.|SE|Inc\.?|N\.V\.?|NV|plc|AG|Corporation|Corp\.?|Holdings?|Group|S\.p\.A\.|SpA)(\W.*)?$/i, '')

/** Mapa de calor: cada empresa es un rectángulo del tamaño de su capitalización, coloreado por lo que se ha movido. */
export function HeatmapPage({ onOpen }: { onOpen: (id: number) => void }) {
  const [universe, setUniverse] = useState<keyof typeof UNIVERSES>('es')
  const [period, setPeriod] = useState<Period>('1d')
  const [loaded, setLoaded] = useState<{ universe: string; cells: Cell[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [width, setWidth] = useState(900)
  const box = useRef<HTMLDivElement>(null)
  // Mientras llega el mercado nuevo, no se enseña el anterior.
  const cells = loaded?.universe === universe ? loaded.cells : null

  useEffect(() => {
    fetch(`/api/rankings/heatmap?universe=${universe}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
      .then((cells: Cell[]) => setLoaded({ universe, cells }))
      .catch((e) => setError((e as Error).message))
  }, [universe])

  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    ro.observe(box.current)
    return () => ro.disconnect()
  }, [])

  const layout = useMemo(() => {
    if (!cells) return []
    const bySector = new Map<string, Cell[]>()
    for (const c of cells) bySector.set(c.sector ?? 'Sin sector', [...(bySector.get(c.sector ?? 'Sin sector') ?? []), c])
    const sectors = [...bySector.entries()].map(([name, list]) => ({ name, list, size: list.reduce((a, c) => a + c.market_cap_eur, 0) }))
    // En el móvil, el mapa es más alto que ancho para que se lean los nombres.
    const height = width < 600 ? 900 : HEIGHT
    return squarify(sectors, (s) => s.size, { x: 0, y: 0, w: width, h: height }).map((s) => ({
      ...s,
      cells: squarify(s.item.list, (c) => c.market_cap_eur, { x: s.x + 1, y: s.y + 16, w: Math.max(s.w - 2, 0), h: Math.max(s.h - 17, 0) }),
    }))
  }, [cells, width])

  const stats = useMemo(() => {
    if (!cells) return null
    const v = cells.map((c) => c.changes[period]).filter((x): x is number => x !== null)
    const up = v.filter((x) => x > 0).length
    // Media ponderada por tamaño: lo que habría hecho el conjunto.
    const w = cells.filter((c) => c.changes[period] !== null)
    const total = w.reduce((a, c) => a + c.market_cap_eur, 0)
    const avg = total ? w.reduce((a, c) => a + c.market_cap_eur * (c.changes[period] as number), 0) / total : null
    return { up, down: v.length - up, avg }
  }, [cells, period])

  const scale = PERIODS[period].scale
  const height = width < 600 ? 900 : HEIGHT

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Mapa del mercado <Help topic="heatmap" /></h2>
            <p className="muted small">
              Cada rectángulo es una empresa, más grande cuanto más vale en bolsa, agrupadas por sector. Verde si ha subido, rojo si
              ha bajado. Pulsa una para ver su ficha.
            </p>
          </div>
        </div>
        <div className="heatmap-controls">
          <div className="segmented small" role="group" aria-label="Mercado">
            {(Object.keys(UNIVERSES) as (keyof typeof UNIVERSES)[]).map((u) => (
              <button key={u} className={u === universe ? 'active' : ''} onClick={() => setUniverse(u)}>
                {UNIVERSES[u]}
              </button>
            ))}
          </div>
          <div className="segmented small" role="group" aria-label="Periodo">
            {(Object.keys(PERIODS) as Period[]).map((p) => (
              <button key={p} className={p === period ? 'active' : ''} onClick={() => setPeriod(p)}>
                {PERIODS[p].label}
              </button>
            ))}
          </div>
          {stats && (
            <span className="small">
              <span className="good">{stats.up} suben</span> · <span className="bad">{stats.down} bajan</span> · en conjunto{' '}
              <b className={stats.avg !== null && stats.avg >= 0 ? 'good' : 'bad'}>{pct(stats.avg)}</b>
            </span>
          )}
        </div>
        {error && <p className="banner bad">{error}</p>}
        <div ref={box} className="heatmap" style={{ height }}>
          {!cells && <p className="muted">Cargando…</p>}
          {cells?.length === 0 && <p className="muted">No hay empresas con precio reciente en este mercado.</p>}
          {layout.map((s) => (
            <div key={s.item.name}>
              <div className="heatmap-sector" style={{ left: s.x, top: s.y, width: s.w, height: s.h }}>
                {s.w > 60 && <span>{sectorEs(s.item.name === 'Sin sector' ? null : s.item.name)}</span>}
              </div>
              {s.cells.map((c) => {
                const v = c.item.changes[period]
                const big = c.w > 70 && c.h > 34
                return (
                  <button
                    key={c.item.id}
                    className="heatmap-cell"
                    style={{ left: c.x, top: c.y, width: c.w, height: c.h, background: color(v, scale) }}
                    title={`${c.item.name}: ${pct(v)}`}
                    onClick={() => onOpen(c.item.id)}
                  >
                    {c.w > 34 && c.h > 18 && (
                      <>
                        <span className={big ? 'heatmap-name' : 'heatmap-name small'}>{big ? short(c.item.name) : c.item.ticker.split('.')[0]}</span>
                        {c.h > 30 && <span className="heatmap-pct">{pct(v)}</span>}
                      </>
                    )}
                  </button>
                )
              })}
            </div>
          ))}
        </div>
        <p className="muted small">
          Color más intenso cuanto más se ha movido (al máximo con un {pct(scale).replace('+', '±')}). Los cambios incluyen los
          dividendos y se miden en la moneda de cada empresa.
        </p>
      </section>
    </div>
  )
}
