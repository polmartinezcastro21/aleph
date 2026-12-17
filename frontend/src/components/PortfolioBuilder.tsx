import { useEffect, useMemo, useState } from 'react'
import { realCost } from '../fundCost'
import type { FundRow } from '../fundsApi'
import { formatMoney } from '../format'
import { Help } from './Help'

type Slot = { category: string; label: string; weight: number }
type Profile = { id: string; name: string; equity: number; sentence: string; horizon: string; slots: Slot[] }

// Repartos clásicos de una cartera indexada: acciones del mundo (con algo de emergentes) y bonos.
const PROFILES: Profile[] = [
  {
    id: 'muy-prudente', name: 'Muy prudente', equity: 20, horizon: '2-4 años',
    sentence: 'Sobre todo bonos. En un año muy malo podría caer alrededor de un 8-10 %.',
    slots: [
      { category: 'global', label: 'Acciones del mundo', weight: 18 },
      { category: 'emerging', label: 'Acciones emergentes', weight: 2 },
      { category: 'euro_gov_bonds', label: 'Bonos de gobiernos del euro', weight: 40 },
      { category: 'global_bonds', label: 'Bonos del mundo (en euros)', weight: 30 },
      { category: 'money_market', label: 'Monetario', weight: 10 },
    ],
  },
  {
    id: 'prudente', name: 'Prudente', equity: 40, horizon: '4-6 años',
    sentence: 'Más bonos que acciones. En un año muy malo podría caer alrededor de un 15 %.',
    slots: [
      { category: 'global', label: 'Acciones del mundo', weight: 36 },
      { category: 'emerging', label: 'Acciones emergentes', weight: 4 },
      { category: 'euro_gov_bonds', label: 'Bonos de gobiernos del euro', weight: 30 },
      { category: 'global_bonds', label: 'Bonos del mundo (en euros)', weight: 30 },
    ],
  },
  {
    id: 'equilibrado', name: 'Equilibrado', equity: 60, horizon: '6-10 años',
    sentence: 'La cartera «60/40» clásica. En un año muy malo podría caer alrededor de un 20-25 %.',
    slots: [
      { category: 'global', label: 'Acciones del mundo', weight: 54 },
      { category: 'emerging', label: 'Acciones emergentes', weight: 6 },
      { category: 'global_bonds', label: 'Bonos del mundo (en euros)', weight: 20 },
      { category: 'euro_gov_bonds', label: 'Bonos de gobiernos del euro', weight: 20 },
    ],
  },
  {
    id: 'dinamico', name: 'Dinámico', equity: 80, horizon: '10-15 años',
    sentence: 'Sobre todo acciones. En un año muy malo podría caer alrededor de un 30 %.',
    slots: [
      { category: 'global', label: 'Acciones del mundo', weight: 70 },
      { category: 'emerging', label: 'Acciones emergentes', weight: 10 },
      { category: 'global_bonds', label: 'Bonos del mundo (en euros)', weight: 20 },
    ],
  },
  {
    id: 'agresivo', name: 'Agresivo', equity: 100, horizon: 'más de 15 años',
    sentence: 'Todo en acciones. En un año muy malo podría caer un 40-50 % (como en 2008).',
    slots: [
      { category: 'global', label: 'Acciones del mundo', weight: 80 },
      { category: 'emerging', label: 'Acciones emergentes', weight: 10 },
      { category: 'small_cap', label: 'Pequeñas empresas del mundo', weight: 10 },
    ],
  },
]

const pct = (v: number | null | undefined, d = 2) =>
  v === null || v === undefined ? '—' : `${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: d, minimumFractionDigits: d })} %`

type Portfolio = { id: number; name: string; kind: string }
const BOND_SLOTS = new Set(['global_bonds', 'euro_gov_bonds', 'money_market'])

