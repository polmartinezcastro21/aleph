import { useEffect, useState } from 'react'
import { canInstall, install, INSTALL_EVENT, isInstalled } from '../install'
import { FIXED, GROUPS, hiddenEntries, MENU_EVENT, setHidden } from '../menu'

/** Instalar Aleph como aplicación de Chrome (ventana e icono propios). */
export function InstallApp() {
  const [, refresh] = useState(0)
  useEffect(() => {
    const r = () => refresh((n) => n + 1)
    window.addEventListener(INSTALL_EVENT, r)
    return () => window.removeEventListener(INSTALL_EVENT, r)
  }, [])
  if (isInstalled()) return <p className="small muted">✓ Estás usando Aleph como aplicación.</p>
  return (
    <div className="settings-block">
      <b className="small">🖥️ Aleph como aplicación</b>
      {canInstall() ? (
        <>
          <p className="small muted">Con su propia ventana e icono en la barra de tareas, como Spotify.</p>
          <button onClick={() => install()}>Instalar Aleph</button>
        </>
      ) : (
        <p className="small muted">
          Ya está instalada, o Chrome aún no lo ofrece. Si no la tienes, pulsa el icono de instalar (una pantalla con una
          flecha) al final de la barra de direcciones.
        </p>
      )}
    </div>
  )
}

/** Qué secciones salen en el menú (las ocultas siguen funcionando si llegas por un enlace). */
export function MenuSettings() {
  const [hidden, setH] = useState(hiddenEntries)
  useEffect(() => {
    const r = () => setH(hiddenEntries())
    window.addEventListener(MENU_EVENT, r)
    return () => window.removeEventListener(MENU_EVENT, r)
  }, [])
  return (
    <details className="settings-block">
      <summary className="small">
        <b>☰ Secciones del menú</b> {hidden.size > 0 && <span className="muted">({hidden.size} ocultas)</span>}
      </summary>
      <div className="menu-checks">
        {GROUPS.flatMap((g) => g.entries)
          .filter((e) => !FIXED.has(e.key))
          .map((e) => (
            <label key={e.key} className="small">
              <input type="checkbox" checked={!hidden.has(e.key)} onChange={(ev) => setHidden(e.key, !ev.target.checked)} /> {e.label}
            </label>
          ))}
      </div>
    </details>
  )
}
