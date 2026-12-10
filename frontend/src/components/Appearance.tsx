import { useState } from 'react'
import { STYLES, applyAppearance, savedAppearance, saveAppearance, type StyleName, type ThemeMode } from '../appearance'

export function Appearance() {
  const [{ style, mode }, setState] = useState(savedAppearance)

  function change(next: { style: StyleName; mode: ThemeMode }) {
    setState(next)
    applyAppearance(next.style, next.mode)
    saveAppearance(next.style, next.mode)
  }

  return (
    <div className="appearance">
      <span className="nav-title">Apariencia</span>
      <div className="style-swatches">
        {(Object.keys(STYLES) as StyleName[]).map((s) => (
          <button
            key={s}
            className={s === style ? 'active' : ''}
            aria-pressed={s === style}
            onClick={() => change({ style: s, mode })}
          >
            <i style={{ background: STYLES[s].swatch }} />
            {STYLES[s].name}
          </button>
        ))}
      </div>
      <div className="segmented" role="group" aria-label="Modo">
        {(
          [
            ['auto', 'Auto'],
            ['light', 'Claro'],
            ['dark', 'Oscuro'],
          ] as const
        ).map(([m, label]) => (
          <button key={m} className={m === mode ? 'active' : ''} onClick={() => change({ style, mode: m })}>
            {label}
          </button>
        ))}
      </div>
    </div>
  )
}
