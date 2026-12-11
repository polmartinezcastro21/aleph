// Inicio de sesión.

export type AuthUser = { id: number; name: string; email: string | null }
export type AuthStatus = {
  setup_required: boolean
  registration_open: boolean
  demo_mode: boolean
  guest_enabled?: boolean
  google_client_id: string | null
  user: AuthUser | null
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!r.ok) {
    const data = await r.json().catch(() => null)
    const d = data?.detail
    throw new Error(Array.isArray(d) ? 'Revisa los datos (¿el correo es válido?)' : (d ?? `Error ${r.status}`))
  }
  return r.status === 204 ? (undefined as T) : r.json()
}

export const authApi = {
  status: () => call<AuthStatus>('/api/auth/status'),
  setup: (name: string, email: string, password: string) => call<AuthUser>('/api/auth/setup', { name, email, password }),
  register: (name: string, email: string, password: string) =>
    call<AuthUser>('/api/auth/register', { name, email, password }),
  login: (email: string, password: string) => call<AuthUser>('/api/auth/login', { email, password }),
  demo: () => call<AuthUser>('/api/auth/demo', {}),
  guest: () => call<AuthUser>('/api/auth/guest', {}),
  google: (credential: string) => call<AuthUser>('/api/auth/google', { credential }),
  logout: () => call<void>('/api/auth/logout', {}),
}

/** Si cualquier llamada a la API responde 401 (sesión caducada), se avisa a la app. */
export function watchSessionExpiry(onExpired: () => void) {
  const original = window.fetch.bind(window)
  window.fetch = async (input, init) => {
    const response = await original(input, init)
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    if (response.status === 401 && url.includes('/api/') && !url.includes('/api/auth/')) onExpired()
    return response
  }
}
