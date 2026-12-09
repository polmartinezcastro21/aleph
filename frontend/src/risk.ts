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
