import { useEffect, useState } from 'react'
import { formatDate } from '../format'
import { Help } from './Help'

type Connection = {
  id: number
  bank: string
  accounts: { uid: string; name: string; iban: string | null }[]
  valid_until: string | null
  expired: boolean
  last_sync: string | null
  last_error: string | null
}
type FileRow = { name: string; kind: string; created: number; message: string | null; imported_at: string }
type Status = { configured: boolean; demo: boolean; watch_dir: string; connections: Connection[]; files: FileRow[] }

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { ...init, headers: { 'Content-Type': 'application/json' } })
  const body = await r.json().catch(() => null)
  if (!r.ok) throw new Error(body?.detail ?? `Error ${r.status}`)
  return body as T
}

/** Conexión con el banco (lectura oficial PSD2) y carpeta vigilada de extractos. */
export function BankConnect({ onChanged }: { onChanged: () => void }) {
  const [status, setStatus] = useState<Status | null>(null)
  const [banks, setBanks] = useState<string[]>([])
  const [bank, setBank] = useState('MyInvestor')
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(() => {
    const q = window.location.hash.split('?')[1] ?? ''
    const result = new URLSearchParams(q).get('banco')
    if (result === 'ok') return { ok: true, text: 'Banco conectado: ya se han traído tus movimientos.' }
    if (result === 'error') return { ok: false, text: 'No se ha podido completar la conexión con el banco.' }
    if (result === 'cancelado') return { ok: false, text: 'Has cancelado la autorización en el banco.' }
    return null
  })
  const [busy, setBusy] = useState(false)

  const load = () =>
    call<Status>('/api/bank/status')
      .then((s) => {
        setStatus(s)
        if (s.configured) call<string[]>('/api/bank/banks').then(setBanks).catch(() => setBanks([]))
      })
      .catch(() => setStatus(null))

  useEffect(() => {
    load()
  }, [])

  if (!status || status.demo) return null

  async function run(action: () => Promise<string>) {
    setBusy(true)
    try {
      setMessage({ ok: true, text: await action() })
      onChanged()
      load()
    } catch (e) {
      setMessage({ ok: false, text: (e as Error).message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h2>Conexión con el banco <Help topic="bank" /></h2>
      <p className="muted small">
        Tus movimientos entran solos en Gastos, por la vía oficial europea (PSD2): autorizas el acceso en la web de tu
        banco, de solo lectura, y Aleph nunca ve tu contraseña. El permiso dura unos 6 meses y se renueva con un clic.
      </p>
      {message && <p className={`small ${message.ok ? 'good' : 'bad'}`}>{message.text}</p>}

      {!status.configured ? (
        <p className="small banner warn">
          Falta activar la conexión: hace falta una cuenta gratuita en Enable Banking (el intermediario autorizado que
          habla con los bancos). Pide al asistente de Claude Code que te guíe, o mira «Conectar el banco» en el README.
        </p>
      ) : (
        <>
          {status.connections.map((c) => (
            <div key={c.id} className="bank-conn">
              <div>
                <b>{c.bank}</b>{' '}
                <span className="muted small">
                  {c.accounts.map((a) => `${a.name}${a.iban ? ` ${a.iban}` : ''}`).join(', ')}
                </span>
                <div className="small">
                  {c.expired ? (
                    <span className="bad">El permiso ha caducado: vuelve a conectarlo.</span>
                  ) : (
                    <span className="muted">
                      Última lectura: {c.last_sync ? formatDate(c.last_sync) : 'nunca'}
                      {c.valid_until && ` · permiso hasta el ${formatDate(c.valid_until)}`}
                    </span>
                  )}
                  {c.last_error && <div className="bad">{c.last_error}</div>}
                </div>
              </div>
              <button
                className="link small muted"
                onClick={() =>
                  run(async () => {
                    await fetch(`/api/bank/connections/${c.id}`, { method: 'DELETE' })
                    return `${c.bank} desconectado. Los movimientos ya traídos se quedan.`
                  })
                }
              >
                Desconectar
              </button>
            </div>
          ))}
          <div className="inline-edit">
            {status.connections.length > 0 && (
              <button
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    const r = await call<{ created: number; errors: string[] }>('/api/bank/sync', { method: 'POST' })
                    return `${r.created} movimientos nuevos.${r.errors.length ? ' ' + r.errors.join(' ') : ''}`
                  })
                }
              >
                Traer movimientos ahora
              </button>
            )}
            <select value={bank} onChange={(e) => setBank(e.target.value)} aria-label="Banco">
              {(banks.length ? banks : ['MyInvestor']).map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
            <button
              disabled={busy}
              onClick={async () => {
                setBusy(true)
                try {
                  const r = await call<{ url: string }>('/api/bank/connect', {
                    method: 'POST',
                    body: JSON.stringify({ bank }),
                  })
                  window.location.href = r.url // a la web del banco para autorizar
                } catch (e) {
                  setMessage({ ok: false, text: (e as Error).message })
                  setBusy(false)
                }
              }}
            >
              Conectar {bank}
            </button>
          </div>
        </>
      )}

      <h3>Carpeta vigilada <Help topic="watch_folder" /></h3>
      <p className="muted small">
        Para tus fondos de Inversis (que no tienen conexión oficial): descarga el extracto como siempre y Aleph lo
        importa solo desde <code>{status.watch_dir}</code> al abrir la app y cada tarde. También sirve para extractos del
        banco.
      </p>
      <div className="inline-edit">
        <button
          disabled={busy}
          onClick={() =>
            run(async () => {
              const r = await call<{ files: FileRow[] }>('/api/bank/scan', { method: 'POST' })
              return r.files.length ? r.files.map((f) => `${f.name}: ${f.message}`).join(' · ') : 'No hay extractos nuevos.'
            })
          }
        >
          Revisar la carpeta ahora
        </button>
      </div>
      {status.files.length > 0 && (
        <ul className="small file-list">
          {status.files.map((f) => (
            <li key={f.name + f.imported_at}>
              {f.name} <span className="muted">· {formatDate(f.imported_at)} · {f.message}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
