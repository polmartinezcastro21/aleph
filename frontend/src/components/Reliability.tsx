import { formatMetric, type Check, type CompanyDetail, type Definitions } from '../analysisApi'

const STATUS: Record<Check['status'], { icon: string; label: string; cls: string }> = {
  ok: { icon: '✓', label: 'coincide', cls: 'good' },
  aviso: { icon: '!', label: 'diferencia', cls: 'warn' },
  error: { icon: '✗', label: 'no cuadra', cls: 'bad' },
  sin_dato: { icon: '·', label: 'sin dato', cls: 'muted' },
}

// Qué formato tiene cada comprobación del proveedor (importes o porcentajes).
const PCT_CHECKS = new Set(['Margen neto', 'Margen operativo', 'ROE'])
const X_CHECKS = new Set(['Deuda / patrimonio'])

function value(name: string, v: number | null, currency: string): string {
  if (v === null) return '—'
  if (PCT_CHECKS.has(name)) return formatMetric(v, 'pct')
  if (X_CHECKS.has(name)) return formatMetric(v, 'x')
  if (name.startsWith('Años')) return formatMetric(v, 'num')
  return new Intl.NumberFormat('es-ES', {
    style: 'currency',
    currency,
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(v)
}

function ChecksTable({ checks, currency, theirsLabel }: { checks: Check[]; currency: string; theirsLabel: string }) {
  return (
    <div className="table-wrap">
      <table className="checks">
        <thead>
          <tr>
            <th />
            <th>Comprobación</th>
            <th className="num">Nosotros</th>
            <th className="num">{theirsLabel}</th>
            <th>Detalle</th>
          </tr>
        </thead>
        <tbody>
          {checks.map((c) => (
            <tr key={c.name} className="static">
              <td className={STATUS[c.status].cls} title={STATUS[c.status].label}>
                <b>{STATUS[c.status].icon}</b>
              </td>
              <td>{c.name}</td>
              <td className="num">{value(c.name, c.ours, currency)}</td>
              <td className="num">{value(c.name, c.theirs, currency)}</td>
              <td className="muted small">{c.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function ReliabilityCard({ c }: { c: CompanyDetail }) {
  const s = c.checks_summary
  const currency = c.profile.financial_currency ?? 'EUR'
  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Contraste de datos</h2>
          <p className="muted small">
            ¿Podemos creernos los números? Se comparan con el informe oficial de la empresa, se
            comprueba que las cuentas cuadren entre sí y se contrastan nuestros cálculos con los del
            proveedor de datos.
          </p>
        </div>
        <span className={`quality-pill quality-${s.level === 'sin datos' ? 'baja' : s.level}`}>
          Fiabilidad {s.level} · {s.errors} errores · {s.warnings} avisos
        </span>
      </div>

      <h3>Yahoo frente al informe anual oficial</h3>
      {c.source_checks.length ? (
        <>
          <p className="muted small">
            Segunda fuente independiente: el informe anual que la empresa presenta en formato digital
            oficial (ESEF), recopilado por XBRL International en filings.xbrl.org. Ejercicio{' '}
            {c.source_year?.slice(0, 4)}. Las dos cifras deberían ser iguales: salen de las mismas
            cuentas. Importes en {currency}.
          </p>
          <ChecksTable checks={c.source_checks} currency={currency} theirsLabel="Informe oficial" />
          {c.lei && (
            <p className="muted small">
              Ver los informes:{' '}
              <a href={`https://filings.xbrl.org/entity/${c.lei}`} target="_blank" rel="noreferrer">
                filings.xbrl.org
              </a>
            </p>
          )}
        </>
      ) : (
        <p className="muted small">
          No hay informe oficial disponible para esta empresa (las del Latibex y BME Growth no están
          obligadas a publicarlo en este formato), así que solo tenemos una fuente.
        </p>
      )}

      <h3>Coherencia de las cuentas</h3>
      <ChecksTable checks={c.internal_checks} currency="EUR" theirsLabel="Debería ser" />

      <h3>Nuestros cálculos frente a los del proveedor</h3>
      <p className="muted small">
        Nosotros usamos el último ejercicio cerrado; el proveedor, los últimos 12 meses. Diferencias
        pequeñas son normales; una muy grande o de signo contrario (beneficio frente a pérdida) indica
        un error en alguna de las dos cifras. Importes en {currency}.
      </p>
      <ChecksTable checks={c.provider_checks} currency={currency} theirsLabel="Proveedor" />
    </section>
  )
}

const HISTORY_METRICS = ['pe', 'ev_to_ebitda', 'price_to_book', 'fcf_yield', 'dividend_yield']

export function HistoryCard({ c, defs }: { c: CompanyDetail; defs: Definitions }) {
  const rows = c.valuation_years
  const anyVerdict = HISTORY_METRICS.some((m) => c.valuation_vs_history[m]?.verdict)
  return (
    <section className="card">
      <h2>Valoración frente a su propia historia</h2>
      <p className="muted small">
        ¿Está cara o barata comparada con cómo cotizaba ella misma? Se calcula con el precio de cada
        cierre de ejercicio. Con solo {rows.length} años es una pista, no una conclusión: una empresa
        puede estar "barata" porque su negocio ha empeorado.
      </p>
      {!anyVerdict ? (
        <p className="muted">No hay años suficientes (mínimo 3) para comparar.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Métrica</th>
                <th className="num">Hoy</th>
                <th className="num">Mediana</th>
                <th className="num">Rango histórico</th>
                <th>Conclusión</th>
              </tr>
            </thead>
            <tbody>
              {HISTORY_METRICS.map((m) => {
                const h = c.valuation_vs_history[m]
                const fmt = defs.metrics[m]?.format ?? 'num'
                if (!h) return null
                return (
                  <tr key={m} className="static" title={defs.metrics[m]?.help}>
                    <td>{defs.metrics[m]?.label ?? m}</td>
                    <td className="num">{formatMetric(h.current, fmt)}</td>
                    <td className="num">{formatMetric(h.median, fmt)}</td>
                    <td className="num muted">
                      {h.min !== null ? `${formatMetric(h.min, fmt)} – ${formatMetric(h.max, fmt)}` : '—'}
                    </td>
                    <td
                      className={
                        h.verdict?.startsWith('más barata') ? 'good' : h.verdict?.startsWith('más cara') ? 'bad' : 'muted'
                      }
                    >
                      {h.verdict ?? `sin datos (${h.years} años)`}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {rows.length > 0 && (
        <details>
          <summary className="small">Ver los datos año a año</summary>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Cierre</th>
                  <th className="num">Precio</th>
                  {HISTORY_METRICS.map((m) => (
                    <th key={m} className="num">{defs.metrics[m]?.label ?? m}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={String(r.year)} className="static">
                    <td>{String(r.year).slice(0, 10)}</td>
                    <td className="num">{formatMetric(r.price as number, 'num')} €</td>
                    {HISTORY_METRICS.map((m) => (
                      <td key={m} className="num">
                        {formatMetric(r[m] as number | null, defs.metrics[m]?.format ?? 'num')}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  )
}

export function Alerts({ alerts }: { alerts: string[] }) {
  if (!alerts.length) return null
  return (
    <div className="alerts">
      <b>Señales a revisar:</b>
      <ul>
        {alerts.map((a) => (
          <li key={a}>{a}</li>
        ))}
      </ul>
    </div>
  )
}
