import type { CompanyInsights } from '../analysisApi'
import { Help } from './Help'

const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${Math.round(v * 100)} %`)
const MOAT_TEXT = {
  amplio: 'Gana mucho más de lo que le cuesta su capital, año tras año: algo protege su negocio.',
  estrecho: 'Gana más de lo que le cuesta su capital, aunque con menos margen o constancia.',
  ninguno: 'Sus números no muestran una ventaja duradera sobre sus competidores.',
} as const
const TREND = { mejora: '↗ mejorando', estable: '→ estable', empeora: '↘ empeorando' } as const

/** Foso económico, incertidumbre y estrellas (al estilo Morningstar, calculado con sus números). */
export function MoatStars({ ins, currency }: { ins: CompanyInsights; currency: string }) {
  const m = ins.moat
  const s = ins.stars
  if (!m && !s) return null
  const money = (v: number | null | undefined) =>
    v === null || v === undefined ? '—' : `${v.toLocaleString('es-ES', { maximumFractionDigits: 2 })} ${currency}`
  const max = Math.max(0.2, ...(m?.history.map((h) => h.value) ?? []))
  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Foso y estrellas <Help topic="moat" /></h2>
          <p className="muted small">¿Tiene una ventaja que la proteja de la competencia? ¿Y está barata exigiendo margen de seguridad?</p>
        </div>
      </div>
      <div className="moat-grid">
        <div className="moat-box">
          <span className="small muted">Foso económico</span>
          {m?.level ? (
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
            <p className="muted small">{m?.reasons[0] ?? 'Sin datos suficientes'}</p>
          )}
        </div>
        <div className="moat-box">
          <span className="small muted">Estrellas</span>
          {s?.stars ? (
            <>
              <b className="stars" aria-label={`${s.stars} de 5 estrellas`}>
                {'★'.repeat(s.stars)}
                <span className="stars-off">{'★'.repeat(5 - s.stars)}</span>
              </b>
              <p className="small">
                {s.stars >= 4 ? 'Barata' : s.stars === 3 ? 'Cerca de su valor justo' : 'Cara'} frente a su valor justo. Su
                valor es <b>{s.uncertainty === 'baja' ? 'fácil' : s.uncertainty === 'media' ? 'algo difícil' : 'difícil'} de estimar</b>{' '}
                (incertidumbre {s.uncertainty}): para darle 5 estrellas pedimos un descuento del {pct(s.margin)}.
              </p>
              <p className="small">
                5 estrellas por debajo de <b>{money(s.buy_below)}</b> · 1 estrella por encima de <b>{money(s.sell_above)}</b>
              </p>
              <ul className="small moat-reasons">
                {s.reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </>
          ) : (
            <p className="muted small">{s?.reasons[0] ?? 'Sin datos suficientes'}</p>
          )}
        </div>
      </div>
      <p className="banner warn small">
        En el Laboratorio (experimento 9), tener foso apunta a algo mejor, pero con muy pocos años de prueba; y las estrellas
        no han servido para elegir. Úsalas para ver si el precio es razonable, no como señal de compra.
      </p>
    </section>
  )
}
