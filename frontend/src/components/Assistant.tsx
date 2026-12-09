import { Fragment, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'

type Msg = { role: 'user' | 'assistant'; content: string; tools?: string[] }

const SUGGESTIONS = [
  '¿Cómo va mi cartera?',
  'Si invierto 300 € al mes durante 20 años, ¿cuánto podría tener?',
  '¿Cuánto tendría que ahorrar al mes para tener 20.000 € en 2030?',
  '¿En qué gasté más el mes pasado?',
  '¿Qué tal está Iberdrola?',
]

const TOOL_LABEL: Record<string, string> = {
  resumen_carteras: 'tus carteras',
  resumen_impuestos: 'fiscalidad',
  resumen_gastos: 'gastos',
  simular_inversion: 'simulación',
  simular_venta: 'simulación de venta',
  buscar_empresa: 'análisis de empresas',
  info_fondo: 'fondos',
  objetivo_ahorro: 'objetivos',
}

const STORE = 'cartera.assistant'

function loadHistory(): Msg[] {
  try {
    return JSON.parse(sessionStorage.getItem(STORE) ?? '[]') as Msg[]
  } catch {
    return []
  }
}

/** Negritas (**así**) dentro de una línea. */
function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith('**') && part.endsWith('**') ? <b key={i}>{part.slice(2, -2)}</b> : <Fragment key={i}>{part}</Fragment>,
  )
}

/** Texto del asistente con párrafos y listas sencillas. */
function Rich({ text }: { text: string }) {
  const blocks: ReactNode[] = []
  let list: string[] = []
  const flush = () => {
    if (list.length) blocks.push(<ul key={blocks.length}>{list.map((l, i) => <li key={i}>{inline(l)}</li>)}</ul>)
    list = []
  }
  for (const line of text.split('\n')) {
    const item = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/)
    if (item) list.push(item[1])
    else {
      flush()
      if (line.trim()) blocks.push(<p key={blocks.length}>{inline(line)}</p>)
    }
  }
  flush()
  return <>{blocks}</>
}

/** Asistente de IA: preguntas sobre tus datos y simulaciones, con la IA de tu ordenador. */
export function Assistant() {
  const [open, setOpen] = useState(false)
  const [available, setAvailable] = useState<boolean | null>(null)
  const [messages, setMessages] = useState<Msg[]>(loadHistory)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open || available !== null) return
    fetch('/api/assistant/status')
      .then((r) => r.json())
      .then((s) => setAvailable(Boolean(s.available)))
      .catch(() => setAvailable(false))
  }, [open, available])

  useEffect(() => {
    try {
      sessionStorage.setItem(STORE, JSON.stringify(messages.slice(-30)))
    } catch {
      /* sin almacenamiento: la conversación se pierde al recargar */
    }
    end.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, busy])

  async function send(text: string) {
    const question = text.trim()
    if (!question || busy) return
    const next: Msg[] = [...messages, { role: 'user', content: question }]
    setMessages(next)
    setInput('')
    setBusy(true)
    setError(null)
    try {
      const r = await fetch('/api/assistant/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ messages: next.map(({ role, content }) => ({ role, content })) }),
      })
      const body = await r.json().catch(() => null)
      if (!r.ok) throw new Error(body?.detail ?? `Error ${r.status}`)
      setMessages([...next, { role: 'assistant', content: body.answer || '(sin respuesta)', tools: body.tools_used }])
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    send(input)
  }

  return (
    <>
      <button className="assistant-fab" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        {open ? 'Cerrar' : 'Preguntar'}
      </button>
      {open && (
        <aside className="assistant" aria-label="Asistente">
          <header>
            <b>Asistente</b>
            <span className="muted small">IA de tu ordenador; solo consulta, nunca cambia nada</span>
            {messages.length > 0 && (
              <button className="link small" onClick={() => setMessages([])}>Nueva conversación</button>
            )}
          </header>
          <div className="assistant-body">
            {available === false && (
              <p className="banner warn small">
                El asistente usa la IA de tu ordenador (Ollama), que no está en marcha aquí. En la demo publicada no
                está disponible.
              </p>
            )}
            {messages.length === 0 && (
              <div className="assistant-suggestions">
                <p className="muted small">Pregunta sobre tus inversiones, impuestos o gastos, o pide una simulación:</p>
                {SUGGESTIONS.map((s) => (
                  <button key={s} className="pill" onClick={() => send(s)} disabled={available === false}>
                    {s}
                  </button>
                ))}
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`assistant-msg ${m.role}`}>
                {m.role === 'assistant' ? <Rich text={m.content} /> : <p>{m.content}</p>}
                {m.tools && m.tools.length > 0 && (
                  <span className="muted small">
                    Consultado: {[...new Set(m.tools)].map((t) => TOOL_LABEL[t] ?? t).join(', ')}
                  </span>
                )}
              </div>
            ))}
            {busy && <p className="muted small">Pensando… (la IA local tarda unos segundos)</p>}
            {error && <p className="small bad">{error}</p>}
            <div ref={end} />
          </div>
          <form onSubmit={submit} className="assistant-input">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Escribe tu pregunta…"
              aria-label="Pregunta"
              disabled={busy || available === false}
            />
            <button type="submit" disabled={busy || !input.trim() || available === false}>Enviar</button>
          </form>
        </aside>
      )}
    </>
  )
}