/** Constructor de cartera de fondos: perfil de riesgo → reparto → el fondo más barato de cada parte. */
export function PortfolioBuilder({ rows, onOpenSheet }: { rows: FundRow[]; onOpenSheet: (id: number) => void }) {
  const [profileId, setProfileId] = useState('dinamico')
  const [onlyTransferable, setOnlyTransferable] = useState(true)
  const [esg, setEsg] = useState(false)
  const [choice, setChoice] = useState<Record<string, number>>({})
  const [amount, setAmount] = useState('10000')
  const [monthly, setMonthly] = useState('300')
  const [portfolios, setPortfolios] = useState<Portfolio[]>([])
  const [target, setTarget] = useState<string>('')
  const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/portfolios')
      .then((r) => (r.ok ? r.json() : []))
      .then((list: Portfolio[]) => setPortfolios(list.filter((p) => p.kind === 'real')))
      .catch(() => setPortfolios([]))
  }, [])

  const profile = PROFILES.find((p) => p.id === profileId)!

  // Para cada parte: los fondos posibles, del más barato al más caro.
  const slots = useMemo(
    () =>
      profile.slots.map((slot) => {
        const cat = esg && slot.category === 'global' ? 'global_esg' : slot.category
        const all = rows.filter((r) => r.category === cat)
        // En acciones, sin clases cubiertas a euros (son otro producto); en bonos, la cubierta es
        // justo la buena (quita el riesgo de divisa). Y mejor de acumulación que de reparto.
        const bonds = BOND_SLOTS.has(slot.category)
        const plain = all.filter((r) => (bonds || !r.hedged) && r.distributes !== true)
        const base = plain.length ? plain : all
        const preferred = onlyTransferable ? base.filter((r) => r.transferable) : base
        // Si no hay fondo traspasable en esa categoría, se usa un ETF (y se avisa).
        const pool = (preferred.length ? preferred : base)
          .map((r) => ({ r, cost: realCost(r, rows) }))
          .sort((a, b) => (a.cost ?? 9) - (b.cost ?? 9))
        const key = `${profileId}:${slot.category}`
        const picked = pool.find((p) => p.r.id === choice[key]) ?? pool[0]
        return { ...slot, key, pool, picked, fallbackEtf: onlyTransferable && !preferred.length && base.length > 0 }
      }),
    [profile, rows, onlyTransferable, esg, choice, profileId],
  )

  const chosen = slots.filter((s) => s.picked)
  const totalW = chosen.reduce((a, s) => a + s.weight, 0)
  const avg = (f: (r: FundRow) => number | null | undefined) => {
    const parts = chosen.map((s) => [s.weight, f(s.picked!.r)] as const).filter(([, v]) => v !== null && v !== undefined)
    const w = parts.reduce((a, [w]) => a + w, 0)
    return w ? parts.reduce((a, [w, v]) => a + w * (v as number), 0) / w : null
  }
  const cost = avg((r) => realCost(r, rows))
  const ret5 = avg((r) => r.metrics.return_5y)
  const n = Number(amount.replace(/\./g, '').replace(',', '.')) || 0
  const m = Number(monthly.replace(/\./g, '').replace(',', '.')) || 0

  async function apply() {
    setMsg(null)
    let pid = Number(target)
    if (target === 'new') {
      const r = await fetch('/api/portfolios', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: `Mi cartera ${profile.name.toLowerCase()}`, kind: 'real' }),
      })
      if (!r.ok) return setMsg('No se ha podido crear la cartera')
      pid = (await r.json()).id
    }
    if (!pid) return setMsg('Elige una cartera')
    const body = chosen.map((s) => ({ instrument_id: s.picked!.r.id, percent: Math.round((s.weight / totalW) * 10000) / 100 }))
    // Que sume exactamente 100 (por los redondeos).
    const diff = Math.round((100 - body.reduce((a, b) => a + b.percent, 0)) * 100) / 100
    body[0].percent = Math.round((body[0].percent + diff) * 100) / 100
    const r = await fetch(`/api/portfolios/${pid}/targets`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    setMsg(r.ok ? 'Guardado como reparto objetivo. En «Objetivos y plan» verás cada mes cómo repartir tu aportación para mantenerlo.' : 'No se ha podido guardar el reparto')
  }

  return (
    <section className="card builder">
      <div className="card-head">
        <div>
          <h2>
            Constructor de cartera <Help topic="builder" />
          </h2>
          <p className="muted small">Elige cuánto riesgo quieres asumir y Aleph te propone una cartera de fondos indexados, con el más barato de cada parte.</p>
        </div>
      </div>

      <div className="builder-profiles" role="group" aria-label="Perfil de riesgo">
        {PROFILES.map((p) => (
          <button key={p.id} className={p.id === profileId ? 'active' : ''} onClick={() => setProfileId(p.id)}>
            <b>{p.name}</b>
            <span className="small">{p.equity} % acciones</span>
          </button>
        ))}
      </div>
      <p className="small">
        <b>{profile.name}:</b> {profile.sentence} Pensado para dinero que no vas a necesitar en <b>{profile.horizon}</b>.
      </p>
      <div className="builder-options small">
        <label>
          <input type="checkbox" checked={onlyTransferable} onChange={(e) => setOnlyTransferable(e.target.checked)} /> Solo fondos traspasables (sin
          impuestos al cambiar)
        </label>
        <label>
          <input type="checkbox" checked={esg} onChange={(e) => setEsg(e.target.checked)} /> Versión sostenible (ESG)
        </label>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Parte</th>
              <th className="num">Peso</th>
              <th>Fondo</th>
              <th className="num">Te cuesta</th>
              <th className="num">Compras ahora</th>
              <th className="num">Cada mes</th>
            </tr>
          </thead>
          <tbody>
            {slots.map((s) => (
              <tr key={s.key} className="static">
                <td>{s.label}</td>
                <td className="num">{s.weight} %</td>
                <td>
                  {s.pool.length === 0 ? (
                    <span className="muted small">No hay ningún fondo de esta categoría</span>
                  ) : (
                    <>
                      <select value={s.picked?.r.id} onChange={(e) => setChoice({ ...choice, [s.key]: Number(e.target.value) })} aria-label={`Fondo para ${s.label}`}>
                        {s.pool.map(({ r, cost }) => (
                          <option key={r.id} value={r.id}>
                            {r.name} ({pct(cost)})
                          </option>
                        ))}
                      </select>
                      <button className="sheet-button" onClick={() => s.picked && onOpenSheet(s.picked.r.id)}>
                        Ficha
                      </button>
                      {s.picked?.r.is_etf && <div className="small warn">ETF: no se puede traspasar sin impuestos{s.fallbackEtf ? ' (no hay fondo traspasable de esta categoría)' : ''}</div>}
                    </>
                  )}
                </td>
                <td className="num">{pct(s.picked?.cost ?? null)}</td>
                <td className="num">{s.picked ? formatMoney((n * s.weight) / totalW) : '—'}</td>
                <td className="num">{s.picked ? formatMoney((m * s.weight) / totalW) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="builder-summary">
        <label className="small">
          Inviertes ahora <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" aria-label="Importe inicial" /> €
        </label>
        <label className="small">
          y cada mes <input value={monthly} onChange={(e) => setMonthly(e.target.value)} inputMode="decimal" aria-label="Aportación mensual" /> €
        </label>
        <span className="small">
          Coste medio: <b>{pct(cost)}</b> al año ({cost !== null ? formatMoney(n * cost) : '—'} al año con {formatMoney(n)}) · Rentabilidad de los últimos 5
          años: <b>{pct(ret5, 1)}</b> al año
        </span>
      </div>

      <div className="builder-apply">
        <select value={target} onChange={(e) => setTarget(e.target.value)} aria-label="Cartera donde guardarlo">
          <option value="">Guardar como reparto objetivo de…</option>
          {portfolios.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
          <option value="new">Una cartera nueva («Mi cartera {profile.name.toLowerCase()}»)</option>
        </select>
        <button onClick={apply} disabled={!target || !chosen.length}>
          Guardar
        </button>
      </div>
      {msg && <p className="small">{msg}</p>}
      <p className="muted small">
        La rentabilidad pasada no garantiza la futura. No es una recomendación personal: los repartos son los clásicos de la
        inversión indexada y los fondos, los más baratos que conoce Aleph en cada categoría.
      </p>
    </section>
  )
}
