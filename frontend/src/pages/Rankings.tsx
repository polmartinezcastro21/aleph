import { useEffect, useState } from 'react'
import { Help } from '../components/Help'
import { LineChart, type LineData } from '../components/LineChart'
import {
  applies,
  CRITERIA,
  CRITERION,
  formatStat,
  KIND_LABEL,
  PROFILES,
  rankingsApi,
  score,
  type Asset,
  type AssetKind,
  type Criterion,
  type Weights,
} from '../rankingsApi'

const TABS: { id: 'all' | AssetKind; label: string }[] = [
  { id: 'all', label: 'Todo' },
  { id: 'stock', label: 'Acciones' },
  { id: 'etf', label: 'ETFs' },
  { id: 'fund', label: 'Fondos' },
]
const COLORS = ['--accent', '--c5', '--c4', '--c6']
const SHOW = 50

/** Rankings de inversiones según lo que busques, y comparador de 2 a 4. */
export function Rankings({ onOpen }: { onOpen: (kind: AssetKind, id: number) => void }) {
  const [assets, setAssets] = useState<Asset[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<'all' | AssetKind>('all')
  const [profile, setProfile] = useState('balanced')
  const [custom, setCustom] = useState<Weights>(PROFILES[1].weights)
  const [hideWeak, setHideWeak] = useState(true)
  const [query, setQuery] = useState('')
  const [picked, setPicked] = useState<number[]>([])

  useEffect(() => {
    rankingsApi.assets().then(setAssets).catch((e) => setError((e as Error).message))
  }, [])

  const kinds: AssetKind[] = tab === 'all' ? ['stock', 'etf', 'fund'] : [tab]
  const prof = PROFILES.find((p) => p.id === profile)
  // En «Todo» solo cuentan los criterios que tienen todas (los del precio), para comparar igual.
  const usable = (c: Criterion) => (tab === 'all' ? !c.kinds : kinds.some((k) => applies(c, k)))
  const weights: Weights = Object.fromEntries(
    Object.entries(profile === 'custom' ? custom : (prof?.weights ?? {})).filter(([k]) => usable(CRITERION[k as keyof typeof CRITERION])),
  )
  const profileAllowed = (p: (typeof PROFILES)[number]) => !p.kinds || (tab !== 'all' && p.kinds.includes(tab as AssetKind))

  // Unas 350 inversiones: se ordena al momento en cada cambio, sin necesidad de memorizar.
  const ranked = (() => {
    if (!assets) return []
    const pool = assets.filter((a) => kinds.includes(a.kind) && (!hideWeak || a.data_quality !== 'baja'))
    const scores = score(pool, weights)
    return pool
      .map((a) => ({ a, s: scores.get(a.id) }))
      .filter((x) => x.s && x.s.coverage >= 0.5)
      .sort((x, y) => y.s!.score - x.s!.score)
      .map((x, i) => ({ ...x, rank: i + 1 }))
  })()

  if (error) return <p className="banner bad">{error}</p>
  if (!assets) return <p className="muted">Calculando las cifras de unas 350 inversiones…</p>

  const q = query.trim().toLowerCase()
  const visible = (q ? ranked.filter((r) => `${r.a.name} ${r.a.ticker}`.toLowerCase().includes(q)) : ranked).slice(0, q ? 100 : SHOW)
  const cols = CRITERIA.filter((c) => (weights[c.key] ?? 0) > 0)
  const toggle = (id: number) =>
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= 4 ? p : [...p, id]))
  const pickedAssets = picked.map((id) => assets.find((a) => a.id === id)).filter((a): a is Asset => !!a)

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Rankings <Help topic="rankings" /></h2>
            <p className="muted small">
              Ordena acciones, ETFs y fondos según lo que busques. Cada inversión recibe una nota de 0 a 100 según su
              posición frente a las demás en cada criterio. Marca de 2 a 4 para compararlas abajo.
            </p>
          </div>
          <div className="segmented">
            {TABS.map((t) => (
              <button key={t.id} className={t.id === tab ? 'active' : ''} onClick={() => {
                setTab(t.id)
                if (PROFILES.find((p) => p.id === profile)?.kinds && t.id !== 'stock') setProfile('balanced')
              }}>
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div className="profiles">
          {PROFILES.filter(profileAllowed).map((p) => (
            <button key={p.id} className={`profile ${p.id === profile ? 'active' : ''}`} onClick={() => setProfile(p.id)}>
              <b>{p.name}</b>
              <span className="small muted">{p.description}</span>
            </button>
          ))}
          <button className={`profile ${profile === 'custom' ? 'active' : ''}`} onClick={() => setProfile('custom')}>
            <b>A mi manera</b>
            <span className="small muted">Tú decides cuánto pesa cada cosa.</span>
          </button>
        </div>

        {profile === 'custom' && (
          <div className="weights">
            {CRITERIA.filter(usable).map((c) => (
              <label key={c.key} className="weight-row">
                <span className="small">
                  {c.label} <span className="muted">({c.better === 'high' ? '↑ más es mejor' : '↓ menos es mejor'})</span>
                </span>
                <input type="range" min={0} max={50} step={5} value={custom[c.key] ?? 0}
                  onChange={(e) => setCustom({ ...custom, [c.key]: Number(e.target.value) })} />
                <span className="small num">{custom[c.key] ?? 0}</span>
              </label>
            ))}
          </div>
        )}

        <div className="inline-edit">
          <input type="search" placeholder="Buscar por nombre…" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Buscar" />
          <label className="small">
            <input type="checkbox" checked={hideWeak} onChange={(e) => setHideWeak(e.target.checked)} /> Ocultar las que tienen pocos datos
          </label>
          <span className="muted small">{ranked.length} en el ranking · {picked.length}/4 para comparar</span>
        </div>
        {tab === 'all' && (
          <p className="muted small">
            En «Todo» solo cuentan las cifras que tienen todas las inversiones (rentabilidad, riesgo y caídas), para comparar
            acciones y fondos con la misma vara.
          </p>
        )}

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th className="num">#</th>
                <th>Inversión</th>
                <th className="num">Nota</th>
                {cols.map((c) => (
                  <th key={c.key} className="num">
                    {c.label}
                    <Help title={c.label} text={c.plain} direction={c.better} metric={c.key} />
                  </th>
                ))}
                <th>Comparar</th>
              </tr>
            </thead>
            <tbody>
              {visible.map(({ a, s, rank }) => (
                <tr key={a.id} className={picked.includes(a.id) ? 'selected' : ''} onClick={() => onOpen(a.kind, a.id)}>
                  <td className="num muted">{rank}</td>
                  <td>
                    <span className="company-name">{a.name}</span>{' '}
                    <span className={`kind-badge ${a.kind}`}>{KIND_LABEL[a.kind]}</span>
                    <span className="muted small"> {a.group}</span>
                  </td>
                  <td className="num">
                    <span className="score-bar"><i style={{ width: `${s!.score}%` }} /></span> {Math.round(s!.score)}
                  </td>
                  {cols.map((c) => (
                    <td key={c.key} className="num">{formatStat(c, a.stats[c.key])}</td>
                  ))}
                  <td onClick={(e) => e.stopPropagation()}>
                    <input type="checkbox" checked={picked.includes(a.id)} disabled={!picked.includes(a.id) && picked.length >= 4}
                      onChange={() => toggle(a.id)} aria-label={`Comparar ${a.name}`} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!q && ranked.length > SHOW && <p className="muted small">Se muestran las {SHOW} primeras. Usa el buscador para encontrar otras.</p>}
        <p className="muted small">
          Es un orden según el pasado y tus prioridades, no una recomendación: en el Laboratorio verás que lo que mejor ha ido
          no siempre sigue yendo bien.
        </p>
      </section>

      {pickedAssets.length >= 1 && (
        <Comparator assets={pickedAssets} onRemove={(id) => setPicked(picked.filter((x) => x !== id))} />
      )}
    </div>
  )
}

/** Comparador: las cifras una al lado de otra, la mejor en cada una y para quién es mejor cada inversión. */
function Comparator({ assets, onRemove }: { assets: Asset[]; onRemove: (id: number) => void }) {
  const [years, setYears] = useState(3)
  const [history, setHistory] = useState<Record<string, { time: string; value: number }[]> | null>(null)
  const ids = assets.map((a) => a.id).join(',')

  useEffect(() => {
    rankingsApi.history(assets.map((a) => a.id), years).then(setHistory).catch(() => setHistory(null))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ids, years])

  const rows = CRITERIA.filter((c) => assets.filter((a) => a.stats[c.key] !== null && a.stats[c.key] !== undefined).length >= 1)
  const best = (c: Criterion) => {
    const vals = assets
      .map((a) => ({ a, v: a.stats[c.key] }))
      .filter((x): x is { a: Asset; v: number } => x.v !== null && x.v !== undefined && !(c.key === 'pe' && x.v <= 0))
    if (vals.length < 2) return null
    vals.sort((x, y) => (c.better === 'high' ? y.v - x.v : x.v - y.v))
    return vals[0].v === vals[1].v ? null : vals[0].a
  }

  // «Si buscas…»: la ganadora de cada perfil y de cada criterio.
  const verdicts = PROFILES.filter((p) => !p.kinds || assets.every((a) => p.kinds!.includes(a.kind))).map((p) => {
    const s = score(assets, p.weights)
    const top = [...s.entries()].sort((x, y) => y[1].score - x[1].score)[0]
    return { profile: p, winner: assets.find((a) => a.id === top?.[0]) }
  })

  const series: LineData[] = assets.map((a, i) => ({
    name: a.name,
    color: COLORS[i],
    data: history?.[String(a.id)] ?? [],
  }))

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Comparador <Help topic="comparator" /></h2>
          <p className="muted small">Marca hasta 4 inversiones en el ranking. En verde, la mejor en cada cifra.</p>
        </div>
      </div>

      {assets.length >= 2 && (
        <div className="verdicts">
          {verdicts.map(({ profile, winner }) =>
            winner ? (
              <div key={profile.id} className="verdict">
                <span className="muted small">Si buscas {profile.name.toLowerCase()}</span>
                <b>{winner.name}</b>
              </div>
            ) : null,
          )}
        </div>
      )}

      <div className="table-wrap">
        <table className="compare-table">
          <thead>
            <tr>
              <th />
              {assets.map((a) => (
                <th key={a.id} className="num">
                  {a.name} <span className={`kind-badge ${a.kind}`}>{KIND_LABEL[a.kind]}</span>{' '}
                  <button className="link small muted" onClick={() => onRemove(a.id)} aria-label={`Quitar ${a.name}`}>✕</button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => {
              const b = best(c)
              return (
                <tr key={c.key} className="static">
                  <td>
                    {c.label}
                    <Help title={c.label} text={c.plain} direction={c.better} metric={c.key} />
                    <span className="muted small"> {c.better === 'high' ? '↑' : '↓'}</span>
                  </td>
                  {assets.map((a) => (
                    <td key={a.id} className={`num ${b?.id === a.id ? 'best' : ''}`}>
                      {formatStat(c, a.stats[c.key])}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {assets.length >= 2 && (
        <ul className="small compare-why">
          {rows.map((c) => {
            const b = best(c)
            return b ? (
              <li key={c.key}>
                Si quieres <b>{c.goal}</b> ({c.label.toLowerCase()}): <b>{b.name}</b>, con {formatStat(c, b.stats[c.key])}.
              </li>
            ) : null
          })}
        </ul>
      )}

      <div className="card-head">
        <h3>Si hubieras invertido 100 € hace {years} años</h3>
        <div className="segmented">
          {[1, 3, 5].map((y) => (
            <button key={y} className={y === years ? 'active' : ''} onClick={() => setYears(y)}>{y} años</button>
          ))}
        </div>
      </div>
      {history ? <LineChart series={series} height={280} /> : <p className="muted small">Cargando…</p>}
      <p className="muted small">Con los dividendos reinvertidos cuando la fuente los da (precio ajustado).</p>
    </section>
  )
}
