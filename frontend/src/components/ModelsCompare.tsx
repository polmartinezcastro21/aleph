import { useEffect, useMemo, useState } from 'react'
import { formatMoney } from '../format'
import { planningApi, type ModelsComparison } from '../planningApi'
import { LineChart, type LineData } from './LineChart'
import { RiskBadge } from './RiskBadge'
import { Help } from './Help'

const eur = formatMoney

/** Tu cartera frente a carteras modelo: el mismo dinero, en las mismas fechas. */
export function ModelsCompare({ portfolioId, version }: { portfolioId: number; version: unknown }) {
  const [data, setData] = useState<ModelsComparison | null>(null)
  const [selected, setSelected] = useState('three_fund')

  useEffect(() => {
    planningApi
      .models(portfolioId)
      .then(setData)
      .catch(() => setData(null))
  }, [portfolioId, version])

  const chosen = data?.models.find((m) => m.key === selected && m.available)
  const series = useMemo<LineData[]>(() => {
    if (!data || !chosen) return []
    return [
      { name: 'Tu cartera', color: '--accent', data: data.dates.map((d, i) => ({ time: d, value: data.portfolio[i] })) },
      {
        name: chosen.name,
        color: '--warn',
        data: data.dates
          .map((d, i) => ({ time: d, value: chosen.history[i] }))
          .filter((p): p is { time: string; value: number } => p.value !== null),
      },
    ]
  }, [data, chosen])

  if (!data || !data.dates.length) return null
  const available = data.models.filter((m) => m.available)
  if (!available.length) {
    return (
      <section className="card">
        <h2>Compárate con carteras modelo <Help topic="model_portfolios" /></h2>
        <p className="muted">Faltan los precios de los fondos de referencia (se descargan en la pestaña Fondos).</p>
      </section>
    )
  }

  return (
    <section className="card">
      <h2>Compárate con carteras modelo <Help topic="model_portfolios" /></h2>
      <p className="muted small">
        Cuánto tendrías hoy si cada aportación la hubieras repartido como estas carteras típicas: mismo dinero, mismas
        fechas. Tú tienes ahora <b>{eur(data.value)}</b>. Pulsa una fila para verla en el gráfico.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Cartera</th>
              <th className="num">Tendrías</th>
              <th className="num">Frente a la tuya</th>
              <th>Riesgo</th>
            </tr>
          </thead>
          <tbody>
            {available.map((m) => (
              <tr key={m.key} className={m.key === selected ? 'selected' : ''} onClick={() => setSelected(m.key)}>
                <td>
                  {m.name}
                  <div className="muted small">{m.description}</div>
                </td>
                <td className="num">{m.value !== null ? eur(m.value) : '—'}</td>
                <td className={`num ${m.difference !== null && m.difference > 0 ? 'bad' : 'good'}`}>
                  {m.difference !== null ? (m.difference > 0 ? `${eur(m.difference)} más` : `${eur(-m.difference)} menos`) : '—'}
                </td>
                <td><RiskBadge vol={m.volatility} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {chosen && <LineChart series={series} height={260} />}
      <p className="muted small">
        "Más" significa que ese modelo habría acabado con más dinero que tu cartera. El pasado no garantiza el futuro:
        sirve para ver si tu reparto tiene sentido, no para perseguir al que más subió.
      </p>
    </section>
  )
}
