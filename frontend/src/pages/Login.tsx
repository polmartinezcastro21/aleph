import { useState, type FormEvent } from 'react'
import { authApi, type AuthUser } from '../authApi'
import { GoogleButton } from '../components/GoogleButton'

type Mode = 'login' | 'create'

/** Pantalla de entrada: iniciar sesión o crear la cuenta (la primera vez, o si el registro está abierto). */
export function Login({
  setup,
  registrationOpen = false,
  demo = false,
  guest = false,
  googleClientId = null,
  onDone,
}: {
  setup: boolean
  registrationOpen?: boolean
  demo?: boolean
  guest?: boolean
  googleClientId?: string | null
  onDone: (u: AuthUser) => void
}) {
  const canCreate = setup || registrationOpen
  const [mode, setMode] = useState<Mode>(setup ? 'create' : 'login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const creating = canCreate && mode === 'create'

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (creating && password !== repeat) {
      setError('Las dos contraseñas no coinciden')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const user = !creating
        ? await authApi.login(email, password)
        : setup
          ? await authApi.setup(name, email, password)
          : await authApi.register(name, email, password)
      onDone(user)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  function switchTo(m: Mode) {
    setMode(m)
    setError(null)
  }

  return (
    <div className="login-wrap">
      <form className="card login" onSubmit={submit}>
        <h1>Aleph</h1>
        {demo && (
          <div className="demo-box">
            <p className="small">
              Esto es una <b>demo</b>: una app personal para seguir inversiones, analizar el mercado, calcular
              impuestos y controlar gastos. Entra como invitado para verla con datos de ejemplo.
            </p>
          </div>
        )}

        {canCreate && (
          <div className="segmented login-tabs" role="tablist">
            <button type="button" role="tab" aria-selected={mode === 'login'} className={mode === 'login' ? 'active' : ''} onClick={() => switchTo('login')}>
              Iniciar sesión
            </button>
            <button type="button" role="tab" aria-selected={mode === 'create'} className={mode === 'create' ? 'active' : ''} onClick={() => switchTo('create')}>
              Crear cuenta
            </button>
          </div>
        )}

        {creating ? (
          <p className="muted small">
            {setup
              ? 'Primera vez: crea tu cuenta. Se conservan todas tus carteras y datos.'
              : 'Crea tu cuenta para empezar.'}{' '}
            La contraseña se guarda cifrada (solo una "huella"), nunca tal cual.
          </p>
        ) : (
          <p className="muted small">
            {setup ? 'Si ya creaste tu cuenta, entra con tu correo y contraseña.' : 'Entra con tu correo y contraseña.'}
          </p>
        )}

        {creating && (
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
            autoComplete={creating ? 'new-password' : 'current-password'} />
        </label>
        {creating && (
          <>
            <label>
              Repite la contraseña
              <input type="password" value={repeat} onChange={(e) => setRepeat(e.target.value)} required autoComplete="new-password" />
            </label>
            <p className="muted small">Al menos 10 caracteres, mezclando mayúsculas y minúsculas.</p>
          </>
        )}
        {error && <p className="small bad">{error}</p>}
        <button type="submit" disabled={busy}>{busy ? '…' : creating ? 'Crear cuenta' : 'Entrar'}</button>

        {googleClientId && (
          <>
            <p className="muted small login-or">o</p>
            <GoogleButton clientId={googleClientId} onDone={onDone} onError={setError} />
          </>
        )}

        {(guest || demo) && (
          <div className="guest-box">
            <p className="muted small login-or">o</p>
            <button
              type="button"
              className="secondary"
              onClick={async () => {
                try {
                  onDone(await authApi.guest())
                } catch (err) {
                  setError((err as Error).message)
                }
              }}
            >
              Entrar como invitado
            </button>
            <p className="muted small">
              {demo
                ? 'Sin cuenta. Verás la app con datos de ejemplo.'
                : 'Sin cuenta ni contraseña. El invitado tiene sus propios datos, separados de los de tu cuenta.'}
            </p>
          </div>
        )}
      </form>
    </div>
  )
}
