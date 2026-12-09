// Nivel de riesgo del 1 al 7, como el del folleto (KID) de los fondos europeos.

import { riskClass, riskWord } from '../risk'

/** "Riesgo 4/7" con siete casillas; la pista explica la volatilidad en palabras. */
export function RiskBadge({ vol, hint }: { vol: number | null | undefined; hint?: string }) {
  const cls = riskClass(vol)
  if (cls === null || vol === null || vol === undefined) return <span className="muted">—</span>
  const title =
    hint ??
    `Volatilidad ${(vol * 100).toFixed(1).replace('.', ',')} % (${riskWord(vol)}): cuánto sube y baja en un año. ` +
      'Nivel 1 = casi sin altibajos; 7 = altibajos enormes.'
  return (
    <span className={`risk-badge risk-${cls}`} title={title} aria-label={`Riesgo ${cls} de 7`}>
      <span className="risk-steps" aria-hidden="true">
        {Array.from({ length: 7 }, (_, i) => (
          <span key={i} className={i < cls ? 'on' : ''} />
        ))}
      </span>
      <span className="small">{cls}/7</span>
    </span>
  )
}
