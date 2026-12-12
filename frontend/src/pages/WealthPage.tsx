import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Help } from '../components/Help'
import { LineChart } from '../components/LineChart'
import { formatMoney } from '../format'

type Kind = { label: string; debt: boolean; liquid: boolean }
type Item = { id: number; kind: string; name: string; value: number; note: string | null; updated_at: string }
type Data = {
  kinds: Record<string, Kind>
  items: Item[]
  totals: { investments: number; cash: number; other_assets: number; debts: number; assets: number; net: number }
  monthly_spending: number | null
  notes: { tone: 'good' | 'warn' | 'bad' | 'neutral'; text: string }[]
  history: { time: string; value: number }[]
}

const EMPTY = { kind: 'cuenta', name: '', value: '' }

/** Patrimonio total: inversiones (automático) + lo que apuntas tú − deudas. */
export function WealthPage({ onPortfolios }: { onPortfolios: () => void }) {
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [form, setForm] = useState(EMPTY)
  const [editing, setEditing] = useState<number | null>(null)

  const load = useCallback(() => {
    fetch('/api/wealth')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
      .then(setData)
      .catch((e) => setError((e as Error).message))
  }, [])
  useEffect(load, [load])

  async function submit(e: FormEvent) {
    e.preventDefault()
    const value = Number(String(form.value).replace(/\./g, '').replace(',', '.'))
    if (!form.name.trim() || !Number.isFinite(value) || value < 0) return setError('Pon un nombre y un importe válido')
    setError(null)
    const r = await fetch(editing ? `/api/wealth/items/${editing}` : '/api/wealth/items', {
      method: editing ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: form.kind, name: form.name.trim(), value }),
    })
    if (!r.ok) return setError('No se ha podido guardar')
    setForm(EMPTY)
    setEditing(null)
    load()
  }

  async function remove(id: number) {
    await fetch(`/api/wealth/items/${id}`, { method: 'DELETE' })
    load()
  }

  if (error && !data) return <p className="banner bad">{error}</p>
  if (!data) return <p className="muted">Cargando…</p>
  const t = data.totals
  const parts = [
    { label: 'Inversiones', value: t.investments, cls: 'accent' },
    { label: 'Liquidez', value: t.cash, cls: 'good' },
    { label: 'Otros bienes', value: t.other_assets, cls: 'warn' },
  ].filter((p) => p.value > 0)

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Tu patrimonio <Help topic="wealth" /></h2>
            <p className="muted small">Todo lo que tienes menos lo que debes. Las inversiones se suman solas; lo demás lo apuntas tú abajo.</p>
          </div>
        </div>
        <div className="kpis wealth-kpis">
          <div className="kpi">
            <span className="muted small">Patrimonio neto</span>
            <span className="kpi-value">{formatMoney(t.net)}</span>
          </div>
          <div className="kpi">
            <span className="muted small">Tienes</span>
            <span className="kpi-value">{formatMoney(t.assets)}</span>
          </div>
          <div className="kpi">
            <span className="muted small">Debes</span>
            <span className={`kpi-value ${t.debts > 0 ? 'bad' : ''}`}>{formatMoney(t.debts)}</span>
          </div>
          <div className="kpi">
            <span className="muted small">Inversiones (carteras reales)</span>
            <span className="kpi-value">{formatMoney(t.investments)}</span>
            <button className="link small" onClick={onPortfolios}>Ver carteras →</button>
          </div>
        </div>
        {t.assets > 0 && (
          <div className="wealth-bar" aria-label="Reparto de lo que tienes">
            {parts.map((p) => (
              <span key={p.label} className={p.cls} style={{ width: `${(p.value / t.assets) * 100}%` }} title={`${p.label}: ${formatMoney(p.value)}`} />
            ))}
          </div>
        )}
        {t.assets > 0 && (
          <p className="small">
            {parts.map((p, i) => (
              <span key={p.label}>
                {i > 0 && ' · '}
                <span className={`wealth-dot ${p.cls}`} /> {p.label} {Math.round((p.value / t.assets) * 100)} %
              </span>
            ))}
          </p>
        )}
        {data.notes.length > 0 && (
          <div className="macro-readings">
            {data.notes.map((n) => (
              <div key={n.text} className={`macro-reading ${n.tone}`}>
                <p className="small">{n.text}</p>
              </div>
            ))}
          </div>
        )}
        {data.history.length > 1 ? (
          <LineChart height={200} series={[{ name: 'Patrimonio neto', color: '--accent', data: data.history }]} />
        ) : (
          <p className="muted small">Aleph guarda una foto cada día: en unos días verás aquí cómo evoluciona.</p>
        )}
      </section>

      <section className="card">
        <h2>Lo que tienes y lo que debes</h2>
        <form className="wealth-form" onSubmit={submit}>
          <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })} aria-label="Tipo">
            <optgroup label="Lo que tienes">
              {Object.entries(data.kinds).filter(([, k]) => !k.debt).map(([key, k]) => (
                <option key={key} value={key}>{k.label}</option>
              ))}
            </optgroup>
            <optgroup label="Lo que debes">
              {Object.entries(data.kinds).filter(([, k]) => k.debt).map(([key, k]) => (
                <option key={key} value={key}>{k.label}</option>
              ))}
            </optgroup>
          </select>
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Nombre (p. ej. Cuenta MyInvestor)" maxLength={100} aria-label="Nombre" />
          <input value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} placeholder={data.kinds[form.kind]?.debt ? 'Lo que queda por pagar (€)' : 'Valor hoy (€)'} inputMode="decimal" aria-label="Importe" />
          <button type="submit">{editing ? 'Guardar cambios' : 'Añadir'}</button>
          {editing && (
            <button type="button" className="link small" onClick={() => { setEditing(null); setForm(EMPTY) }}>
              Cancelar
            </button>
          )}
        </form>
        {error && <p className="small bad">{error}</p>}
        {data.items.length === 0 ? (
          <p className="muted small">
            Apunta tus cuentas, tu casa o tu coche, y tus deudas (hipoteca, préstamos). Actualiza los importes cuando cambien: con
            unos pocos datos al mes basta.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Nombre</th>
                  <th>Tipo</th>
                  <th className="num">Importe</th>
                  <th>Actualizado</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {data.items.map((i) => {
                  const k = data.kinds[i.kind]
                  return (
                    <tr key={i.id} className="static">
                      <td>{i.name}</td>
                      <td className="small muted">{k?.label ?? i.kind}</td>
                      <td className={`num ${k?.debt ? 'bad' : ''}`}>{k?.debt ? '−' : ''}{formatMoney(i.value)}</td>
                      <td className="small muted">{new Date(i.updated_at).toLocaleDateString('es-ES')}</td>
                      <td>
                        <button className="link small" onClick={() => { setEditing(i.id); setForm({ kind: i.kind, name: i.name, value: String(i.value).replace('.', ',') }) }}>
                          Editar
                        </button>{' '}
                        <button className="link small" onClick={() => remove(i.id)}>Borrar</button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
        {data.monthly_spending !== null && (
          <p className="muted small">Gastas de media {formatMoney(data.monthly_spending)} al mes (según tus movimientos del banco de los últimos 6 meses).</p>
        )}
      </section>
    </div>
  )
}
