import { useEffect, useState, type ReactNode } from 'react'
import { LineChart } from '../components/LineChart'
import { formatDate } from '../format'
import {
  labApi,
  type DrawdownResult,
  type HoldingResult,
  type LabIndex,
  type LumpResult,
  type MomentumResult,
  type FairValueResult,
  type ThesisLabResult,
  type MoatLabResult,
  type ScoresResult,
  type SeasonalityResult,
} from '../labApi'
import { Help } from '../components/Help'

const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined
    ? '—'
    : new Intl.NumberFormat('es-ES', { style: 'percent', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v)
const num = (v: number | null | undefined, digits = 2) =>
  v === null || v === undefined ? '—' : v.toLocaleString('es-ES', { maximumFractionDigits: digits, minimumFractionDigits: digits })
const sign = (v: number | null | undefined) => (v === null || v === undefined ? '' : v >= 0 ? 'good' : 'bad')
const year = (d: string | null | undefined) => (d ? d.slice(0, 4) : '—')

/** Traduce un p-valor a lenguaje normal. */
function chanceVerdict(p: number | null | undefined): { text: string; cls: string } {
  if (p === null || p === undefined) return { text: 'sin datos suficientes', cls: 'muted' }
  if (p < 0.05) return { text: `difícilmente es casualidad (solo el ${pct(p, 0)} de selecciones al azar lo igualan)`, cls: 'good' }
  if (p < 0.2) return { text: `podría ser casualidad (el ${pct(p, 0)} de selecciones al azar lo igualan)`, cls: 'warn' }
  return { text: `no se distingue de la casualidad (el ${pct(p, 0)} de selecciones al azar lo igualan)`, cls: 'bad' }
}

function tVerdict(t: number | null | undefined): { text: string; cls: string } {
  if (t === null || t === undefined) return { text: 'sin datos suficientes', cls: 'muted' }
  const a = Math.abs(t)
  if (a >= 3) return { text: `muy significativo (t = ${num(t)})`, cls: 'good' }
  if (a >= 2) return { text: `significativo (t = ${num(t)}), aunque podría ser casualidad`, cls: 'warn' }
  return { text: `no significativo (t = ${num(t)}): compatible con la casualidad`, cls: 'bad' }
}

export function Lab() {
  const [indices, setIndices] = useState<LabIndex[]>([])
  const [indexId, setIndexId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    labApi
      .indices()
      .then((list) => {
        setIndices(list)
        setIndexId(list[0]?.id ?? null)
      })
      .catch((e: Error) => setError(e.message))
  }, [])

  const index = indices.find((i) => i.id === indexId)

  return (
    <div className="stack">
      <section className="card">
        <h2>Laboratorio <Help topic="lab" /></h2>
        <p className="small">
          Aquí se comprueban ideas con datos del pasado. <b>El pasado no garantiza el futuro</b>, pero
          sirve para saber qué ha funcionado, cuánto, con qué frecuencia y, sobre todo, <b>si podría
          haber sido casualidad</b>. Cada resultado dice cuántos casos hay detrás: con pocos casos,
          cualquier conclusión es débil.
        </p>
        {error && <p className="banner bad">{error}</p>}
        <div className="filters">
          <label className="small muted">
            Índice para los experimentos 1 a 4:{' '}
            <select value={indexId ?? ''} onChange={(e) => setIndexId(Number(e.target.value))}>
              {indices.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.name} · {i.years} años
                </option>
              ))}
            </select>
          </label>
        </div>
        {index && (
          <p className="muted small">
            {index.name}: del {formatDate(index.first)} al {formatDate(index.last)}, en {index.currency},{' '}
            {index.with_dividends ? 'con dividendos reinvertidos' : 'sin dividendos (la rentabilidad real fue mayor)'}.{' '}
            {index.note}
          </p>
        )}
      </section>

      {indexId !== null && (
        <>
          <DrawdownExperiment key={`dd-${indexId}`} indexId={indexId} />
          <HoldingExperiment key={`h-${indexId}`} indexId={indexId} />
          <LumpExperiment key={`l-${indexId}`} indexId={indexId} />
          <SeasonalityExperiment key={`s-${indexId}`} indexId={indexId} />
        </>
      )}
      <MomentumExperiment />
      <ScoresExperiment />
      <FairValueExperiment />
      <ThesisExperiment />
      <MoatExperiment />
    </div>
  )
}

function Experiment({ n, title, question, children }: { n: number; title: string; question: string; children: ReactNode }) {
  return (
    <section className="card experiment">
      <div className="exp-head">
        <span className="exp-n">{n}</span>
        <div>
          <h2>{title}</h2>
          <p className="muted small">{question}</p>
        </div>
      </div>
      {children}
    </section>
  )
}

