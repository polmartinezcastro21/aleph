import QRCode from 'qrcode'
import { useEffect, useState } from 'react'

type Status = { enabled: boolean; topic: string | null; server: string; url: string | null; min_severity: 'info' | 'aviso' | 'grave' }

async function call(path: string, method = 'GET', body?: unknown): Promise<Status> {
  const r = await fetch(`/api/notify${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `Error ${r.status}`)
  return r.json()
}

/** Avisos en el móvil (con la app gratuita ntfy): activar, enlazar con un QR y probar. */
export function MobileNotify() {
  const [s, setS] = useState<Status | null>(null)
  const [qr, setQr] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    call('').then(setS).catch(() => setS(null))
  }, [])

  useEffect(() => {
    if (!s?.url) return
    QRCode.toDataURL(s.url, { margin: 1, width: 180 }).then(setQr).catch(() => setQr(null))
  }, [s?.url])

  if (!s) return null

  const run = (p: Promise<Status | { sent: boolean }>, ok?: string) =>
    p
      .then((r) => {
        if ('enabled' in r) setS(r)
        setMsg(ok ?? null)
      })
      .catch((e: Error) => setMsg(e.message))

  return (
    <div className="mobile-notify">
      <b className="small">📱 Avisos en el móvil</b>
      {!s.enabled ? (
        <>
          <p className="small muted">Recibe las alertas de Aleph en el móvil aunque no lo tengas abierto. Gratis y sin cuenta.</p>
          <button onClick={() => run(call('/enable', 'POST'))}>Activar</button>
        </>
      ) : (
        <>
          <ol className="small">
            <li>
              Instala la app gratuita <b>ntfy</b> (Google Play o App Store).
            </li>
            <li>
              Escanea este código con la cámara del móvil, o en la app pulsa <b>+</b> y escribe el canal:
              <code className="notify-topic">{s.topic}</code>
            </li>
          </ol>
          {qr && <img className="notify-qr" src={qr} alt="Código QR del canal de avisos" width={180} height={180} />}
          <label className="small">
            Avisarme de{' '}
            <select value={s.min_severity} onChange={(e) => run(call('', 'PUT', { min_severity: e.target.value }))}>
              <option value="info">todas las alertas</option>
              <option value="aviso">avisos y alertas graves</option>
              <option value="grave">solo las graves</option>
            </select>
          </label>
          <div className="notify-actions">
            <button onClick={() => run(call('/test', 'POST'), 'Enviado: debería llegarte en unos segundos.')}>Enviar una prueba</button>
            <button className="link small" onClick={() => run(call('/disable', 'POST'), 'Avisos desactivados.')}>
              Desactivar
            </button>
          </div>
          <p className="muted small">
            Los avisos pasan por el servidor público de ntfy: solo los recibe quien conozca el canal, que es secreto. No se envían
            importes ni datos de tu cuenta.
          </p>
        </>
      )}
      {msg && <p className="small">{msg}</p>}
    </div>
  )
}
