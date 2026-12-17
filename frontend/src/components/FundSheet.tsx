import { useEffect, useState } from 'react'
import type { FundRow } from '../fundsApi'
import { realCost } from '../fundCost'
import { SECTOR_LABEL } from '../fundsApi'
import { Help } from './Help'

type Valuation = {
  date: string
  pe: number | null
  dividend_yield: number | null
  source: string
  ref_pe: number | null
  verdict: 'barato' | 'normal' | 'caro' | 'muy caro' | null
  sentence: string | null
  earnings_yield: number | null
  bond_yield: number | null
  premium_sentence?: string
  history_median?: number
  history_years?: number
}
type Sheet = FundRow & {
  focus: string | null
  fits: string | null
  asset_kind: 'equity' | 'bond' | 'cash' | 'gold' | null
  share_class: { distributes: boolean | null; hedged: boolean }
  valuation: Valuation | null
  top_holdings: { symbol: string; name: string; weight: number }[] | null
  sectors: Record<string, number> | null
  asset_classes: Record<string, number> | null
  notes: { tone: 'good' | 'warn' | 'neutral'; text: string }[]
  official_name: string | null
  identity_note: string | null
}

const pct = (v: number | null | undefined, d = 1) =>
  v === null || v === undefined ? '—' : `${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: d, minimumFractionDigits: d })} %`
const num = (v: number | null | undefined, d = 1) => (v === null || v === undefined ? '—' : v.toLocaleString('es-ES', { maximumFractionDigits: d, minimumFractionDigits: d }))
const VERDICT = { barato: 'Barato', normal: 'Precio normal', caro: 'Caro', 'muy caro': 'Muy caro' } as const

export function ValuationBadge({ verdict }: { verdict: Valuation['verdict'] | undefined }) {
  if (!verdict) return <span className="muted small">—</span>
  return <span className={`val-badge ${verdict.replace(' ', '-')}`}>{VERDICT[verdict]}</span>
}

