// Instalar Aleph como aplicación (ventana e icono propios). Chrome avisa de que se puede con el
// evento «beforeinstallprompt»: se guarda para lanzarlo cuando el usuario pulse el botón.

type PromptEvent = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> }

let deferred: PromptEvent | null = null
export const INSTALL_EVENT = 'aleph-install'

export function startInstall(): void {
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault() // sin la barra de Chrome: se ofrece desde Ajustes
    deferred = e as PromptEvent
    window.dispatchEvent(new Event(INSTALL_EVENT))
  })
  window.addEventListener('appinstalled', () => {
    deferred = null
    window.dispatchEvent(new Event(INSTALL_EVENT))
  })
}

/** ¿Se está usando ya como aplicación (en su propia ventana)? */
export const isInstalled = () => window.matchMedia('(display-mode: standalone)').matches

export const canInstall = () => deferred !== null

export async function install(): Promise<boolean> {
  if (!deferred) return false
  await deferred.prompt()
  const { outcome } = await deferred.userChoice
  deferred = null
  window.dispatchEvent(new Event(INSTALL_EVENT))
  return outcome === 'accepted'
}
