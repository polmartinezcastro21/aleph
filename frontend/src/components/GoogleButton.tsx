import { useEffect, useRef } from 'react'
import { authApi, type AuthUser } from '../authApi'

type GoogleId = {
  initialize: (o: { client_id: string; callback: (r: { credential: string }) => void }) => void
  renderButton: (el: HTMLElement, o: Record<string, string | number>) => void
}
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } }
  }
}

/** Botón oficial «Continuar con Google». Google confirma quién eres; la app no ve tu contraseña. */
export function GoogleButton({
  clientId,
  onDone,
  onError,
}: {
  clientId: string
  onDone: (u: AuthUser) => void
  onError: (msg: string) => void
}) {
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const init = () => {
      const id = window.google?.accounts.id
      if (!id || !box.current) return
      id.initialize({
        client_id: clientId,
        callback: (r) => {
          authApi
            .google(r.credential)
            .then(onDone)
            .catch((e: Error) => onError(e.message))
        },
      })
      id.renderButton(box.current, { theme: 'outline', size: 'large', text: 'continue_with', locale: 'es', width: 280 })
    }
    if (window.google?.accounts) {
      init()
      return
    }
    const script = document.createElement('script')
    script.src = 'https://accounts.google.com/gsi/client'
    script.async = true
    script.onload = init
    script.onerror = () => onError('No se ha podido cargar el botón de Google (¿sin conexión?)')
    document.head.append(script)
  }, [clientId, onDone, onError])

  return <div ref={box} className="google-button" />
}
