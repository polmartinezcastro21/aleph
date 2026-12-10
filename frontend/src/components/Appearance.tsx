import { useState } from 'react'
import { ACCENTS, STYLES, applyAppearance, savedAppearance, saveAppearance, type Look, type StyleName } from '../appearance'

export function Appearance() {
  const [look, setLook] = useState(savedAppearance)
  const custom = look.accent !== 'style' && !ACCENTS.some((a) => a.id === look.accent)

  function change(patch: Partial<Look>) {
    const next = { ...look, ...patch }
    setLook(next)
    applyAppearance(next)
    saveAppearance(next)
  }

  return (
    <div className="appearance">
      <b>Apariencia</b>
      <span className="muted small">Estilo</span>
      <div className="style-swatches">
        {(Object.keys(STYLES) as StyleName[]).map((s) => (
          <button key={s} className={s === look.style ? 'active' : ''} aria-pressed={s === look.style} onClick={() => change({ style: s })}>
            <i style={{ background: STYLES[s].swatch }} />
            {STYLES[s].name}
          </button>
        ))}
      </div>
      <span className="muted small">Fondo</span>
      <div className="segmented" role="group" aria-label="Modo">
        {(
          [
            ['auto', 'Auto'],
            ['light', 'Claro'],
            ['dark', 'Oscuro'],
          ] as const
        ).map(([m, label]) => (
          <button key={m} className={m === look.mode ? 'active' : ''} onClick={() => change({ mode: m })}>
            {label}
          </button>
        ))}
      </div>
      <span className="muted small">Color</span>
      <div className="accent-dots" role="group" aria-label="Color">
        {ACCENTS.map((a) => (
          <button
            key={a.id}
            className={a.id === look.accent ? 'active' : ''}
            style={{ background: a.id }}
            title={a.name}
            aria-label={a.name}
            aria-pressed={a.id === look.accent}
            onClick={() => change({ accent: a.id })}
          />
        ))}
        <label className={`custom ${custom ? 'active' : ''}`} title="Otro color" style={custom ? { background: look.accent } : undefined}>
          <input
            type="color"
            value={custom ? look.accent : '#6d4fe0'}
            onChange={(e) => change({ accent: e.target.value })}
            aria-label="Otro color"
          />
        </label>
      </div>
    </div>
  )
}
