import { useState, type FormEvent } from 'react'
import { fundsApi, type FundRow } from '../fundsApi'
import { Help } from './Help'
import { realCost } from '../fundCost'

const pct = (v: number | null | undefined, digits = 2) =>
  v === null || v === undefined ? '—' : `${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: digits, minimumFractionDigits: digits })} %`

function cheapest(list: FundRow[], all: FundRow[]): FundRow | undefined {
  // Sin clases cubiertas a euros, salvo que no haya otra (son otro producto: sin efecto divisa).
  const plain = list.filter((r) => !r.hedged)
  return (plain.length ? plain : list)
    .filter((r) => realCost(r, all) !== null)
    .sort((a, b) => (realCost(a, all) as number) - (realCost(b, all) as number))[0]
}

/** La opción más barata de cada categoría: el mejor fondo traspasable y el mejor ETF. */
export function FundPicks({ rows, groups, onOpen }: { rows: FundRow[]; groups: Record<string, Record<string, string>>; onOpen: (id: number) => void }) {
  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>
            La opción más barata de cada categoría <Help topic="fund_picks" />
          </h2>
          <p className="muted small">
            Si dos fondos copian el mismo índice, lo que los diferencia es lo que te cuestan. Aquí, el más barato de cada tipo.
            Los <b>fondos</b> se pueden traspasar sin pagar impuestos; los <b>ETFs</b>, no.
          </p>
        </div>
      </div>
      {Object.entries(groups).map(([group, cats]) => {
        const lines = Object.entries(cats)
          .map(([cat, label]) => {
            const list = rows.filter((r) => r.category === cat)
            return { cat, label, n: list.length, fund: cheapest(list.filter((r) => r.transferable), rows), etf: cheapest(list.filter((r) => !r.transferable), rows) }
          })
          .filter((l) => l.n > 0)
        if (!lines.length) return null
        return (
          <div key={group} className="fund-group">
            <h3>{group}</h3>
            <div className="table-wrap">
              <table className="picks">
                <thead>
                  <tr>
                    <th>Categoría</th>
                    <th>Fondo indexado (traspasable)</th>
                    <th>ETF</th>
                  </tr>
                </thead>
                <tbody>
                  {lines.map((l) => (
                    <tr key={l.cat} className="static">
                      <td>
                        {l.label} <span className="muted small">({l.n})</span>
                      </td>
                      {[l.fund, l.etf].map((r, i) => (
                        <td key={i}>
                          {r ? (
                            <>
                              <button className="link plain" onClick={() => onOpen(r.id)}>
                                {r.name}
                              </button>
                              <div className="muted small">cuesta {pct(realCost(r, rows))} al año</div>
                            </>
                          ) : (
                            <span className="muted small">—</span>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      })}
      <p className="muted small">
        «Cuesta» es lo que se queda por detrás del ETF de referencia de su índice en los últimos 3 años, más la comisión de esa
        referencia: incluye la comisión y los costes ocultos. Si no hay historia suficiente, se usa su comisión anual (TER).
      </p>
    </section>
  )
}

/** Añadir cualquier fondo o ETF con su ISIN (lo comprueba Yahoo y descarga su historia). */
export function AddFund({ groups, onAdded }: { groups: Record<string, Record<string, string>>; onAdded: (id: number) => void }) {
  const [isin, setIsin] = useState('')
  const [category, setCategory] = useState('global')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const code = isin.trim().toUpperCase()
    if (!/^[A-Z]{2}[A-Z0-9]{9}[0-9]$/.test(code)) return setMsg('Eso no parece un ISIN (12 caracteres, p. ej. IE00B4L5Y983)')
    setBusy(true)
    setMsg('Buscando y descargando su historia (unos segundos)…')
    try {
      const r = await fundsApi.add(code, category)
      setMsg(`Añadido: ${r.name}`)
      setIsin('')
      onAdded(r.id)
    } catch (err) {
      setMsg((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h2>
        ¿No está el que buscas? <Help topic="add_fund" />
      </h2>
      <p className="muted small">Escribe su ISIN (lo encuentras en la ficha del fondo en tu banco o en su folleto) y elige qué tipo de fondo es.</p>
      <form className="wealth-form" onSubmit={submit}>
        <input value={isin} onChange={(e) => setIsin(e.target.value)} placeholder="ISIN, p. ej. IE00B4L5Y983" aria-label="ISIN" maxLength={12} />
        <select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Categoría">
          {Object.entries(groups).map(([g, cats]) => (
            <optgroup key={g} label={g}>
              {Object.entries(cats).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
        <button type="submit" disabled={busy}>
          {busy ? 'Añadiendo…' : 'Añadir'}
        </button>
      </form>
      {msg && <p className="small">{msg}</p>}
    </section>
  )
}
