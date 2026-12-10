import { Fragment, useEffect, useMemo, useState, type FormEvent } from 'react'
import { formatDate, formatMoney, formatPrice } from '../format'
import {
  taxApi,
  type Carry,
  type SaleSimulation,
  type TaxPosition,
  type TaxReport,
  type TaxMonth,
  type TaxYear,
} from '../taxApi'
import { Help } from '../components/Help'

const eur = formatMoney
const sign = (n: number) => (n > 0.005 ? 'good' : n < -0.005 ? 'bad' : '')
const pct = (n: number) => `${(n * 100).toLocaleString('es-ES', { maximumFractionDigits: 1 })} %`
const qty = (n: number) => n.toLocaleString('es-ES', { maximumFractionDigits: 4 })
const BUCKET = { gp: 'ventas', rcm: 'dividendos' }
const THIS_YEAR = new Date().getFullYear()
const MONTHS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']

export function Tax() {
  const [report, setReport] = useState<TaxReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [year, setYear] = useState(THIS_YEAR)
  const [month, setMonth] = useState<number | null>(null) // null = el año entero
  const [months, setMonths] = useState<TaxMonth[]>([])
  // Cada clic en "Simular venta" crea un simulador nuevo con esa posición.
  const [sim, setSim] = useState<{ n: number; position: TaxPosition | null }>({ n: 0, position: null })

  const load = () => {
    taxApi
      .report()
      .then(setReport)
      .catch((e) => setError((e as Error).message))
    taxApi.months().then(setMonths).catch(() => setMonths([]))
  }
  useEffect(load, [])

  const years = useMemo(() => {
    const set = new Set([THIS_YEAR, ...(report?.years.map((y) => y.year) ?? [])])
    return [...set].sort((a, b) => b - a)
  }, [report])

  if (error) return <p className="banner bad">{error}</p>
  if (!report) return <p className="muted">Cargando…</p>

  const empty = !report.disposals.length && !report.dividends.length && !report.positions.length
  const y = report.years.find((r) => r.year === year)
  const prefix = month ? `${year}-${String(month).padStart(2, '0')}` : String(year)
  const inYear = <T extends { date: string }>(rows: T[]) => rows.filter((r) => r.date.startsWith(prefix))
  const period = month ? `${MONTHS[month - 1]} de ${year}` : String(year)
  const yearMonths = months.filter((m) => m.month.startsWith(String(year)))
  const thisMonth = month ? yearMonths.find((m) => m.month === prefix) : undefined

  return (
    <div className="stack">
      <section className="card">
        <div className="card-head">
          <div>
            <h2>Fiscalidad <Help topic="tax" /></h2>
            <p className="muted small">
              Lo que tus inversiones suman a la declaración de la renta (IRPF), con las reglas españolas:
              FIFO (se venden primero las participaciones más antiguas), traspasos entre fondos sin
              tributar, regla de los dos meses y compensación de pérdidas. Solo cuentan las carteras reales.
            </p>
          </div>
          <div className="inline-edit">
          <select value={month ?? ''} onChange={(e) => setMonth(e.target.value ? Number(e.target.value) : null)} aria-label="Mes">
            <option value="">Todo el año</option>
            {MONTHS.map((m, i) => (
              <option key={m} value={i + 1}>{m[0].toUpperCase() + m.slice(1)}</option>
            ))}
          </select>
          <a className="button-link" href={`/api/tax/report.pdf?year=${year}${month ? `&month=${month}` : ''}`} download>
            Descargar informe de {period} (PDF)
          </a>
          <div className="segmented">
            {years.map((yr) => (
              <button key={yr} className={yr === year ? 'active' : ''} onClick={() => setYear(yr)}>
                {yr}
              </button>
            ))}
          </div>
          </div>
        </div>
        {report.warnings.map((w) => (
          <p key={w} className="banner warn small">{w}</p>
        ))}
        {empty ? (
          <p className="muted">
            Aún no hay operaciones en carteras reales. Cuando registres compras, ventas o dividendos en la
            pestaña Carteras, aquí verás lo que hay que declarar.
          </p>
        ) : (
          <>
            {month !== null && <MonthSummary m={thisMonth} period={period} />}
            <YearSummary y={y} year={year} />
            {month === null && yearMonths.length > 0 && <MonthTable rows={yearMonths} onPick={setMonth} />}
          </>
        )}
        <p className="muted small">
          Es una estimación para entender y preparar la declaración, no un asesoramiento fiscal. Comprueba
          siempre los datos fiscales de Hacienda y de tu bróker en Renta Web.
        </p>
      </section>

      <PriorLosses onSaved={load} />

      {!empty && (
        <>
          <Disposals rows={inYear(report.disposals)} year={period} />
          <Dividends rows={inYear(report.dividends)} year={period} />
          {inYear(report.transfers).length > 0 && <Transfers rows={inYear(report.transfers)} />}
          <Positions
            positions={report.positions}
            onSimulate={(position) => {
              setSim((s) => ({ n: s.n + 1, position }))
              document.getElementById('simulador-venta')?.scrollIntoView({ behavior: 'smooth' })
            }}
          />
          <Simulator key={sim.n} positions={report.positions} selected={sim.position} />
        </>
      )}
    </div>
  )
}

