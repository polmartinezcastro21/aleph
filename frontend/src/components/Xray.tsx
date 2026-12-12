import { useEffect, useState } from 'react'
import { sectorEs } from '../analysisApi'
import { formatMoney } from '../format'
import { Help } from './Help'

type Share = { name: string; value: number; weight: number }
type XrayData = {
  total: number
  holdings: number
  assets?: Share[]
  zones?: Share[]
  sectors?: Share[]
  companies?: (Share & { via: string[] })[]
  overlaps?: { a: string; b: string; overlap: number }[]
  top_coverage?: number | null
  notes?: { tone: 'good' | 'warn' | 'neutral'; text: string }[]
}

const pct = (v: number, digits = 0) => `${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: digits })} %`

function Bars({ items, label = (s: string) => s }: { items: Share[]; label?: (s: string) => string }) {
  const max = Math.max(...items.map((i) => i.weight), 0.01)
  return (
    <ul className="xray-bars">
      {items.map((i) => (
        <li key={i.name}>
          <span className="small">{label(i.name)}</span>
          <span className="xray-bar">
            <span style={{ width: `${(i.weight / max) * 100}%` }} />
          </span>
          <span className="small num">{pct(i.weight)}</span>
        </li>
      ))}
    </ul>
  )
}

/** Rayos X: lo que hay de verdad dentro de tus fondos, sumado. */
export function Xray({ portfolioId, version }: { portfolioId: number; version: unknown }) {
  const [data, setData] = useState<XrayData | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch(`/api/portfolios/${portfolioId}/xray`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
      .then(setData)
      .catch((e) => setError((e as Error).message))
  }, [portfolioId, version])

  if (error) return <p className="banner bad small">{error}</p>
  if (!data || !data.total) return null

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Rayos X <Help topic="xray" /></h2>
          <p className="muted small">Lo que tienes de verdad, mirando dentro de tus fondos y sumándolo todo.</p>
        </div>
      </div>
      {data.notes && (
        <div className="macro-readings">
          {data.notes.map((n) => (
            <div key={n.text} className={`macro-reading ${n.tone}`}>
              <p className="small">{n.text}</p>
            </div>
          ))}
        </div>
      )}
      <div className="xray-grid">
        {data.zones && (
          <div>
            <h3>Zonas del mundo</h3>
            <Bars items={data.zones} />
            <p className="muted small">Aproximado, según el índice que copia cada fondo.</p>
          </div>
        )}
        {data.sectors && (
          <div>
            <h3>Sectores</h3>
            <Bars items={data.sectors} label={sectorEs} />
          </div>
        )}
        {data.assets && data.assets.length > 1 && (
          <div>
            <h3>Tipo de activo</h3>
            <Bars items={data.assets} />
          </div>
        )}
      </div>
      {data.companies && data.companies.length > 0 && (
        <>
          <h3>Tus mayores empresas</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Empresa</th>
                  <th className="num">Tienes</th>
                  <th className="num">De tu cartera</th>
                  <th>A través de</th>
                </tr>
              </thead>
              <tbody>
                {data.companies.map((c) => (
                  <tr key={c.name} className="static">
                    <td>{c.name}</td>
                    <td className="num">{formatMoney(c.value)}</td>
                    <td className="num">{pct(c.weight, 1)}</td>
                    <td className="small muted">{c.via.join(' · ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.top_coverage != null && (
            <p className="muted small">
              Solo se conocen las 10 mayores empresas de cada fondo: suman el {pct(data.top_coverage)} de lo que tienes en fondos.
              El resto está repartido entre cientos o miles de empresas más pequeñas.
            </p>
          )}
        </>
      )}
      {data.overlaps && data.overlaps.length > 0 && (
        <>
          <h3>¿Se pisan tus fondos?</h3>
          <ul className="xray-bars">
            {data.overlaps.map((o) => (
              <li key={`${o.a}-${o.b}`}>
                <span className="small">
                  {o.a} <span className="muted">y</span> {o.b}
                </span>
                <span className="xray-bar">
                  <span className={o.overlap >= 0.7 ? 'warn' : ''} style={{ width: `${o.overlap * 100}%` }} />
                </span>
                <span className="small num">{pct(o.overlap)}</span>
              </li>
            ))}
          </ul>
          <p className="muted small">
            Parte común aproximada (por zonas del mundo y tipo de activo). Por encima del 70 %, los dos fondos tienen casi lo
            mismo: juntarlos no reparte más el riesgo.
          </p>
        </>
      )}
    </section>
  )
}
