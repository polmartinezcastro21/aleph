import { useEffect, useState } from 'react'
import { alertsApi, KIND_LABEL, type AlertItem } from '../alertsApi'
import { formatDate } from '../format'
import { Help } from '../components/Help'

const MONTHS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']

export function Alerts({ onOpen, onChanged }: { onOpen: (page: 'analysis' | 'funds', id: number) => void; onChanged: () => void }) {
  const [alerts, setAlerts] = useState<AlertItem[] | null>(null)
  const [onlyUnread, setOnlyUnread] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  const load = () => alertsApi.list().then(setAlerts).catch((e: Error) => setMessage(e.message))
  useEffect(() => {
    load()
  }, [])

  const markRead = async (ids?: number[]) => {
    await alertsApi.markRead(ids)
    await load()
    onChanged()
  }

  const open = (a: AlertItem) => {
    if (!a.instrument_id) return
    if (!a.read) markRead([a.id])
    onOpen(a.instrument_type === 'stock' ? 'analysis' : 'funds', a.instrument_id)
  }

  const visible = (alerts ?? []).filter((a) => !onlyUnread || !a.read)
  const unread = (alerts ?? []).filter((a) => !a.read).length

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Alertas <Help topic="alerts" /></h2>
            <p className="muted small">
              Sobre lo que tienes en tus carteras y lo que sigues (botón ☆ Seguir en las fichas). Se
              revisan cada día a las 19:00, y si hay alguna nueva te llega una notificación de Windows.
            </p>
          </div>
          <div className="update">
            <button onClick={async () => { const r = await alertsApi.check(); setMessage(r.new ? `${r.new} alertas nuevas` : 'Nada nuevo'); load(); onChanged() }}>
              Revisar ahora
            </button>
            {unread > 0 && <button onClick={() => markRead()}>Marcar todas como leídas</button>}
          </div>
        </div>
        {message && <p className="small muted">{message}</p>}
        <label className="check">
          <input type="checkbox" checked={onlyUnread} onChange={(e) => setOnlyUnread(e.target.checked)} /> Solo sin leer ({unread})
        </label>
        {!alerts ? <p className="muted">Cargando…</p> : !visible.length ? (
          <p className="muted">No hay alertas{onlyUnread ? ' sin leer' : ''}. Sigue algunas empresas o fondos para empezar a recibirlas.</p>
        ) : (
          <ul className="alert-list">
            {visible.map((a) => (
              <li key={a.id} className={`sev-${a.severity} ${a.read ? 'read' : ''}`}>
                <div>
                  <span className="small muted">{formatDate(a.created_at)} · {KIND_LABEL[a.kind] ?? a.kind}</span>
                  <div>
                    {a.instrument_id ? <button className="link plain" onClick={() => open(a)}>{a.title}</button> : <b>{a.title}</b>}
                  </div>
                  {a.detail && <div className="small muted">{a.detail}</div>}
                </div>
                {!a.read && <button className="link small" onClick={() => markRead([a.id])}>Leída</button>}
              </li>
            ))}
          </ul>
        )}
      </section>
      <Reports />
    </div>
  )
}

/** El mes anterior, AAAA-MM (el último con informe completo). */
function previousMonth(): string {
  const now = new Date()
  const y = now.getMonth() === 0 ? now.getFullYear() - 1 : now.getFullYear()
  const m = now.getMonth() === 0 ? 12 : now.getMonth()
  return `${y}-${String(m).padStart(2, '0')}`
}

function Reports() {
  const [list, setList] = useState<{ name: string; size_kb: number }[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [month, setMonth] = useState(previousMonth)

  const load = () => alertsApi.reports().then(setList).catch(() => setList([]))
  useEffect(() => {
    load()
  }, [])

  const label = (name: string) => {
    const m = name.match(/informe-(\d{4})-(\d{2})/)
    return m ? `${MONTHS[Number(m[2]) - 1]} de ${m[1]}` : name
  }

  return (
    <section className="card">
      <h2>Informes mensuales <Help topic="reports" /></h2>
      <p className="muted small">
        Resumen en PDF de tus carteras, lo que sigues, el mercado, las alertas y las noticias del mes. Se
        genera solo a principios de cada mes; también puedes crearlo cuando quieras.
      </p>
      <div className="form-row">
        <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} aria-label="Mes" />
        <button
          type="button"
          disabled={busy}
          onClick={async () => {
            setBusy(true)
            setError(null)
            try {
              const [y, m] = month.split('-').map(Number)
              await alertsApi.createReport(y, m)
              await load()
            } catch (e) {
              setError((e as Error).message)
            } finally {
              setBusy(false)
            }
          }}
        >
          {busy ? 'Generando…' : 'Generar informe'}
        </button>
      </div>
      {error && <p className="small bad">{error}</p>}
      {list.length ? (
        <ul className="report-list">
          {list.map((r) => (
            <li key={r.name}>
              <a href={`/api/reports/${r.name}`} target="_blank" rel="noreferrer">Informe de {label(r.name)}</a>
              <span className="muted small"> · PDF, {r.size_kb} KB</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">Aún no hay informes.</p>
      )}
    </section>
  )
}
