import { useEffect, useState } from 'react'
import { formatMoney } from '../format'
import { Help } from './Help'
import { LineChart } from './LineChart'

type Portfolio = {
  key: string
  name: string
  equity: number
  sentence: string
  funds: { id: number; name: string; weight: number }[]
  simulation: { start: string | null; history: { time: string; value: number }[]; annual?: number | null; max_drawdown?: number; worst_12m?: number | null; years?: number }
  live: { start: string | null; value: number | null; return: number | null }
}

const COLORS = ['--bad', '--warn', '--accent', '--good', '--muted']
const pct = (v: number | null | undefined, d = 1) =>
  v === null || v === undefined ? '—' : `${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: d, minimumFractionDigits: d })} %`

/** Carteras de fondos en directo: lo que se gana y lo que se sufre con cada reparto. */
export function FundPortfolios() {
  const [data, setData] = useState<Portfolio[] | null>(null)

  useEffect(() => {
    fetch('/api/strategies/funds')
      .then((r) => (r.ok ? r.json() : []))
      .then(setData)
      .catch(() => setData([]))
  }, [])

  if (!data || data.length === 0) return null
  const start = data[0].simulation.start
  const liveStart = data.find((p) => p.live.start)?.live.start

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>
            Carteras de fondos en directo <Help topic="fund_portfolios" />
          </h2>
          <p className="muted small">
            Los repartos clásicos de la inversión indexada, hechos con fondos de Vanguard que puedes comprar en MyInvestor. Así les
            habría ido a 10.000 € desde {start ? new Date(start).toLocaleDateString('es-ES', { month: 'long', year: 'numeric' }) : '2019'},
            volviendo cada mes a su reparto.
          </p>
        </div>
      </div>
      <LineChart height={260} series={data.map((p, i) => ({ name: p.name, color: COLORS[i % COLORS.length], data: p.simulation.history }))} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Cartera</th>
              <th className="num">Al año</th>
              <th className="num">Peor caída</th>
              <th className="num">Peor año</th>
              <th className="num">10.000 € hoy</th>
              <th className="num">En directo</th>
            </tr>
          </thead>
          <tbody>
            {data.map((p, i) => {
              const last = p.simulation.history[p.simulation.history.length - 1]?.value
              return (
                <tr key={p.key} className="static">
                  <td>
                    <span className="tech-dot" style={{ background: `var(${COLORS[i % COLORS.length]})` }} /> <b>{p.name}</b>
                    <div className="muted small">{p.funds.map((f) => `${f.weight} % ${f.name.replace(/ (Idx|Index|UCITS).*$/, '')}`).join(' · ')}</div>
                  </td>
                  <td className="num">{pct(p.simulation.annual)}</td>
                  <td className="num bad">{pct(p.simulation.max_drawdown, 0)}</td>
                  <td className="num bad">{pct(p.simulation.worst_12m, 0)}</td>
                  <td className="num">{last ? formatMoney(last) : '—'}</td>
                  <td className="num">{p.live.return === null ? '—' : pct(p.live.return)}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Más acciones = más rentabilidad a largo plazo, pero caídas más grandes por el camino. «Peor caída»: lo máximo que llegó a
        perder desde un máximo; «peor año»: los peores 12 meses seguidos. «En directo» se sigue con precios reales desde el{' '}
        {liveStart ? new Date(liveStart).toLocaleDateString('es-ES') : 'primer día'}. Rentabilidades pasadas, con comisiones ya
        descontadas por los fondos; no garantizan las futuras.
      </p>
    </section>
  )
}
