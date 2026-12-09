import { GoogleButton } from '../components/GoogleButton'
import { useState, type FormEvent } from 'react'
import { authApi, type AuthUser } from '../authApi'

/** Pantalla de entrada. Con `setup`, es la primera vez: se crea la contraseña. */
export function Login({
  setup,
  demo = false,
  googleClientId = null,
  onDone,
}: {
  setup: boolean
  demo?: boolean
  googleClientId?: string | null
  onDone: (u: AuthUser) => void
}) {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (setup && password !== repeat) {
      setError('Las dos contraseñas no coinciden')
      return
    }
    setBusy(true)
    setError(null)
    try {
      onDone(setup ? await authApi.setup(name, email, password) : await authApi.login(email, password))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-wrap">
      <form className="card login" onSubmit={submit}>
        <h1>Cartera</h1>
        {demo && (
          <div className="demo-box">
            <p className="small">
              Esto es una <b>demo</b> con datos inventados: una app personal para seguir inversiones, analizar el
              mercado, calcular impuestos y controlar gastos.
            </p>
            <button
              type="button"
              onClick={async () => {
                try {
                  onDone(await authApi.demo())
                } catch (err) {
                  setError((err as Error).message)
                }
              }}
            >
              Entrar en la demo
            </button>
          </div>
        )}
        {setup ? (
          <p className="muted small">
            Primera vez: crea tu cuenta. Se conservan todas tus carteras y datos. La contraseña se
            guarda cifrada (solo una "huella"), nunca tal cual.
          </p>
        ) : (
          <p className="muted small">Inicia sesión para continuar.</p>
        )}
        {setup && (
          <label>
            Nombre
            <input value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" />
          </label>
        )}
        <label>
          Correo
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
        </label>
        <label>
          Contraseña
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required
            autoComplete={setup ? 'new-password' : 'current-password'} />
        </label>
        {setup && (
          <>
            <label>
              Repite la contraseña
              <input type="password" value={repeat} onChange={(e) => setRepeat(e.target.value)} required autoComplete="new-password" />
            </label>
            <p className="muted small">Al menos 10 caracteres, mezclando mayúsculas y minúsculas.</p>
          </>
        )}
        {error && <p className="small bad">{error}</p>}
        <button type="submit" disabled={busy}>{busy ? '…' : setup ? 'Crear cuenta' : 'Entrar'}</button>
        {googleClientId && (
          <>
            <p className="muted small login-or">o</p>
            <GoogleButton clientId={googleClientId} onDone={onDone} onError={setError} />
          </>
        )}
      </form>
    </div>
  )
}