/** Panel lateral con todo lo de un fondo: en qué invierte, si está caro, coste y composición. */
export function FundSheet({ id, all, onClose, onOpenFull }: { id: number; all: FundRow[]; onClose: () => void; onOpenFull: (id: number) => void }) {
  const [s, setS] = useState<Sheet | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch(`/api/funds/${id}/sheet`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
      .then(setS)
      .catch((e) => setError((e as Error).message))
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [id, onClose])

  const v = s?.valuation
  const sectors = s?.sectors ? Object.entries(s.sectors).filter(([, w]) => w > 0.005).sort((a, b) => b[1] - a[1]) : []
  const maxSector = Math.max(0.01, ...sectors.map(([, w]) => w))

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <aside className="sheet" role="dialog" aria-label="Ficha del fondo" onClick={(e) => e.stopPropagation()}>
        <button className="sheet-close link" onClick={onClose} aria-label="Cerrar">
          ✕
        </button>
        {error && <p className="banner bad">{error}</p>}
        {!s ? (
          !error && <p className="muted">Cargando…</p>
        ) : (
          <>
            <p className="muted small">{s.category_label}</p>
            <h2>{s.name}</h2>
            <p className="small muted">
              {s.isin} · {s.index_name} · <span className={`badge ${s.is_etf ? 'badge-etf' : ''}`}>{s.is_etf ? 'ETF' : 'Fondo · traspasable'}</span>
            </p>

            {s.identity === 'dudoso' && <p className="banner warn small">⚠ {s.identity_note}</p>}
            {s.identity === 'ok' && s.official_name && (
              <p className="small muted" title="Comprobado con OpenFIGI (Bloomberg): el ISIN corresponde a este fondo">
                ✓ Comprobado: {s.official_name}
              </p>
            )}
            <h3>En qué invierte</h3>
            <p>{s.focus ?? 'Sin descripción.'}</p>
            {s.fits && <p className="small muted">💡 {s.fits}</p>}

            <div className="sheet-kpis">
              <div>
                <span className="small muted">Te cuesta al año</span>
                <b>{pct(realCost(s, all), 2)}</b>
              </div>
              <div>
                <span className="small muted">Comisión (TER)</span>
                <b>{s.expense_ratio !== null ? `${num(s.expense_ratio, 2)} %` : '—'}</b>
              </div>
              <div>
                <span className="small muted">Rentabilidad 5 años</span>
                <b>{pct(s.metrics.return_5y)}/año</b>
              </div>
              <div>
                <span className="small muted">Peor caída</span>
                <b className="bad">{pct(s.metrics.max_drawdown, 0)}</b>
              </div>
            </div>

            {s.asset_kind === 'equity' && (
              <>
                <h3>
                  ¿Está barato o caro? <Help topic="fund_valuation" />
                </h3>
                {v ? (
                  <>
                    <p>
                      <ValuationBadge verdict={v.verdict} /> {v.sentence}
                    </p>
                    <div className="sheet-kpis">
                      <div>
                        <span className="small muted">PER</span>
                        <b>{num(v.pe)}</b>
                        <span className="small muted">normal: ~{num(v.ref_pe, 0)}</span>
                      </div>
                      <div>
                        <span className="small muted">Rentabilidad de los beneficios</span>
                        <b>{pct(v.earnings_yield)}</b>
                        <span className="small muted">bono a 10 años: {pct(v.bond_yield)}</span>
                      </div>
                      <div>
                        <span className="small muted">Dividendo de sus empresas</span>
                        <b>{pct(v.dividend_yield)}</b>
                      </div>
                    </div>
                    {v.premium_sentence && <p className="small">{v.premium_sentence}</p>}
                    {v.history_median && (
                      <p className="small">
                        En los últimos {num(v.history_years, 1)} años su PER mediano ha sido {num(v.history_median)}.
                      </p>
                    )}
                    <p className="muted small">
                      Valoración del índice que copia (la misma para todos los fondos de ese índice), del {new Date(v.date).toLocaleDateString('es-ES')}.
                      Sirve para esperar más o menos rentabilidad a 10 años; no dice qué hará el año que viene.
                    </p>
                  </>
                ) : (
                  <p className="muted small">Aún no hay datos de valoración para esta categoría.</p>
                )}
              </>
            )}
            {s.asset_kind === 'bond' && v?.dividend_yield != null && (
              <>
                <h3>¿Cuánto rinde?</h3>
                <p>Sus bonos reparten ahora alrededor de un {pct(v.dividend_yield)} al año.</p>
              </>
            )}

            <h3>A tener en cuenta</h3>
            <ul className="sheet-notes">
              {s.notes.map((n) => (
                <li key={n.text} className={n.tone}>
                  {n.text}
                </li>
              ))}
            </ul>

            {s.top_holdings && s.top_holdings.length > 0 && (
              <>
                <h3>Sus 10 mayores posiciones</h3>
                <ol className="sheet-holdings small">
                  {s.top_holdings.map((h) => (
                    <li key={h.symbol + h.name}>
                      <span>{h.name}</span>
                      <span className="num">{pct(h.weight)}</span>
                    </li>
                  ))}
                </ol>
              </>
            )}
            {sectors.length > 0 && (
              <>
                <h3>Sectores</h3>
                <ul className="xray-bars">
                  {sectors.map(([k, w]) => (
                    <li key={k}>
                      <span className="small">{SECTOR_LABEL[k] ?? k}</span>
                      <span className="xray-bar">
                        <span style={{ width: `${(w / maxSector) * 100}%` }} />
                      </span>
                      <span className="small num">{pct(w, 0)}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
            <h3>Comprobar en fuentes oficiales</h3>
            <p className="small">
              <a href={`https://www.google.com/search?q=${encodeURIComponent(`${s.isin} KID documento datos fundamentales`)}`} target="_blank" rel="noreferrer">
                Buscar su folleto oficial (KID) →
              </a>
              {s.is_etf && s.isin && (
                <>
                  {' · '}
                  <a href={`https://www.justetf.com/es/etf-profile.html?isin=${s.isin}`} target="_blank" rel="noreferrer">
                    Ver en justETF →
                  </a>
                </>
              )}
            </p>
            <p className="muted small">
              La comisión de la tabla sale de {s.expense_ratio_source ?? 'ninguna fuente'}. Si no coincide con el folleto, cámbiala en la ficha completa.
            </p>
            <button className="button-link" onClick={() => onOpenFull(s.id)}>
              Ver la ficha completa (gráfico, años, comisión) →
            </button>
          </>
        )}
      </aside>
    </div>
  )
}
