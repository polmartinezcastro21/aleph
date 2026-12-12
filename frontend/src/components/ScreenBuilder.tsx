import { useEffect, useState } from 'react'
import { FACTOR_SHORT, sectorEs, type Definitions, type Universe } from '../analysisApi'
import { Help } from './Help'
import { type Row, type Rule, type Screen } from '../screens'

const METRICS = ['pe', 'ev_to_ebitda', 'price_to_book', 'fcf_yield', 'dividend_yield', 'roe', 'roic', 'operating_margin',
  'revenue_cagr', 'net_debt_to_ebitda', 'return_12m', 'volatility_1y', 'max_drawdown_5y', 'market_cap']
const THESIS = ['Números sólidos', 'Mixta', 'Empresa de historia', 'Señales de peligro']
const MOAT = ['amplio', 'estrecho', 'ninguno']

type FieldDef = { key: string; label: string; kind: 'number' | 'text'; unit?: 'pct' | 'millions'; options?: string[]; hint?: string }

function fields(defs: Definitions, sectors: string[]): FieldDef[] {
  return [
    { key: 'health', label: 'Salud (1-5)', kind: 'number' },
    { key: 'stars', label: 'Estrellas (1-5)', kind: 'number' },
    { key: 'thesis', label: 'Prueba de la tesis', kind: 'text', options: THESIS },
    { key: 'moat', label: 'Foso', kind: 'text', options: MOAT },
    { key: 'sector', label: 'Sector', kind: 'text', options: sectors },
    { key: 'fair_upside', label: 'Potencial hasta su valor justo', kind: 'number', unit: 'pct' },
    { key: 'piotroski', label: 'Piotroski (0-9)', kind: 'number' },
    ...(Object.keys(FACTOR_SHORT) as (keyof typeof FACTOR_SHORT)[]).map(
      (f): FieldDef => ({ key: `factors.${f}`, label: `Factor ${FACTOR_SHORT[f].toLowerCase()} (0-100)`, kind: 'number' }),
    ),
    ...METRICS.map((m): FieldDef => {
      const d = defs.metrics[m]
      const unit = d?.format === 'pct' ? 'pct' : m === 'market_cap' ? 'millions' : undefined
      return { key: `metrics.${m}`, label: `${d?.label ?? m}${unit === 'millions' ? ' (millones)' : ''}`, kind: 'number', unit }
    }),
  ]
}

// Lo que se escribe (15 %, 1.000 millones) frente a lo que se guarda (0,15; 1e9).
const toStored = (f: FieldDef | undefined, typed: number) => (f?.unit === 'pct' ? typed / 100 : f?.unit === 'millions' ? typed * 1e6 : typed)
const toTyped = (f: FieldDef | undefined, stored: number) => (f?.unit === 'pct' ? stored * 100 : f?.unit === 'millions' ? stored / 1e6 : stored)

