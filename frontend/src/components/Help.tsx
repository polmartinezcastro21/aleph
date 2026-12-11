import { useEffect, useRef, useState, type ReactNode } from 'react'
import { DIRECTION_LABEL, ESSENTIALS, METRIC_ESSENTIALS, type Direction } from '../essentials'
import { HELP, type HelpTopic } from '../help'

type Props = {
  /** Tema del diccionario de ayudas (help.ts)… */
  topic?: HelpTopic
  /** …o un texto propio. */
  title?: string
  text?: ReactNode
  /** Si hay un número, se interpreta («Tu dato»). */
  value?: number | null
  /** Interpretación ya hecha (p. ej. comparando con el sector). */
  reading?: string | null
  /** Entrada de la guía a la que lleva «Ver en la guía» (por defecto, el tema). */
  guide?: string
  /** Métrica de empresa (para su explicación sencilla y su ejemplo). */
  metric?: string
  /** Si más es mejor, cuando no viene del tema o la métrica. */
  direction?: Direction
}

/** Botón «?» que abre una explicación: qué es, cómo se lee y qué significa tu número. */
export function Help({ topic, title, text, value, reading, guide, metric, direction }: Props) {
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null)
  const open = pos !== null
  const setOpen = (v: boolean) => {
    if (!v || !box.current) return setPos(null)
    // Posición fija en pantalla: así no la recortan las tablas con desplazamiento.
    const r = box.current.getBoundingClientRect()
    const width = Math.min(320, window.innerWidth - 24)
    const left = Math.max(12, Math.min(r.left - 8, window.innerWidth - width - 12))
    const below = r.bottom + 8
    setPos({ top: below + 260 > window.innerHeight ? Math.max(12, r.top - 268) : below, left })
  }
  const box = useRef<HTMLSpanElement>(null)
  const entry = topic ? HELP[topic] : undefined

  useEffect(() => {
    if (!open) return
    const close = (e: Event) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setPos(null)
    }
    const hide = () => setPos(null)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    window.addEventListener('scroll', hide, true)
    window.addEventListener('resize', hide)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
      window.removeEventListener('scroll', hide, true)
      window.removeEventListener('resize', hide)
    }
  }, [open])

  const heading = title ?? entry?.title ?? ''
  const ess = (topic && ESSENTIALS[topic]) || (metric && METRIC_ESSENTIALS[metric]) || undefined
  const better = ess?.better ?? direction
  const yours = reading ?? (entry?.read && value !== undefined && value !== null ? entry.read(value) : null)

  return (
    <span ref={box} className="help">
      <button
        type="button"
        className="help-button"
        aria-label={`Qué es: ${heading}`}
        aria-expanded={open}
        onClick={(e) => {
          e.stopPropagation() // no abrir la fila o la tarjeta en la que está
          setOpen(!open)
        }}
      >
        ?
      </button>
      {open && (
        <span className="help-pop" role="dialog" aria-label={heading} style={pos} onClick={(e) => e.stopPropagation()}>
          <b className="help-title">{heading}</b>
          {ess && <span className="help-simple">{ess.simple}</span>}
          {better && (
            <span className={`help-dir ${better}`}>
              <b>{DIRECTION_LABEL[better]}</b>
              {ess?.betterNote && <span> · {ess.betterNote}</span>}
            </span>
          )}
          {ess?.example && (
            <span className="help-example">
              <b>Ejemplo: </b>
              {ess.example}
            </span>
          )}
          {(text ?? entry?.what) && <span className="help-text muted">{text ?? entry?.what}</span>}
          {entry?.how && (
            <span className="help-text">
              <b>Cómo leerlo: </b>
              {entry.how}
            </span>
          )}
          {yours && (
            <span className="help-yours">
              <b>Tu dato: </b>
              {yours}
            </span>
          )}
          {(guide ?? topic) && (
            <a className="help-more" href={`#guide?t=${guide ?? topic}`} onClick={() => setPos(null)}>
              Ver en la guía →
            </a>
          )}
        </span>
      )}
    </span>
  )
}

/** Bloque «Cómo leer esta sección», plegable, al principio de cada página. */
export function Guide({ topic }: { topic: HelpTopic }) {
  const entry = HELP[topic]
  return (
    <details className="guide">
      <summary>Cómo leer esta sección</summary>
      <p>{entry.what}</p>
      {entry.how && <p>{entry.how}</p>}
      {entry.points && (
        <ul>
          {entry.points.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      )}
    </details>
  )
}