function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  // El resultado se guarda con los parámetros que lo pidieron; si han cambiado, está cargando.
  const key = JSON.stringify(deps)
  const [loaded, setLoaded] = useState<{ key: string; data: T } | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    load()
      .then((data) => setLoaded({ key, data }))
      .catch((e: Error) => setError(e.message))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  return { data: loaded?.key === key ? loaded.data : null, error }
}

function DrawdownExperiment({ indexId }: { indexId: number }) {
  const [threshold, setThreshold] = useState(-0.2)
  const { data, error } = useLoad<DrawdownResult>(() => labApi.drawdown(indexId, threshold), [indexId, threshold])
  return (
    <Experiment n={1} title="Después de una caída" question="Cuando la bolsa ha caído mucho desde su máximo, ¿qué pasó después? ¿Es buen momento para comprar?">
      <div className="filters">
        <label className="small">
          Caída desde máximos:{' '}
          <select value={threshold} onChange={(e) => setThreshold(Number(e.target.value))}>
            {[-0.1, -0.15, -0.2, -0.3, -0.4, -0.5].map((t) => (
              <option key={t} value={t}>{pct(t, 0)}</option>
            ))}
          </select>
        </label>
      </div>
      {error && <p className="bad small">{error}</p>}
      {!data ? <p className="muted">Calculando…</p> : (
        <>
          <p className="small">
            Ha pasado <b>{data.episodes.length} veces</b>. Rentabilidad <b>anual</b> desde el día en que se
            alcanzó esa caída, frente a invertir un mes cualquiera:
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Plazo</th>
                  <th className="num">Tras la caída (mediana)</th>
                  <th className="num">Veces en positivo</th>
                  <th className="num">Un mes cualquiera (mediana)</th>
                  <th className="num">Veces en positivo</th>
                  <th>¿Casualidad?</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.horizons).map(([h, r]) => {
                  const v = chanceVerdict(r.p_value)
                  return (
                    <tr key={h} className="static">
                      <td>{h} {h === '1' ? 'año' : 'años'}</td>
                      <td className={`num ${sign(r.after_drop.median)}`}>{pct(r.after_drop.median)} <span className="muted small">(n={r.after_drop.n})</span></td>
                      <td className="num">{pct(r.after_drop.pct_positive, 0)}</td>
                      <td className={`num ${sign(r.any_day.median)}`}>{pct(r.any_day.median)}</td>
                      <td className="num">{pct(r.any_day.pct_positive, 0)}</td>
                      <td className={`small ${v.cls}`}>{v.text}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <details>
            <summary className="small">Ver cada episodio: cuánto siguió cayendo y cuánto tardó en recuperarse</summary>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Cruzó el umbral</th>
                    <th className="num">Siguió cayendo</th>
                    <th>Fondo</th>
                    <th>Recuperó el máximo</th>
                    <th className="num">Años desde el máximo</th>
                    {Object.keys(data.horizons).map((h) => <th key={h} className="num">{h} a.</th>)}
                  </tr>
                </thead>
                <tbody>
                  {data.episodes.map((e) => (
                    <tr key={e.date} className="static">
                      <td>{formatDate(e.date)}</td>
                      <td className="num bad">{pct(e.further_fall, 0)}</td>
                      <td>{formatDate(e.bottom_date)}</td>
                      <td>{e.recovered ? formatDate(e.recovered) : <span className="warn">aún no</span>}</td>
                      <td className="num">{e.days_to_recover !== null ? num(e.days_to_recover / 365.25, 1) : '—'}</td>
                      {Object.keys(data.horizons).map((h) => (
                        <td key={h} className={`num ${sign(e.forward[h])}`}>{pct(e.forward[h], 0)}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          <p className="muted small">
            "Siguió cayendo" es lo que aún bajó desde ese día hasta el fondo: comprar tras una caída del
            20 % no significa comprar en el mínimo. Con pocos episodios (cada crisis cuenta una sola vez),
            cualquier conclusión es débil.
          </p>
        </>
      )}
    </Experiment>
  )
}

function HoldingExperiment({ indexId }: { indexId: number }) {
  const { data, error } = useLoad<HoldingResult>(() => labApi.holding(indexId), [indexId])
  return (
    <Experiment n={2} title="¿Cuánto tiempo hay que aguantar?" question="Si inviertes y esperas X años, ¿qué ha pasado en todos los momentos posibles de empezar?">
      {error && <p className="bad small">{error}</p>}
      {!data ? <p className="muted">Calculando…</p> : (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Mantener</th>
                  <th className="num">Veces que ganaste</th>
                  <th className="num">Peor caso (al año)</th>
                  <th className="num">Mediana (al año)</th>
                  <th className="num">Mejor caso (al año)</th>
                  <th className="num">Casos</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data).map(([h, r]) => (
                  <tr key={h} className="static">
                    <td>{h} {h === '1' ? 'año' : 'años'}</td>
                    <td className="num"><b>{pct(r.pct_positive, 0)}</b></td>
                    <td className="num bad">{pct(r.min)} <span className="muted small">({year(r.worst_start)})</span></td>
                    <td className={`num ${sign(r.median)}`}>{pct(r.median)}</td>
                    <td className="num good">{pct(r.max)} <span className="muted small">({year(r.best_start)})</span></td>
                    <td className="num muted">{r.n}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted small">
            Cada fila prueba todos los meses posibles para empezar. Ojo: los casos de plazos largos se
            solapan mucho entre sí (empezar en enero o en febrero de un año da casi lo mismo), así que hay
            bastantes menos periodos realmente independientes de lo que parece.
          </p>
        </>
      )}
    </Experiment>
  )
}

function LumpExperiment({ indexId }: { indexId: number }) {
  const [spread, setSpread] = useState(12)
  const [horizon, setHorizon] = useState(10)
  const { data, error } = useLoad<LumpResult>(() => labApi.lumpDca(indexId, spread, horizon), [indexId, spread, horizon])
  return (
    <Experiment n={3} title="¿Todo de golpe o poco a poco?" question="Si tienes un dinero ahorrado, ¿es mejor invertirlo todo hoy o repartirlo en varios meses?">
      <div className="filters">
        <label className="small">Repartir en{' '}
          <select value={spread} onChange={(e) => setSpread(Number(e.target.value))}>
            {[3, 6, 12, 24].map((m) => <option key={m} value={m}>{m} meses</option>)}
          </select>
        </label>
        <label className="small">y mirar el resultado a los{' '}
          <select value={horizon} onChange={(e) => setHorizon(Number(e.target.value))}>
            {[5, 10, 20].map((y) => <option key={y} value={y}>{y} años</option>)}
          </select>
        </label>
      </div>
      {error && <p className="bad small">{error}</p>}
      {!data ? <p className="muted">Calculando…</p> : !data.cases ? <p className="muted">No hay historia suficiente para este plazo.</p> : (
        <>
          <p className="small">
            En <b>{data.cases}</b> momentos de inicio distintos, invertir todo de golpe acabó con más dinero
            el <b>{pct(data.lump_wins, 0)}</b> de las veces. Ventaja mediana: <b className={sign(data.advantage.median)}>{pct(data.advantage.median)}</b> más
            de dinero final. En el peor caso para "de golpe" ({data.worst_for_lump && formatDate(data.worst_for_lump.start)}) se
            habría acabado con un {pct(data.worst_for_lump ? -data.worst_for_lump.lump_advantage : null)} menos.
          </p>
          <LineChart
            height={220}
            series={[{ name: 'Ventaja de invertir de golpe (según el mes de inicio)', color: '--accent', data: data.series.map((s) => ({ time: s.start, value: s.lump_advantage * 100 })) }]}
          />
          <p className="muted small">
            Por encima de 0, ganó invertir de golpe. Como la bolsa sube más a menudo de lo que baja, el
            dinero que espera suele perderse subidas. Repartir reduce el riesgo de entrar justo antes de una
            caída (y el arrepentimiento), a cambio de ganar menos de media. Aquí el dinero que espera no
            rinde nada; en una cuenta remunerada la diferencia sería algo menor.
          </p>
        </>
      )}
    </Experiment>
  )
}

function SeasonalityExperiment({ indexId }: { indexId: number }) {
  const { data, error } = useLoad<SeasonalityResult>(() => labApi.seasonality(indexId), [indexId])
  const max = data ? Math.max(...data.months.map((m) => Math.abs(m.mean ?? 0))) : 1
  return (
    <Experiment n={4} title="¿Hay meses mejores?" question="¿La bolsa sube más en unos meses que en otros? ¿Funciona el refrán «vende en mayo y vete»?">
      {error && <p className="bad small">{error}</p>}
      {!data ? <p className="muted">Calculando…</p> : (
        <>
          <div className="month-bars">
            {data.months.map((m) => (
              <div key={m.month} className="month-bar" title={`${m.name}: media ${pct(m.mean, 2)}, positivo ${pct(m.pct_positive, 0)} de ${m.n} años, t = ${num(m.t_stat)}`}>
                <div className="mb-track">
                  <i className={(m.mean ?? 0) >= 0 ? 'up' : 'down'} style={{ height: `${(Math.abs(m.mean ?? 0) / max) * 50}%` }} />
                </div>
                <span className="small">{m.name.slice(0, 3)}</span>
                <span className={`small ${sign(m.mean)}`}>{pct(m.mean, 1)}</span>
              </div>
            ))}
          </div>
          <p className="muted small">
            Rentabilidad media de cada mes. <b>Trampa importante:</b> al mirar 12 meses a la vez, es normal
            que uno o dos parezcan "especiales" por pura casualidad. Que un mes destaque en el pasado no
            significa que vaya a repetirse.
          </p>
          <h3>«Vende en mayo y vete»</h3>
          {(() => {
            const s = data.sell_in_may
            const v = tVerdict(s.t_stat)
            return (
              <p className="small">
                De noviembre a abril la bolsa subió de media un <b>{pct(s.mean_winter)}</b>, y de mayo a
                octubre un <b>{pct(s.mean_summer)}</b>. El invierno fue mejor el {pct(s.winter_better, 0)} de
                los {s.years.length} años. Resultado: <span className={v.cls}>{v.text}</span>.
                {s.mean_summer !== null && s.mean_summer > 0 && ' Aun así, el verano también fue positivo de media: salir de la bolsa esos meses habría costado dinero.'}
              </p>
            )
          })()}
        </>
      )}
    </Experiment>
  )
}

function MomentumExperiment() {
  const [lookback, setLookback] = useState(12)
  const [cost, setCost] = useState(0.0025)
  const { data, error } = useLoad<MomentumResult>(() => labApi.momentum(lookback, cost), [lookback, cost])
  const v = tVerdict(data?.t_stat)
  return (
    <Experiment n={5} title="Momento en la bolsa española" question="¿Las acciones que más han subido siguen subiendo? Cada mes se «compra» el 20 % que más subió y se compara con el 20 % que menos.">
      <div className="filters">
        <label className="small">Mirar cuánto subieron en los últimos{' '}
          <select value={lookback} onChange={(e) => setLookback(Number(e.target.value))}>
            {[3, 6, 12].map((m) => <option key={m} value={m}>{m} meses</option>)}
          </select>
        </label>
        <label className="small">Coste de cada compra o venta{' '}
          <select value={cost} onChange={(e) => setCost(Number(e.target.value))}>
            <option value={0}>sin costes</option>
            <option value={0.001}>0,1 % (bróker barato, empresas grandes)</option>
            <option value={0.0025}>0,25 % (lo habitual)</option>
            <option value={0.005}>0,5 % (empresas pequeñas)</option>
          </select>
        </label>
      </div>
      {error && <p className="bad small">{error}</p>}
      {!data ? <p className="muted">Calculando (son muchas acciones)…</p> : (
        <>
          <div className="kpis">
            <div className="kpi"><span className="muted small">Las que más subieron{data.cost > 0 ? ' (con costes)' : ''}</span><span className={`kpi-value ${sign(data.annual_top)}`}>{pct(data.annual_top)}</span><span className="muted small">al año{data.avg_turnover !== null ? `; cambia el ${pct(data.avg_turnover, 0)} del grupo cada mes` : ''}</span></div>
            <div className="kpi"><span className="muted small">Todas</span><span className={`kpi-value ${sign(data.annual_all)}`}>{pct(data.annual_all)}</span><span className="muted small">al año</span></div>
            <div className="kpi"><span className="muted small">Las que menos subieron</span><span className={`kpi-value ${sign(data.annual_bottom)}`}>{pct(data.annual_bottom)}</span><span className="muted small">al año</span></div>
            <div className="kpi"><span className="muted small">Meses en que ganó el primer grupo</span><span className="kpi-value">{pct(data.top_beats_bottom, 0)}</span><span className="muted small">de {data.months} meses</span></div>
          </div>
          <LineChart
            series={[
              { name: 'Las que más subieron', color: '--good', data: data.curves.map((c) => ({ time: c.date, value: c.top })) },
              { name: 'Todas', color: '--muted', data: data.curves.map((c) => ({ time: c.date, value: c.all })) },
              { name: 'Las que menos subieron', color: '--bad', data: data.curves.map((c) => ({ time: c.date, value: c.bottom })) },
            ]}
          />
          <p className="small">Estadísticamente: <span className={v.cls}>{v.text}</span>. Unas {num(data.avg_stocks, 0)} acciones por mes de media.</p>
          <div className="alerts">
            <b>Por qué no hay que creérselo al pie de la letra:</b>
            <ul>
              <li><b>Sesgo de supervivencia:</b> solo están las empresas que cotizan hoy. Las que quebraron o dejaron la bolsa no aparecen, y eso hace que el pasado parezca mejor.</li>
              <li><b>Costes:</b> esta estrategia compra y vende cada mes; arriba puedes ver cuánto le quitan las comisiones. Faltan los impuestos: cada venta con ganancias tributa (19-30 %), y eso reduce aún más el resultado frente a comprar y mantener un indexado.</li>
              <li><b>Empresas pequeñas:</b> en muchas, comprar o vender al precio de cierre no es realista.</li>
              <li>El "efecto momento" sí está documentado en bolsas de todo el mundo, pero con diferencias mucho más pequeñas que las de esta prueba.</li>
            </ul>
          </div>
        </>
      )}
    </Experiment>
  )
}

const FACTOR_NAMES: Record<string, string> = {
  total: 'Puntuación total',
  value: 'Valor',
  quality: 'Calidad',
  growth: 'Crecimiento',
  solvency: 'Solvencia',
  momentum: 'Momento',
  stability: 'Estabilidad',
}

const SIZE_NAMES: Record<string, string> = {
  grandes: 'Grandes (más de 1.000 M€)',
  medianas: 'Medianas (300-1.000 M€)',
  pequeñas: 'Pequeñas (menos de 300 M€)',
}

function icVerdict(ic: number | null | undefined, periods: number, positive: number): { text: string; cls: string } {
  if (ic === null || ic === undefined || periods < 2) return { text: 'sin datos suficientes', cls: 'muted' }
  if (ic > 0.2 && positive === periods) return { text: 'muy fuerte (sospechosamente: revisa el desglose por tamaño)', cls: 'warn' }
  if (ic > 0.05 && positive === periods) return { text: 'útil y constante', cls: 'good' }
  if (ic > 0.05) return { text: 'útil de media, pero no todos los años', cls: 'warn' }
  if (ic > -0.05) return { text: 'no sirve para predecir', cls: 'bad' }
  return { text: 'funciona al revés', cls: 'bad' }
}

function ScoresExperiment() {
  const { data, error } = useLoad<ScoresResult>(() => labApi.scores(), [])
  return (
    <Experiment n={6} title="¿Sirven nuestras puntuaciones?" question="Si cada 30 de abril hubieras comprado las empresas mejor puntuadas por el Centro de análisis (con lo que se sabía ese día), ¿lo habrían hecho mejor el año siguiente?">
      {error && <p className="bad small">{error}</p>}
      {!data ? <p className="muted">Calculando (recalcula las puntuaciones de cada año)…</p> : (
        <>
          <p className="small">
            Se mide con el <b>coeficiente de información (IC)</b>: la correlación entre la puntuación y la
            rentabilidad de los 12 meses siguientes. 0 = no sirve; <b>0,05-0,10 ya se considera útil</b> en
            gestión profesional; por encima de 0,2 es sospechosamente bueno.
          </p>
          <h3>
            Rentabilidad del año siguiente según la puntuación (media de{' '}
            {data.periods.filter((p) => p.quantiles['1'] !== undefined).length} periodos)
          </h3>
          <div className="quint">
            {Object.entries(data.avg_quantile_return).map(([q, r]) => (
              <div key={q}>
                <span className="small muted">{q === '1' ? 'Peor 20 %' : q === '5' ? 'Mejor 20 %' : `Grupo ${q}`}</span>
                <b className={sign(r)}>{pct(r)}</b>
              </div>
            ))}
          </div>
          <h3>Por factor</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Factor</th>
                  <th className="num">IC medio<Help topic="ic" /></th>
                  <th className="num">Años en positivo</th>
                  <th className="num">Rango probable (90 %)</th>
                  <th>Conclusión</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.summary).map(([k, s]) => {
                  const v = icVerdict(s.mean_ic, s.periods, s.positive_periods)
                  return (
                    <tr key={k} className="static">
                      <td>{k === 'total' ? <b>{FACTOR_NAMES[k]}</b> : FACTOR_NAMES[k] ?? k}</td>
                      <td className={`num ${sign(s.mean_ic)}`}>{num(s.mean_ic, 3)}</td>
                      <td className="num">{s.positive_periods} de {s.periods}</td>
                      <td className="num muted">{s.pooled_ci90 ? `${num(s.pooled_ci90[0], 2)} a ${num(s.pooled_ci90[1], 2)}` : '—'}</td>
                      <td className={`small ${v.cls}`}>{v.text}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <h3>La prueba importante: por tamaño de empresa</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Empresas</th>
                  <th className="num">IC medio<Help topic="ic" /></th>
                  <th className="num">Peor año / mejor año</th>
                  <th className="num">Años en positivo</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data.by_size).map(([b, s]) => (
                  <tr key={b} className="static">
                    <td>{SIZE_NAMES[b] ?? b}</td>
                    <td className={`num ${sign(s.mean_ic)}`}>{num(s.mean_ic, 3)}</td>
                    <td className="num">{num(s.min_ic, 2)} / {num(s.max_ic, 2)}</td>
                    <td className="num">{s.positive_periods} de {s.periods}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="alerts">
            <b>Cómo leer esto:</b>
            <ul>
              <li>Buena parte del efecto viene de las <b>empresas pequeñas</b>: las peor puntuadas se hundieron. Las puntuaciones han servido sobre todo para <b>evitar empresas pequeñas en mal estado</b>.</li>
              <li>En las <b>grandes</b> el resultado cambia mucho de un año a otro: con tan pocos años no se puede concluir que funcionen.</li>
              <li>Solo hay <b>{data.periods.length} periodos</b> (Yahoo da unos 5 años de cuentas): es muy poca historia. Un par de años buenos para un tipo de empresa pueden crear un espejismo.</li>
              <li>Sesgo de supervivencia (solo empresas que cotizan hoy), sin costes de compra y venta, y sin las opiniones de analistas (no hay historia de ellas).</li>
            </ul>
          </div>
          <details>
            <summary className="small">Ver cada periodo</summary>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Periodo</th>
                    <th className="num">Empresas</th>
                    <th className="num">IC total</th>
                    <th className="num">Peor 20 %</th>
                    <th className="num">Mejor 20 %</th>
                  </tr>
                </thead>
                <tbody>
                  {data.periods.map((p) => (
                    <tr key={p.start} className="static">
                      <td>{formatDate(p.start)} → {formatDate(p.end)}</td>
                      <td className="num">{p.companies}</td>
                      <td className={`num ${sign(p.ic.total)}`}>{num(p.ic.total, 3)}</td>
                      <td className={`num ${sign(p.quantiles['1'])}`}>{pct(p.quantiles['1'])}</td>
                      <td className={`num ${sign(p.quantiles['5'])}`}>{pct(p.quantiles['5'])}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted small">El primer periodo no tiene puntuación total porque entonces había muy pocos años de cuentas; el último aún no ha completado sus 12 meses.</p>
          </details>
        </>
      )}
    </Experiment>
  )
}

const GROUP_NAMES: Record<string, string> = {
  infravalorada: 'Salían infravaloradas',
  'cerca de su valor justo': 'Cerca de su valor justo',
  sobrevalorada: 'Salían sobrevaloradas',
}

function FairValueExperiment() {
  const { data, error } = useLoad<FairValueResult>(() => labApi.fairValue(), [])
  const s = data?.summary
  const works = !!s && s.mean_ic !== null && s.mean_ic >= 0.03 && (s.spread ?? 0) > 0 && s.positive_periods > s.periods / 2
  return (
    <Experiment n={7} title="¿Acierta el valor justo?" question="Si cada 30 de abril hubieras mirado el valor justo de cada empresa (calculado solo con lo que se sabía ese día), ¿las que salían baratas lo hicieron mejor el año siguiente que las caras?">
      {error && <p className="bad small">{error}</p>}
      {!data || !s ? <p className="muted">Calculando (recalcula el valor justo de unas 300 empresas en cada fecha)…</p> : (
        <>
          <div className="quint">
            {Object.entries(data.groups).map(([g, v]) => (
              <div key={g}>
                <span className="small muted">{GROUP_NAMES[g] ?? g} ({v.n})</span>
                <b className={sign(v.mean)}>{pct(v.mean)}</b>
                {v.excess !== null && v.excess !== undefined && (
                  <span className="small muted">{v.excess >= 0 ? '+' : ''}{pct(v.excess)} sobre el mercado</span>
                )}
              </div>
            ))}
          </div>
          <p className="small">
            Rentabilidad media en los 12 meses siguientes. <b>Las infravaloradas batieron a la mitad del mercado el{' '}
            {pct(s.hit_rate)} de las veces</b> (a cara o cruz sería un 50 %). IC medio:{' '}
            <b className={sign(s.mean_ic)}>{num(s.mean_ic, 3)}</b> ({s.positive_periods} de {s.periods} años en positivo).
          </p>
          <p className={`banner ${works ? 'good' : 'warn'} small`}>
            {works
              ? 'Conclusión: el valor justo ha tenido algo de poder para anticipar qué empresas lo harían mejor, aunque con pocos años de historia.'
              : 'Conclusión: con estos datos, el valor justo NO ha servido para anticipar la rentabilidad del año siguiente. Úsalo para entender si una empresa está cara o barata respecto a sus números, no como una señal de compra.'}
          </p>
          <div className="alerts">
            <b>Cómo leer esto:</b>
            <ul>
              <li>Que una empresa esté barata según sus números no significa que vaya a subir pronto: el mercado puede tardar años en reconocerlo, o tener razones para pagar poco por ella.</li>
              <li>Solo hay <b>{data.periods.length} años</b> de un mismo ciclo de mercado: es muy poca historia para sacar conclusiones fuertes.</li>
              <li>Aquí el valor justo va sin el precio objetivo de los analistas (no hay su historia) y el «PER de su historia» solo con los años que ya existían.</li>
              <li>Sesgo de supervivencia (solo empresas que cotizan hoy) y sin costes de compra y venta.</li>
            </ul>
          </div>
          <details>
            <summary className="small">Ver cada periodo</summary>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Periodo</th>
                    <th className="num">Empresas</th>
                    <th className="num">Infravaloradas</th>
                    <th className="num">Cerca</th>
                    <th className="num">Sobrevaloradas</th>
                    <th className="num">IC</th>
                  </tr>
                </thead>
                <tbody>
                  {data.periods.map((p) => (
                    <tr key={p.start} className="static">
                      <td>{formatDate(p.start)} → {formatDate(p.end)}</td>
                      <td className="num">{p.companies}</td>
                      {Object.keys(GROUP_NAMES).map((g) => (
                        <td key={g} className={`num ${sign(p.groups[g]?.mean)}`}>{pct(p.groups[g]?.mean)}</td>
                      ))}
                      <td className={`num ${sign(p.ic)}`}>{num(p.ic, 3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted small">El último periodo aún no ha completado sus 12 meses.</p>
          </details>
        </>
      )}
    </Experiment>
  )
}

const VERDICT_ORDER = ['Números sólidos', 'Mixta', 'Empresa de historia', 'Señales de peligro']

function ThesisExperiment() {
  const { data, error } = useLoad<ThesisLabResult>(() => labApi.thesis(), [])
  const s = data?.summary
  const works = !!s && (s.mean_ic ?? 0) >= 0.05 && (s.spread ?? 0) > 0 && s.spread_periods > 0 && s.spread_positive >= s.spread_periods - 1
  return (
    <Experiment n={8} title="¿Sirve la Prueba de la tesis?" question="Si cada 30 de abril hubieras pasado la Prueba de la tesis a cada empresa (con lo que se sabía ese día), ¿las de «Señales de peligro» lo habrían hecho peor el año siguiente que las de «Números sólidos»?">
      {error && <p className="bad small">{error}</p>}
      {!data || !s ? <p className="muted">Calculando (pasa la prueba a unas 300 empresas en cada fecha)…</p> : (
        <>
          <div className="quint">
            {VERDICT_ORDER.map((g) => {
              const v = data.groups[g]
              return (
                <div key={g}>
                  <span className="small muted">{g} ({v?.n ?? 0})</span>
                  <b className={sign(v?.mean)}>{pct(v?.mean)}</b>
                  <span className="small muted">la típica: {pct(v?.median)}</span>
                </div>
              )
            })}
          </div>
          <p className="small">
            Rentabilidad media del año siguiente (y la de la empresa típica, la mediana). Las sólidas ganaron a las de
            peligro en <b>{s.spread_positive} de {s.spread_periods} años</b>, por <b>{pct(s.spread)}</b> de media. De las de
            «Señales de peligro», el <b>{pct(s.danger_underperform)}</b> lo hizo peor que la mitad del mercado. IC medio:{' '}
            <b className={sign(s.mean_ic)}>{num(s.mean_ic, 3)}</b>.
          </p>
          <p className={`banner ${works ? 'good' : 'warn'} small`}>
            {works
              ? 'Conclusión: sí ha servido. Las empresas con señales de peligro lo hicieron peor de forma bastante constante. Sirve sobre todo para EVITAR empresas débiles, no para encontrar la que más subirá.'
              : 'Conclusión: con estos datos no se ve una diferencia clara y constante entre veredictos.'}
          </p>
          <div className="alerts">
            <b>Cómo leer esto:</b>
            <ul>
              <li>Fíjate en «la típica»: unas pocas empresas que se disparan suben la media; la mediana dice qué le pasó a la mayoría.</li>
              <li>Solo hay <b>{data.periods.length} años</b> de un mismo ciclo de mercado: es una pista, no una ley.</li>
              <li>Aquí no entra la pregunta de los analistas (no hay su historia), así que salen más empresas «sólidas» que hoy.</li>
              <li>Sesgo de supervivencia: solo están las empresas que siguen cotizando. Las que quebraron, que seguramente tenían señales de peligro, no aparecen: el efecto real probablemente es mayor.</li>
            </ul>
          </div>
          <details>
            <summary className="small">Ver cada periodo</summary>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Periodo</th>
                    <th className="num">Empresas</th>
                    {VERDICT_ORDER.map((g) => <th key={g} className="num">{g}</th>)}
                    <th className="num">IC</th>
                  </tr>
                </thead>
                <tbody>
                  {data.periods.map((p) => (
                    <tr key={p.start} className="static">
                      <td>{formatDate(p.start)} → {formatDate(p.end)}</td>
                      <td className="num">{p.companies}</td>
                      {VERDICT_ORDER.map((g) => (
                        <td key={g} className={`num ${sign(p.groups[g]?.mean)}`}>{pct(p.groups[g]?.mean)} <span className="muted small">({p.groups[g]?.n ?? 0})</span></td>
                      ))}
                      <td className={`num ${sign(p.ic)}`}>{num(p.ic, 3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted small">El último periodo aún no ha completado sus 12 meses.</p>
          </details>
        </>
      )}
    </Experiment>
  )
}

const MOAT_ORDER = ['amplio', 'estrecho', 'ninguno']
const STAR_ORDER = ['5', '4', '3', '2', '1']

function MoatExperiment() {
  const { data, error } = useLoad<MoatLabResult>(() => labApi.moat(), [])
  const s = data?.summary
  const moatWorks = !!s && s.moat_periods > 0 && (s.moat_spread ?? 0) > 0 && s.moat_spread_positive === s.moat_periods
  const starsWork = !!s && (s.stars_ic ?? 0) >= 0.05 && s.stars_spread_positive >= s.stars_spread_periods - 1
  const cols = [...MOAT_ORDER, ...STAR_ORDER]
  const label = (g: string) => (MOAT_ORDER.includes(g) ? `Foso ${g}` : '★'.repeat(Number(g)))
  return (
    <Experiment n={9} title="¿Sirven el foso y las estrellas?" question="Si cada 30 de abril hubieras calculado el foso y las estrellas de cada empresa (con lo que se sabía ese día), ¿las de foso amplio y las de 5 estrellas lo habrían hecho mejor el año siguiente?">
      {error && <p className="bad small">{error}</p>}
      {!data || !s ? <p className="muted">Calculando (unas 300 empresas en cada fecha)…</p> : (
        <>
          <h3>Foso económico</h3>
          <div className="quint">
            {MOAT_ORDER.map((g) => {
              const v = data.groups[g]
              return (
                <div key={g}>
                  <span className="small muted">Foso {g} ({v?.n ?? 0})</span>
                  <b className={sign(v?.mean)}>{pct(v?.mean)}</b>
                  <span className="small muted">la típica: {pct(v?.median)}</span>
                </div>
              )
            })}
          </div>
          <p className="small">
            Las de foso amplio ganaron a las sin foso en <b>{s.moat_spread_positive} de {s.moat_periods} años</b>, por{' '}
            <b>{pct(s.moat_spread)}</b> de media.
          </p>
          <p className={`banner ${moatWorks ? 'good' : 'warn'} small`}>
            {moatWorks
              ? `Conclusión: prometedor. Las empresas con foso (amplio o estrecho) lo hicieron mejor que las sin foso, pero solo hay ${s.moat_periods} años con cuentas suficientes para calcularlo: es una pista, todavía no una prueba. Por eso el foso se enseña en la ficha pero no cuenta en los rankings.`
              : 'Conclusión: con estos datos no se ve que el foso ayude a elegir.'}
          </p>
          <h3>Estrellas</h3>
          <div className="quint">
            {STAR_ORDER.map((g) => {
              const v = data.groups[g]
              return (
                <div key={g}>
                  <span className="small muted">{'★'.repeat(Number(g))} ({v?.n ?? 0})</span>
                  <b className={sign(v?.mean)}>{pct(v?.mean)}</b>
                  <span className="small muted">la típica: {pct(v?.median)}</span>
                </div>
              )
            })}
          </div>
          <p className="small">
            Las de 5 estrellas ganaron a las de 1 en <b>{s.stars_spread_positive} de {s.stars_spread_periods} años</b>, por{' '}
            <b className={sign(s.stars_spread)}>{pct(s.stars_spread)}</b> de media. IC medio: <b className={sign(s.stars_ic)}>{num(s.stars_ic, 3)}</b>.
          </p>
          <p className={`banner ${starsWork ? 'good' : 'warn'} small`}>
            {starsWork
              ? 'Conclusión: sí han servido: las empresas baratas exigiendo margen lo hicieron mejor.'
              : 'Conclusión: no han servido para elegir. Es lógico: las estrellas salen del valor justo, y el valor justo tampoco acertó (experimento 7). Que una empresa esté «barata» según sus números no basta: a menudo lo está por algo. Úsalas como orientación del precio, nunca como señal de compra.'}
          </p>
          <div className="alerts">
            <b>Cómo leer esto:</b>
            <ul>
              <li>La fuente gratuita solo da 4-5 años de cuentas: en el pasado había menos años, así que aquí el foso se calcula con 3 (hoy, con 4 o más).</li>
              <li>Pocos años de un mismo ciclo de mercado y solo empresas que siguen cotizando (sesgo de supervivencia).</li>
            </ul>
          </div>
          <details>
            <summary className="small">Ver cada periodo</summary>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Periodo</th>
                    {cols.map((g) => <th key={g} className="num">{label(g)}</th>)}
                    <th className="num">IC estrellas</th>
                  </tr>
                </thead>
                <tbody>
                  {data.periods.map((p) => (
                    <tr key={p.start} className="static">
                      <td>{formatDate(p.start)} → {formatDate(p.end)}</td>
                      {cols.map((g) => (
                        <td key={g} className={`num ${sign(p.groups[g]?.mean)}`}>{p.groups[g]?.n ? <>{pct(p.groups[g]?.mean)} <span className="muted small">({p.groups[g]?.n})</span></> : '—'}</td>
                      ))}
                      <td className={`num ${sign(p.ic)}`}>{num(p.ic, 3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted small">El último periodo aún no ha completado sus 12 meses.</p>
          </details>
        </>
      )}
    </Experiment>
  )
}
