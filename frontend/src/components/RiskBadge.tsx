// Nivel de riesgo del 1 al 7, como el del folleto (KID) de los fondos europeos.

// Mismos límites de volatilidad que el backend (app/risk.py).
const LIMITS = [0.005, 0.05, 0.12, 0.2, 0.3, 0.8]
const WORDS: [number, string][] = [
  [0.05, 'muy baja'],
  [0.1, 'baja'],
  [0.18, 'media'],
  [0.3, 'alta'],
]

export function riskClass(vol: number | null | undefined): number | null {
  if (vol === null || vol === undefined) return null
  const i = LIMITS.findIndex((l) => vol < l)
  return i === -1 ? 7 : i + 1
}

export function riskWord(vol: number): string {
  return WORDS.find(([l]) => vol < l)?.[1] ?? 'muy alta'
}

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