/** Filtros avanzados: reglas combinadas, que se pueden guardar con aviso de empresas nuevas. */
export function ScreenBuilder(props: {
  defs: Definitions
  rows: Row[]
  universe: Universe
  rules: Rule[]
  onRules: (r: Rule[]) => void
  matching: number
}) {
  const { defs, rows, universe, rules, onRules } = props
  const [saved, setSaved] = useState<Screen[]>([])
  const [current, setCurrent] = useState<number | null>(null)
  const [name, setName] = useState('')
  const [alert, setAlert] = useState(true)
  const [msg, setMsg] = useState<string | null>(null)
  const sectors = [...new Set(rows.map((r) => r.sector).filter(Boolean) as string[])].sort()
  const list = fields(defs, sectors)
  const byKey = new Map(list.map((f) => [f.key, f]))

  const load = () =>
    fetch('/api/screens')
      .then((r) => (r.ok ? r.json() : []))
      .then(setSaved)
      .catch(() => setSaved([]))
  useEffect(() => {
    load()
  }, [])

  const set = (i: number, patch: Partial<Rule>) => onRules(rules.map((r, k) => (k === i ? { ...r, ...patch } : r)))
  const changeField = (i: number, key: string) => {
    const f = byKey.get(key)
    onRules(rules.map((r, k) => (k === i ? (f?.kind === 'text' ? { field: key, op: 'eq', value: f.options?.[0] ?? '' } : { field: key, op: 'gte', value: 0 }) : r)))
  }

  async function save() {
    setMsg(null)
    const body = JSON.stringify({ name: name.trim() || 'Mi filtro', universe, rules, alert })
    const res = await fetch(current ? `/api/screens/${current}` : '/api/screens', {
      method: current ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
    })
    if (!res.ok) return setMsg('No se ha podido guardar')
    const s: Screen = await res.json()
    setCurrent(s.id)
    setMsg(alert ? 'Guardado. Te avisaremos cuando una empresa nueva lo cumpla.' : 'Guardado.')
    load()
  }

  async function remove() {
    if (!current) return
    await fetch(`/api/screens/${current}`, { method: 'DELETE' })
    setCurrent(null)
    setName('')
    onRules([])
    load()
  }

  function open(id: number) {
    const s = saved.find((x) => x.id === id)
    setCurrent(s?.id ?? null)
    setName(s?.name ?? '')
    setAlert(s?.alert ?? true)
    onRules(s?.rules ?? [])
    setMsg(s && s.universe !== universe ? `Este filtro es para ${s.universe === 'es' ? 'España' : s.universe === 'eu' ? 'Europa' : s.universe === 'us' ? 'EE. UU.' : 'tus empresas'}: cambia el mercado arriba.` : null)
  }

  return (
    <div className="screen-builder">
      <div className="screen-head">
        <b className="small">
          Filtros avanzados <Help topic="screens" />
        </b>
        {saved.length > 0 && (
          <select value={current ?? ''} onChange={(e) => (e.target.value ? open(Number(e.target.value)) : open(-1))} aria-label="Filtros guardados">
            <option value="">Mis filtros guardados…</option>
            {saved.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
                {s.alert ? ' 🔔' : ''}
              </option>
            ))}
          </select>
        )}
        <button className="link small" onClick={() => onRules([...rules, { field: 'health', op: 'gte', value: 4 }])}>
          + Añadir regla
        </button>
      </div>
      {rules.map((r, i) => {
        const f = byKey.get(r.field)
        return (
          <div key={i} className="screen-rule">
            <select value={r.field} onChange={(e) => changeField(i, e.target.value)} aria-label="Dato">
              {list.map((x) => (
                <option key={x.key} value={x.key}>{x.label}</option>
              ))}
            </select>
            {f?.kind === 'text' ? (
              <>
                <select value={r.op} onChange={(e) => set(i, { op: e.target.value as Rule['op'] })} aria-label="Condición">
                  <option value="eq">es</option>
                  <option value="ne">no es</option>
                </select>
                <select value={String(r.value)} onChange={(e) => set(i, { value: e.target.value })} aria-label="Valor">
                  {f.options?.map((o) => (
                    <option key={o} value={o}>{r.field === 'sector' ? sectorEs(o) : o}</option>
                  ))}
                </select>
              </>
            ) : (
              <>
                <select value={r.op} onChange={(e) => set(i, { op: e.target.value as Rule['op'] })} aria-label="Condición">
                  <option value="gte">al menos</option>
                  <option value="lte">como mucho</option>
                </select>
                <input
                  type="number"
                  step="any"
                  value={typeof r.value === 'number' ? Number(toTyped(f, r.value).toFixed(4)) : ''}
                  onChange={(e) => set(i, { value: e.target.value === '' ? null : toStored(f, Number(e.target.value)) })}
                  aria-label="Valor"
                />
                {f?.unit === 'pct' && <span className="small muted">%</span>}
              </>
            )}
            <button className="link small" onClick={() => onRules(rules.filter((_, k) => k !== i))} aria-label="Quitar regla">
              ✕
            </button>
          </div>
        )
      })}
      {rules.length > 0 && (
        <div className="screen-save">
          <span className="small">
            <b>{props.matching}</b> empresas cumplen todas las reglas
          </span>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Nombre del filtro" maxLength={100} />
          <label className="check small">
            <input type="checkbox" checked={alert} onChange={(e) => setAlert(e.target.checked)} /> Avisarme cuando entre una nueva
          </label>
          <button onClick={save}>{current ? 'Guardar cambios' : 'Guardar filtro'}</button>
          {current && (
            <button className="link small" onClick={remove}>
              Borrar filtro
            </button>
          )}
          <button className="link small" onClick={() => { setCurrent(null); setName(''); onRules([]) }}>
            Quitar reglas
          </button>
        </div>
      )}
      {msg && <p className="small muted">{msg}</p>}
    </div>
  )
}
