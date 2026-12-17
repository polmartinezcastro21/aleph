import { useEffect, useState } from 'react'
import { Help } from '../components/Help'
import { LineChart, type LineData } from '../components/LineChart'
import { formatMoney } from '../format'
import { FundPortfolios } from '../components/FundPortfolios'

type Holding = { id: number; name: string; ticker: string; price: number; return: number | null }
type Strategy = {
  key: string
  name: string
  rule: string
  lab: string
  start: string | null
  rebalances: number
  last_rebalance: string | null
  value: number | null
  return: number | null
  vs_benchmark?: number | null
  holdings: Holding[]
  companies: number
  history: { time: string; value: number }[]
}
type Data = { start_value: number; strategies: Strategy[]; benchmark: Strategy }

const COLORS = ['--accent', '--good', '--warn', '--bad', '--text']
const pct = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : `${v > 0 ? '+' : ''}${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: 1 })} %`
const cls = (v: number | null | undefined) => (v === null || v === undefined || Math.abs(v) < 1e-9 ? '' : v > 0 ? 'good' : 'bad')
const day = (d: string | null) => (d ? new Date(d).toLocaleDateString('es-ES', { day: 'numeric', month: 'long', year: 'numeric' }) : '—')

/** Estrategias en directo: carteras ficticias que cada mes compran las 10 primeras de una regla. */
export function StrategiesPage({ onOpen }: { onOpen: (id: number) => void }) {
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [open, setOpen] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/strategies')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
      .then(setData)
      .catch((e) => setError((e as Error).message))
  }, [])

  if (error) return <p className="banner bad">{error}</p>
  if (!data) return <p className="muted">Cargando (la primera vez eligen sus empresas: tarda unos segundos)…</p>

  const b = data.benchmark
  const days = b.history.length
  const series: LineData[] = [
    ...data.strategies.map((s, i) => ({ name: s.name, color: COLORS[i % COLORS.length], data: s.history })),
    { name: b.name, color: '--muted', data: b.history, dashed: true },
  ]
  const ranked = [...data.strategies].sort((x, y) => (y.return ?? -9) - (x.return ?? -9))

  return (
    <div className="stack">
      <FundPortfolios />
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Reglas para elegir acciones <Help topic="strategies" /></h2>
            <p className="muted small">
              Carteras ficticias de {formatMoney(data.start_value)} que cada mes «compran» las 10 primeras empresas de una regla. Se
              siguen con precios reales desde el {day(b.start)}: es la prueba honesta de nuestras puntuaciones, porque nadie conoce
              el futuro.
            </p>
          </div>
        </div>
        {days < 20 && (
          <p className="banner warn small">
            Acaban de empezar: hasta dentro de unos meses los resultados son puro ruido. Lo interesante será ver, dentro de uno o
            dos años, qué reglas baten a la referencia de forma constante.
          </p>
        )}
        {days > 1 && <LineChart series={series} height={280} />}
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Estrategia</th>
                <th className="num">Valor</th>
                <th className="num">Desde el inicio</th>
                <th className="num">Frente a «Todas»</th>
              </tr>
            </thead>
            <tbody>
              {ranked.map((s) => (
                <tr key={s.key} onClick={() => setOpen(open === s.key ? null : s.key)}>
                  <td>
                    <b>{s.name}</b>
                    <div className="muted small">{s.rule}</div>
                  </td>
                  <td className="num">{s.value !== null ? formatMoney(s.value) : '—'}</td>
                  <td className={`num ${cls(s.return)}`}>{pct(s.return)}</td>
                  <td className={`num ${cls(s.vs_benchmark)}`}>{pct(s.vs_benchmark)}</td>
                </tr>
              ))}
              <tr className="static">
                <td>
                  <span className="muted">{b.name}</span>
                  <div className="muted small">{b.rule} ({b.companies} empresas)</div>
                </td>
                <td className="num">{b.value !== null ? formatMoney(b.value) : '—'}</td>
                <td className={`num ${cls(b.return)}`}>{pct(b.return)}</td>
                <td className="num">—</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="muted small">Pulsa una estrategia para ver qué empresas tiene este mes.</p>
      </section>

      {data.strategies
        .filter((s) => s.key === open)
        .map((s) => (
          <section key={s.key} className="card">
            <div className="card-head">
              <div>
                <h2>{s.name}</h2>
                <p className="muted small">
                  {s.rule} Última compra: {day(s.last_rebalance)} ({s.rebalances} {s.rebalances === 1 ? 'compra' : 'compras'} desde el
                  inicio).
                </p>
              </div>
            </div>
            <p className="small">💡 {s.lab}</p>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Empresa</th>
                    <th className="num">Comprada a</th>
                    <th className="num">Desde la compra</th>
                  </tr>
                </thead>
                <tbody>
                  {s.holdings.map((h) => (
                    <tr key={h.id} onClick={() => onOpen(h.id)}>
                      <td>
                        {h.name} <span className="muted small mono">{h.ticker}</span>
                      </td>
                      <td className="num">{h.price.toLocaleString('es-ES', { maximumFractionDigits: 2 })}</td>
                      <td className={`num ${cls(h.return)}`}>{pct(h.return)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))}

      <div className="alerts">
        <b>Cómo leer esto:</b>
        <ul>
          <li>Cada estrategia empieza con el mismo dinero y reparte a partes iguales entre sus 10 empresas. Cada mes vende todo y compra las 10 nuevas primeras.</li>
          <li>«Todas» es la referencia: la media de todas las empresas grandes que analiza Aleph, calculada igual. Una regla solo sirve si la bate de forma constante.</li>
          <li>Se usan precios con dividendos incluidos, en la moneda de cada empresa (sin el efecto del cambio de divisa) y sin comisiones ni impuestos: en la vida real, cambiar cada mes cuesta dinero.</li>
          <li>No son recomendaciones: son experimentos para saber qué puntuaciones de Aleph merecen tu confianza.</li>
        </ul>
      </div>
    </div>
  )
}
