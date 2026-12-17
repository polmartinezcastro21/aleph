import type { CompanyInsights } from '../analysisApi'
import { Help } from './Help'

const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${Math.round(v * 100)} %`)
const MOAT_TEXT = {
  amplio: 'Gana mucho más de lo que le cuesta su capital, año tras año: algo protege su negocio.',
  estrecho: 'Gana más de lo que le cuesta su capital, aunque con menos margen o constancia.',
  ninguno: 'Sus números no muestran una ventaja duradera sobre sus competidores.',
} as const
const TREND = { mejora: '↗ mejorando', estable: '→ estable', empeora: '↘ empeorando' } as const

/** Foso económico: si la empresa tiene una ventaja que la proteja de la competencia (por sus números). */
export function MoatStars({ ins }: { ins: CompanyInsights }) {
  const m = ins.moat
  if (!m) return null
  const max = Math.max(0.2, ...m.history.map((h) => h.value))
  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Foso económico <Help topic="moat" /></h2>
          <p className="muted small">¿Tiene una ventaja que la proteja de la competencia, como el foso de un castillo?</p>
        </div>
      </div>
      <div className="moat-box">
        {m.level ? (
          <>
            <b className={`moat-level ${m.level}`}>{m.level === 'ninguno' ? 'Sin foso' : `Foso ${m.level}`}</b>
            {m.trend && <span className="small muted">{TREND[m.trend]}</span>}
            <p className="small">{MOAT_TEXT[m.level]}</p>
            <div className="moat-bars" aria-label={`${m.measure} de cada año`}>
              {m.history.map((h) => (
                <div key={h.year} title={`${h.year}: ${pct(h.value)}`}>
                  <span
                    style={{ height: `${Math.max(3, (Math.max(h.value, 0) / max) * 100)}%` }}
                    className={h.value >= 0.1 ? 'good' : h.value >= 0.08 ? 'warn' : 'bad'}
                  />
                  <small>
                    {String(h.year).slice(2)} · {pct(h.value)}
                  </small>
                </div>
              ))}
            </div>
            <span className="small muted">{m.measure} de cada año (lo que gana sobre su capital; más alto es mejor)</span>
            <ul className="small moat-reasons">
              {m.reasons.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
          </>
        ) : (
          <p className="muted small">{m.reasons[0] ?? 'Sin datos suficientes'}</p>
        )}
      </div>
      <p className="muted small">
        En el Laboratorio (experimento 9), las empresas con foso lo hicieron algo mejor, pero con muy pocos años de prueba: es
        una pista, no una garantía.
      </p>
    </section>
  )
}
