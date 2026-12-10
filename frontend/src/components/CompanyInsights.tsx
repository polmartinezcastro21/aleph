import type { CompanyInsights as Insights, Peer } from '../analysisApi'
import { formatMetric } from '../analysisApi'
import { Help } from './Help'

const AXES = ['value', 'future', 'past', 'health', 'dividend'] as const

const pct = (v: number | null) => (v === null ? '—' : formatMetric(v, 'pct'))
const sym = (c: string) => (c === 'USD' ? '$' : c === 'EUR' ? '€' : c)
const money = (v: number | null, c: string) =>
  v === null ? '—' : `${v.toLocaleString('es-ES', { maximumFractionDigits: 2 })} ${sym(c)}`

/** Copo de nieve: cinco ejes de 0 a 6. Cuanto más lleno, mejor. */
function Snowflake({ flake }: { flake: Insights['snowflake'] }) {
  const size = 260 // margen alrededor para que quepan los nombres de los ejes
  const c = size / 2
  const r = 72
  const point = (i: number, v: number) => {
    const angle = -Math.PI / 2 + (i * 2 * Math.PI) / AXES.length
    return [c + Math.cos(angle) * r * (v / 6), c + Math.sin(angle) * r * (v / 6)]
  }
  const ring = (v: number) => AXES.map((_, i) => point(i, v).join(',')).join(' ')
  const shape = AXES.map((a, i) => point(i, flake[a].score ?? 0).join(',')).join(' ')
  const total = AXES.reduce((s, a) => s + (flake[a].score ?? 0), 0)
  return (
    <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} role="img"
      aria-label={AXES.map((a) => `${flake[a].label} ${flake[a].score ?? 'sin datos'} de 6`).join(', ')}>
      {[2, 4, 6].map((v) => (
        <polygon key={v} points={ring(v)} fill="none" stroke="var(--border)" />
      ))}
      <polygon points={shape} fill={total >= 18 ? 'var(--good)' : total >= 11 ? 'var(--accent)' : 'var(--warn)'}
        fillOpacity={0.35} stroke={total >= 18 ? 'var(--good)' : total >= 11 ? 'var(--accent)' : 'var(--warn)'} strokeWidth={2} />
      {AXES.map((a, i) => {
        const [x, y] = point(i, 8.4)
        return (
          <text key={a} x={x} y={y} textAnchor="middle" dominantBaseline="middle" fontSize="10" fill="var(--muted)">
            {flake[a].label} {flake[a].score ?? '–'}
          </text>
        )
      })}
    </svg>
  )
}

function HealthDots({ score, label }: { score: number | null; label: string | null }) {
  if (score === null) return <span className="muted">Sin datos suficientes</span>
  return (
    <span className="health" aria-label={`Salud ${score} de 5: ${label}`}>
      {Array.from({ length: 5 }, (_, i) => (
        <span key={i} className={i < score ? `on h${score}` : ''} />
      ))}
      <b>{score}/5</b> {label}
    </span>
  )
}

