import { useState } from 'react'
import type { Thesis } from '../analysisApi'
import { Help } from './Help'

const ICON = { ok: '✓', warn: '!', bad: '✕', na: '–' } as const

/** Prueba de la tesis: diez preguntas para ver si los números respaldan lo que se dice de la empresa. */
export function ThesisTest({ thesis }: { thesis: Thesis }) {
  const [open, setOpen] = useState<string | null>(null)
  const v = thesis.verdict
  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Prueba de la tesis <Help topic="thesis" /></h2>
          <p className="muted small">
            «Se dice que es buena empresa»: diez preguntas para ver si sus números lo respaldan. Pulsa una para ver por qué
            importa.
          </p>
        </div>
        <div className={`thesis-verdict ${v.tone}`}>
          <b>{v.label}</b>
          <span className="small">
            {v.ok} bien · {v.warn} a vigilar · {v.bad} mal
          </span>
        </div>
      </div>
      <p className={`banner ${v.tone === 'good' ? 'good' : 'warn'} small`}>{v.text}</p>
      <ol className="thesis-list">
        {thesis.questions.map((q) => (
          <li key={q.key} className={`thesis-q ${q.status}`}>
            <button className="thesis-row" onClick={() => setOpen(open === q.key ? null : q.key)} aria-expanded={open === q.key}>
              <span className={`thesis-icon ${q.status}`} aria-hidden="true">{ICON[q.status]}</span>
              <span className="thesis-question">{q.question}</span>
              <span className="thesis-answer small">{q.answer}</span>
            </button>
            {open === q.key && q.why && <p className="thesis-why small">💡 {q.why}</p>}
          </li>
        ))}
      </ol>
    </section>
  )
}