function MonthSummary({ m, period }: { m: TaxMonth | undefined; period: string }) {
  if (!m) return <p className="muted">En {period} no hubo ventas ni dividendos.</p>
  return (
    <div className="kpis">
      <Kpi label={`Ventas en ${period}`} value={eur(m.gains)} className={sign(m.gains)} hint="Resultado declarable del mes" />
      <Kpi label="Dividendos del mes" value={eur(m.dividends)} hint={`Retenciones ${eur(m.withholding)}`} />
      <Kpi label="Impuesto del año hasta este mes" value={eur(m.ytd_tax)} hint="Estimado con lo que va de año" />
    </div>
  )
}

/** Resumen mes a mes del año: pulsa un mes para verlo. */
function MonthTable({ rows, onPick }: { rows: TaxMonth[]; onPick: (m: number) => void }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Mes</th>
            <th className="num">Ventas (declarable)</th>
            <th className="num">Dividendos</th>
            <th className="num">Retenciones</th>
            <th className="num">Impuesto del año hasta entonces</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => {
            const n = Number(m.month.slice(5))
            return (
              <tr key={m.month} onClick={() => onPick(n)}>
                <td>{MONTHS[n - 1][0].toUpperCase() + MONTHS[n - 1].slice(1)}</td>
                <td className={`num ${sign(m.gains)}`}>{eur(m.gains)}</td>
                <td className="num">{eur(m.dividends)}</td>
                <td className="num">{eur(m.withholding)}</td>
                <td className="num">{eur(m.ytd_tax)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function YearSummary({ y, year }: { y: TaxYear | undefined; year: number }) {
  if (!y) return <p className="muted">En {year} no hubo ventas ni dividendos: no hay nada de inversiones que declarar.</p>
  const result = y.to_pay
  return (
    <>
      <div className="kpis">
        <Kpi label="Ganancias y pérdidas (ventas)" value={eur(y.gains)} className={sign(y.gains)} hint="Lo declarable de las ventas" />
        <Kpi label="Dividendos" value={eur(y.dividends)} className={sign(y.dividends)} hint="Brutos menos comisiones" />
        <Kpi label="Base del ahorro" value={eur(y.base)} hint={`Tras compensar · tipo marginal ${pct(y.marginal_rate)}`} />
        <Kpi label="Cuota estimada" value={eur(y.tax)} hint="Escala del ahorro (19 % al 30 %)" />
        <Kpi
          label={result >= 0 ? 'Te queda por pagar' : 'Te devolverían'}
          value={eur(Math.abs(result))}
          className={result > 0.005 ? 'bad' : result < -0.005 ? 'good' : ''}
          hint={`Ya pagado: retenciones ${eur(y.withholding_es)} + doble imposición ${eur(y.double_taxation)}`}
        />
      </div>
      <Compensation y={y} />
    </>
  )
}

function Compensation({ y }: { y: TaxYear }) {
  const items: string[] = []
  if (y.cross_compensation > 0.005) {
    items.push(
      `Se han compensado ${eur(y.cross_compensation)} entre ventas y dividendos (como mucho el 25 % del saldo positivo).`,
    )
  }
  const list = (cs: Carry[]) => cs.map((c) => `${eur(c.amount)} de ${BUCKET[c.bucket]} de ${c.year}`).join(', ')
  if (y.carry_used.length) items.push(`Pérdidas de años anteriores usadas: ${list(y.carry_used)}.`)
  if (y.carry_out.length) items.push(`Pendiente para los próximos 4 años: ${list(y.carry_out)}.`)
  if (y.carry_expired.length) items.push(`Caducadas (más de 4 años): ${list(y.carry_expired)}.`)
  if (!items.length) return null
  return (
    <ul className="small">
      {items.map((t) => (
        <li key={t}>{t}</li>
      ))}
    </ul>
  )
}

function Disposals({ rows, year }: { rows: TaxReport['disposals']; year: string }) {
  const [openId, setOpenId] = useState<number | null>(null)
  return (
    <section className="card">
      <h2>Ventas de {year} <Help topic="sales" /></h2>
      <p className="muted small">
        Así se declaran en Renta Web: cada venta con su valor de transmisión (lo cobrado menos comisiones) y
        de adquisición (lo pagado más comisiones). Pulsa una fila para ver qué compras se vendieron.
      </p>
      {!rows.length ? (
        <p className="muted">Sin ventas este año.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Valor</th>
                <th>Apartado</th>
                <th className="num">Participaciones</th>
                <th className="num">Transmisión</th>
                <th className="num">Adquisición</th>
                <th className="num">Ganancia</th>
                <th className="num">Declarable</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((d) => (
                <Fragment key={d.id}>
                  <tr onClick={() => setOpenId(openId === d.id ? null : d.id)}>
                    <td>{formatDate(d.date)}</td>
                    <td>{d.instrument.name}<div className="muted small">{d.instrument.isin ?? d.instrument.ticker}</div></td>
                    <td className="small">{d.category}</td>
                    <td className="num">{qty(d.quantity)}</td>
                    <td className="num">{eur(d.proceeds)}</td>
                    <td className="num">{eur(d.cost)}</td>
                    <td className={`num ${sign(d.gain)}`}>{eur(d.gain)}</td>
                    <td className={`num ${sign(d.taxable)}`}>
                      {eur(d.taxable)}
                      {d.blocked_loss < -0.005 && <div className="small warn">aplazados {eur(-d.blocked_loss)} ⓘ</div>}
                      {d.released_loss < -0.005 && <div className="small muted">incluye {eur(d.released_loss)} aplazados antes</div>}
                    </td>
                  </tr>
                  {openId === d.id && (
                    <tr className="static">
                      <td colSpan={8} className="small muted">
                        {d.lots.map((l) => `${qty(l.quantity)} compradas el ${formatDate(l.acquired)} por ${eur(l.cost)}`).join(' · ')}
                        {d.blocked_loss < -0.005 &&
                          ' — Parte de la pérdida no se puede declarar este año porque compraste el mismo valor poco antes o después (regla de los dos meses; un año en fondos). Se declarará cuando vendas esas participaciones.'}
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function Dividends({ rows, year }: { rows: TaxReport['dividends']; year: string }) {
  if (!rows.length) return null
  return (
    <section className="card">
      <h2>Dividendos de {year} <Help topic="dividends" /></h2>
      <p className="muted small">
        Van a "rendimientos del capital mobiliario". La retención española se descuenta entera; la que se
        paga en otro país se recupera como "deducción por doble imposición", con un límite.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Valor</th>
              <th className="num">Bruto</th>
              <th className="num">Gastos</th>
              <th className="num">Retención</th>
              <th>Origen</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((d) => (
              <tr key={d.id} className="static">
                <td>{formatDate(d.date)}</td>
                <td>{d.instrument.name}</td>
                <td className="num">{eur(d.gross)}</td>
                <td className="num">{eur(d.fees)}</td>
                <td className="num">{eur(d.withholding)}</td>
                <td className="small">{d.spanish ? 'España' : 'Extranjero'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function Transfers({ rows }: { rows: TaxReport['transfers'] }) {
  return (
    <section className="card">
      <h2>Traspasos <Help topic="transfers" /></h2>
      <p className="muted small">
        No se declaran como venta: la ganancia queda aplazada hasta que vendas el fondo de destino, que hereda
        la fecha y el coste de las participaciones antiguas.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Fecha</th>
              <th>De</th>
              <th>A</th>
              <th className="num">Valor traspasado</th>
              <th className="num">Coste heredado</th>
              <th className="num">Ganancia aplazada</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((t, i) => (
              <tr key={i} className="static">
                <td>{formatDate(t.date)}</td>
                <td>{t.source.name}</td>
                <td>{t.target.name}</td>
                <td className="num">{eur(t.value)}</td>
                <td className="num">{eur(t.cost)}</td>
                <td className={`num ${sign(t.deferred_gain)}`}>{eur(t.deferred_gain)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function Positions({ positions, onSimulate }: { positions: TaxPosition[]; onSimulate: (p: TaxPosition) => void }) {
  if (!positions.length) return null
  const total = positions.reduce((s, p) => s + (p.gain ?? 0), 0)
  return (
    <section className="card">
      <h2>Si vendieras hoy <Help topic="if_sold" /></h2>
      <p className="muted small">
        Ganancia o pérdida "latente" según el coste fiscal (FIFO, traspasos incluidos). En total:{' '}
        <b className={sign(total)}>{eur(total)}</b>. Vender con pérdidas para compensar ganancias solo funciona
        si no vuelves a comprar ese valor en los dos meses siguientes (un año en fondos).
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Valor</th>
              <th className="num">Participaciones</th>
              <th className="num">Coste fiscal</th>
              <th className="num">Valor hoy</th>
              <th className="num">Ganancia latente</th>
              <th>Desde</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {positions.map((p) => (
              <tr key={p.instrument.id} className="static">
                <td>
                  {p.instrument.name}
                  {p.recent_buy && (p.gain ?? 0) < 0 && (
                    <div className="small warn">
                      Compraste el {formatDate(p.recent_buy)}: si vendes con pérdidas, parte quedaría aplazada
                    </div>
                  )}
                </td>
                <td className="num">{qty(p.quantity)}</td>
                <td className="num">{eur(p.cost)}</td>
                <td className="num">{p.value !== null ? eur(p.value) : '—'}</td>
                <td className={`num ${sign(p.gain ?? 0)}`}>{p.gain !== null ? eur(p.gain) : '—'}</td>
                <td className="small">{p.lots.length ? formatDate(p.lots[0].acquired) : '—'}</td>
                <td className="num">
                  <button className="link" onClick={() => onSimulate(p)}>Simular venta</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function Simulator({ positions, selected }: { positions: TaxPosition[]; selected: TaxPosition | null }) {
  // "Simular venta" en la tabla rellena el formulario con esa posición entera.
  const [instrumentId, setInstrumentId] = useState<number | ''>(selected?.instrument.id ?? '')
  const [quantity, setQuantity] = useState(selected ? String(Number(selected.quantity.toFixed(6))) : '')
  const [result, setResult] = useState<SaleSimulation | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!instrumentId) return
    try {
      setResult(await taxApi.simulate(instrumentId, Number(quantity.replace(',', '.'))))
      setError(null)
    } catch (err) {
      setError((err as Error).message)
      setResult(null)
    }
  }

  if (!positions.length) return null
  return (
    <section className="card" id="simulador-venta">
      <h2>Simulador de venta <Help topic="sale_simulator" /></h2>
      <p className="muted small">
        ¿Cuánto pagarías a Hacienda si vendieras hoy? Tiene en cuenta lo que ya has vendido este año y las
        pérdidas pendientes.
      </p>
      <form className="sim-grid" onSubmit={submit}>
        <label>
          Valor
          <select value={instrumentId} onChange={(e) => setInstrumentId(e.target.value ? Number(e.target.value) : '')} required>
            <option value="">Elige…</option>
            {positions.map((p) => (
              <option key={p.instrument.id} value={p.instrument.id}>{p.instrument.name}</option>
            ))}
          </select>
        </label>
        <label>
          Participaciones
          <input inputMode="decimal" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
        </label>
        <div className="sim-submit">
          <button type="submit">Simular</button>
        </div>
      </form>
      {error && <p className="small bad">{error}</p>}
      {result && (
        <>
          <div className="kpis">
            <Kpi label="Cobrarías" value={eur(result.proceeds)} hint={`a ${formatPrice(result.price_eur)} cada una`} />
            <Kpi label="Coste fiscal" value={eur(result.cost)} hint="FIFO: lo más antiguo primero" />
            <Kpi label="Ganancia" value={eur(result.gain)} className={sign(result.gain)} />
            <Kpi
              label={result.extra_tax >= 0 ? `Impuesto extra en ${result.year}` : `Ahorro de impuestos en ${result.year}`}
              value={eur(Math.abs(result.extra_tax))}
              className={result.extra_tax > 0.005 ? 'bad' : result.extra_tax < -0.005 ? 'good' : ''}
              hint={`Cuota del año: ${eur(result.tax_before)} → ${eur(result.tax_after)}`}
            />
          </div>
          {result.blocked && (
            <p className="banner warn small">
              Has comprado este valor hace poco: parte de la pérdida quedaría aplazada por la regla de los dos
              meses y no reduciría los impuestos de este año.
            </p>
          )}
          <p className="muted small">
            Saldrían: {result.lots.map((l) => `${qty(l.quantity)} compradas el ${formatDate(l.acquired)}`).join(' · ')}
          </p>
        </>
      )}
    </section>
  )
}

/** Pérdidas de años anteriores a la app que aún quedan por compensar. */
function PriorLosses({ onSaved }: { onSaved: () => void }) {
  const [rows, setRows] = useState<Carry[] | null>(null)
  const [editing, setEditing] = useState(false)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  useEffect(() => {
    taxApi.priorLosses().then(setRows).catch(() => setRows([]))
  }, [])
  if (rows === null) return null

  const set = (i: number, patch: Partial<Carry>) =>
    setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)))

  async function save(e: FormEvent) {
    e.preventDefault()
    try {
      const saved = await taxApi.savePriorLosses((rows ?? []).filter((r) => r.amount > 0))
      setRows(saved)
      setEditing(false)
      setMsg({ ok: true, text: 'Guardado. El resumen ya las tiene en cuenta.' })
      onSaved()
    } catch (err) {
      setMsg({ ok: false, text: (err as Error).message })
    }
  }

  return (
    <section className="card">
      <div className="card-head">
        <div>
          <h2>Pérdidas de años anteriores <Help topic="prior_losses" /></h2>
          <p className="muted small">
            Si antes de usar Aleph tuviste pérdidas que aún no has compensado, ponlas aquí: restan de tus
            ganancias durante 4 años. Están en tu última declaración de la renta, en «Saldos netos negativos
            pendientes de compensar» (o en los datos fiscales de Hacienda).
          </p>
        </div>
        {!editing && (
          <button className="secondary" onClick={() => setEditing(true)}>
            {rows.length ? 'Editar' : 'Añadir'}
          </button>
        )}
      </div>
      {msg && <p className={`small ${msg.ok ? 'good' : 'bad'}`}>{msg.text}</p>}
      {!editing ? (
        rows.length ? (
          <ul className="small">
            {rows.map((r) => (
              <li key={`${r.year}-${r.bucket}`}>
                {r.year} · {BUCKET[r.bucket as keyof typeof BUCKET]}: <b>{eur(r.amount)}</b>
                {THIS_YEAR - r.year > 4 && <span className="muted"> (ya caducada)</span>}
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted small">No tienes ninguna. Si es tu primer año invirtiendo, no hace falta poner nada.</p>
        )
      ) : (
        <form onSubmit={save} className="stack">
          {rows.map((r, i) => (
            <div key={i} className="inline-edit">
              <select value={r.year} onChange={(e) => set(i, { year: Number(e.target.value) })} aria-label="Año">
                {[1, 2, 3, 4].map((d) => (
                  <option key={d} value={THIS_YEAR - d}>{THIS_YEAR - d}</option>
                ))}
              </select>
              <select value={r.bucket} onChange={(e) => set(i, { bucket: e.target.value as Carry['bucket'] })} aria-label="Tipo">
                <option value="gp">De ventas (ganancias y pérdidas)</option>
                <option value="rcm">De dividendos e intereses</option>
              </select>
              <input
                type="number"
                min="0"
                step="0.01"
                value={r.amount || ''}
                placeholder="Importe en €"
                onChange={(e) => set(i, { amount: Number(e.target.value) })}
                aria-label="Importe"
              />
              <button type="button" className="link small muted" onClick={() => setRows(rows.filter((_, j) => j !== i))}>
                Quitar
              </button>
            </div>
          ))}
          <div className="inline-edit">
            <button type="button" className="secondary" onClick={() => setRows([...rows, { year: THIS_YEAR - 1, bucket: 'gp', amount: 0 }])}>
              + Otra pérdida
            </button>
            <button type="submit">Guardar</button>
          </div>
        </form>
      )}
    </section>
  )
}

function Kpi(props: { label: string; value: string; hint?: string; className?: string }) {
  return (
    <div className="kpi">
      <span className="muted small">{props.label}</span>
      <span className={`kpi-value ${props.className ?? ''}`}>{props.value}</span>
      {props.hint && <span className="muted small">{props.hint}</span>}
    </div>
  )
}