/** Conclusiones: valor justo, salud, copo de nieve y frases. */
export function CompanyInsights({ ins, currency }: { ins: Insights; currency: string }) {
  const fv = ins.fair_value
  const range = fv.low !== null && fv.high !== null && fv.price !== null
  const lo = range ? Math.min(fv.low!, fv.price!) * 0.95 : 0
  const hi = range ? Math.max(fv.high!, fv.price!) * 1.05 : 1
  const at = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`
  return (
    <section className="card">
      <h2>Conclusiones <Help topic="conclusions" /></h2>
      <div className="insights-grid">
        <div>
          <h3>Valor justo <Help topic="fair_value" value={fv.upside} /></h3>
          {fv.value === null || fv.models.length < 2 ? (
            <p className="muted small">No hay datos suficientes para estimarlo.</p>
          ) : (
            <>
              <p className="fair-number">
                {money(fv.value, currency)}{' '}
                <span className={`small ${fv.upside! > 0.2 ? 'good' : fv.upside! < -0.2 ? 'bad' : 'muted'}`}>
                  {fv.upside! >= 0 ? `${pct(fv.upside)} por encima del precio` : `${pct(-fv.upside!)} por debajo del precio`}
                </span>
              </p>
              <p className="small">
                Cotiza a {money(fv.price, currency)}: <b>{fv.verdict}</b> según {fv.models.length} modelos (rango{' '}
                {money(fv.low, currency)} – {money(fv.high, currency)}).
              </p>
              {range && (
                <div className="fair-range" aria-hidden="true">
                  <span className="fair-band" style={{ left: at(fv.low!), width: `calc(${at(fv.high!)} - ${at(fv.low!)})` }} />
                  <span className="fair-mark value" style={{ left: at(fv.value) }} title="Valor justo" />
                  <span className="fair-mark price" style={{ left: at(fv.price!) }} title="Precio" />
                </div>
              )}
              <details>
                <summary className="small">Cómo se calcula</summary>
                <ul className="small">
                  {fv.models.map((m) => (
                    <li key={m.key}>
                      <b>{m.name}:</b> {money(m.value, currency)}. <span className="muted">{m.explanation}</span>
                    </li>
                  ))}
                </ul>
                <p className="muted small">
                  El valor justo es la mediana de los modelos. Es una estimación, no una recomendación: en el
                  Laboratorio (experimento 7) se comprueba si en años pasados las empresas «infravaloradas» lo
                  hicieron mejor después, y hasta ahora no ha sido así.
                </p>
              </details>
            </>
          )}
          <h3>Salud financiera <Help topic="health" value={ins.health.score} /></h3>
          <HealthDots score={ins.health.score} label={ins.health.label} />
        </div>
        <div className="flake-box">
          <Snowflake flake={ins.snowflake} />
        </div>
        <div className="pros-cons">
          <div>
            <h3>Puntos fuertes</h3>
            {ins.strengths.length ? (
              <ul>{ins.strengths.map((s) => <li key={s} className="pro">{s}</li>)}</ul>
            ) : <p className="muted small">Ninguno destacable.</p>}
          </div>
          <div>
            <h3>Puntos débiles</h3>
            {ins.weaknesses.length ? (
              <ul>{ins.weaknesses.map((s) => <li key={s} className="con">{s}</li>)}</ul>
            ) : <p className="muted small">Ninguno destacable.</p>}
          </div>
        </div>
      </div>
    </section>
  )
}

/** La empresa frente a sus rivales de tamaño parecido del mismo sector. */
export function PeersTable({ peers, onOpen }: { peers: Peer[]; onOpen: (id: number) => void }) {
  if (peers.length < 2) return null
  return (
    <section className="card">
      <h2>Frente a sus rivales <Help topic="peers" /></h2>
      <p className="muted small">Las empresas de su sector con un tamaño más parecido. Pulsa una para ver su ficha.</p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Empresa</th>
              <th className="num">PER</th>
              <th className="num">EV/EBITDA</th>
              <th className="num">ROIC</th>
              <th className="num">Margen</th>
              <th className="num">Ventas</th>
              <th className="num">Dividendo</th>
              <th className="num">Deuda/EBITDA</th>
              <th className="num">Valor justo</th>
              <th>Salud</th>
            </tr>
          </thead>
          <tbody>
            {peers.map((p) => (
              <tr key={p.id} className={p.is_self ? 'selected' : ''} onClick={() => !p.is_self && onOpen(p.id)}>
                <td>{p.name}<span className="muted small"> {p.ticker}</span></td>
                <td className="num">{formatMetric(p.metrics.pe, 'x')}</td>
                <td className="num">{formatMetric(p.metrics.ev_to_ebitda, 'x')}</td>
                <td className="num">{pct(p.metrics.roic)}</td>
                <td className="num">{pct(p.metrics.net_margin)}</td>
                <td className="num">{pct(p.metrics.revenue_growth)}</td>
                <td className="num">{pct(p.metrics.dividend_yield)}</td>
                <td className="num">{formatMetric(p.metrics.net_debt_to_ebitda, 'x')}</td>
                <td className={`num ${p.fair_upside === null ? '' : p.fair_upside > 0.2 ? 'good' : p.fair_upside < -0.2 ? 'bad' : ''}`}>
                  {p.fair_upside === null ? '—' : `${p.fair_upside > 0 ? '+' : ''}${pct(p.fair_upside)}`}
                </td>
                <td>{p.health ? `${p.health}/5` : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
