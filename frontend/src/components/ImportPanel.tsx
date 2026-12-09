import { useState } from 'react'
import { api, TX_LABEL, type ImportPreview, type ImportPreviewRow, type Portfolio } from '../api'
import { formatDate, formatPrice } from '../format'

const STATUS: Record<ImportPreviewRow['status'], { label: string; className: string }> = {
  new: { label: 'Nueva', className: 'good' },
  new_instrument: { label: 'Valor nuevo', className: 'good' },
  duplicate: { label: 'Ya está', className: 'muted' },
  skip: { label: 'No se importa', className: 'bad' },
}
const importable = (r: ImportPreviewRow) => r.status === 'new' || r.status === 'new_instrument'

/** Importa el extracto del bróker: subir el archivo, revisar la vista previa y confirmar. */
export function ImportPanel({ portfolio, onImported }: { portfolio: Portfolio; onImported: () => void }) {
  const [open, setOpen] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<ImportPreview | null>(null)
  const [mapping, setMapping] = useState<Record<string, number[]>>({})
  const [editMapping, setEditMapping] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)

  if (!open) {
    return (
      <p className="small">
        <button className="link" onClick={() => setOpen(true)}>⇪ Importar el extracto del bróker (Excel o CSV)</button>
      </p>
    )
  }

  async function load(f: File, chosen?: Record<string, number[]>) {
    setBusy(true)
    setMessage(null)
    try {
      const p = await api.importPreview(portfolio.id, f, chosen)
      setPreview(p)
      setMapping(p.mapping)
      setEditMapping(p.missing.length > 0)
      setSelected(new Set(p.rows.filter(importable).map((r) => r.row)))
    } catch (e) {
      setPreview(null)
      setMessage({ ok: false, text: (e as Error).message })
    } finally {
      setBusy(false)
    }
  }

  async function save() {
    if (!preview) return
    const rows = preview.rows
      .filter((r) => selected.has(r.row))
      .map((r) => ({
        date: r.date,
        type: r.type,
        instrument_id: r.instrument_id,
        isin: r.isin,
        quantity: r.quantity,
        price: r.price,
        fees: r.fees,
        withholding: r.withholding,
        pair: r.pair,
      }))
    setBusy(true)
    try {
      const res = await api.importRows(portfolio.id, rows)
      const extra = res.new_instruments.length ? ` Valores nuevos: ${res.new_instruments.join(', ')}.` : ''
      setMessage({ ok: true, text: `Importadas ${res.created} operaciones.${extra}` })
      setPreview(null)
      setFile(null)
      onImported()
    } catch (e) {
      setMessage({ ok: false, text: (e as Error).message })
    } finally {
      setBusy(false)
    }
  }

  const toggle = (row: number) =>
    setSelected((s) => {
      const next = new Set(s)
      if (next.has(row)) next.delete(row)
      else next.add(row)
      return next
    })

  const count = preview?.rows.filter((r) => selected.has(r.row)).length ?? 0

  return (
    <div className="import-panel">
      <div className="card-head">
        <h3>Importar extracto</h3>
        <button className="link" onClick={() => setOpen(false)}>Cerrar</button>
      </div>
      <p className="muted small">
        En MyInvestor las operaciones se descargan desde Inversis (inversis.com/cbmyinvestor → Inversiones →
        Fondos, Acciones o ETF → Operaciones y consultas → Consulta de operaciones → Descargar). Sube el archivo
        tal cual, sin abrirlo antes. Nada se guarda hasta que pulses «Importar».
      </p>
      <input
        type="file"
        accept=".xls,.xlsx,.csv,.txt,.html"
        onChange={(e) => {
          const f = e.target.files?.[0] ?? null
          setFile(f)
          if (f) load(f)
        }}
      />
      {busy && <p className="muted small">Leyendo…</p>}
      {message && <p className={`small ${message.ok ? 'good' : 'bad'}`}>{message.text}</p>}

      {preview && file && (
        <>
          {editMapping ? (
            <MappingEditor
              preview={preview}
              mapping={mapping}
              onChange={setMapping}
              onApply={() => load(file, mapping)}
            />
          ) : (
            <p className="small muted">
              Columnas reconocidas:{' '}
              {Object.entries(preview.mapping)
                .map(([f, cols]) => `${preview.field_labels[f]} = «${cols.map((c) => preview.columns[c]).join(' + ')}»`)
                .join(' · ')}{' '}
              <button className="link" onClick={() => setEditMapping(true)}>Cambiar</button>
            </p>
          )}

          {preview.rows.length > 0 && (
            <>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th />
                      <th>Fila</th>
                      <th>Fecha</th>
                      <th>Tipo</th>
                      <th>Valor</th>
                      <th className="num">Participaciones</th>
                      <th className="num">Precio</th>
                      <th className="num">Comisión</th>
                      <th>Estado</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.rows.map((r) => (
                      <tr key={r.row} className="static">
                        <td>
                          <input
                            type="checkbox"
                            checked={selected.has(r.row)}
                            disabled={!importable(r)}
                            onChange={() => toggle(r.row)}
                            aria-label={`Importar la fila ${r.row}`}
                          />
                        </td>
                        <td className="muted small">{r.row}</td>
                        <td>{formatDate(r.date)}</td>
                        <td>
                          {r.type ? TX_LABEL[r.type] : '—'}
                          {r.pair && <span className="muted small"> · traspaso {r.pair}</span>}
                        </td>
                        <td>
                          {r.instrument_name ?? r.name}
                          <div className="muted small">{r.isin}</div>
                        </td>
                        <td className="num">{r.quantity?.toLocaleString('es-ES', { maximumFractionDigits: 6 }) ?? '—'}</td>
                        <td className="num">{r.price !== null ? formatPrice(r.price, r.currency ?? 'EUR') : '—'}</td>
                        <td className="num">{r.fees ? formatPrice(r.fees) : ''}</td>
                        <td className="small">
                          <span className={STATUS[r.status].className}>{STATUS[r.status].label}</span>
                          {r.message && <div className="muted">{r.message}</div>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="tx-submit">
                <span className="muted small">
                  {count} de {preview.rows.length} filas seleccionadas
                </span>
                <button onClick={save} disabled={!count || busy}>Importar {count} operaciones</button>
              </div>
            </>
          )}
          {!preview.rows.length && !preview.missing.length && <p className="muted">No hay operaciones en el archivo.</p>}
        </>
      )}
    </div>
  )
}

function MappingEditor({
  preview,
  mapping,
  onChange,
  onApply,
}: {
  preview: ImportPreview
  mapping: Record<string, number[]>
  onChange: (m: Record<string, number[]>) => void
  onApply: () => void
}) {
  return (
    <div>
      <p className="small">
        {preview.missing.length
          ? 'No he reconocido todas las columnas. Indica cuál es cada una (como mínimo fecha, tipo y participaciones o importe):'
          : 'Elige qué columna corresponde a cada dato:'}
      </p>
      <div className="sim-grid">
        {Object.entries(preview.field_labels).map(([field, label]) => (
          <label key={field}>
            {label}
            <select
              value={mapping[field]?.[0] ?? ''}
              onChange={(e) => {
                const next = { ...mapping }
                if (e.target.value === '') delete next[field]
                else next[field] = [Number(e.target.value)]
                onChange(next)
              }}
            >
              <option value="">(ninguna)</option>
              {preview.columns.map((c, i) => (
                <option key={i} value={i}>{c || `Columna ${i + 1}`}</option>
              ))}
            </select>
          </label>
        ))}
      </div>
      <button onClick={onApply}>Volver a leer con estas columnas</button>
    </div>
  )
}
