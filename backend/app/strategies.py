# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Estrategias en directo (como los ProPicks de InvestingPro, pero honestas).

Carteras ficticias de 10 empresas a partes iguales que cada mes «compran» las primeras de una
regla (las de mejores números en la Prueba de la tesis, las más baratas, las de más calidad…) y
se siguen desde el día en que se crearon, con precios reales. Es la prueba en tiempo real de
nuestras puntuaciones: no se puede hacer trampa, porque nadie conoce el futuro.

- Cada mes, el primer día que se revisa, se guardan las empresas elegidas y su precio.
- Lo que hace la cartera sale de los precios ajustados (dividendos incluidos) de cada empresa,
  en su moneda (sin el efecto del cambio de divisa).
- Referencia justa: «Todas», la media de todas las empresas que analiza Aleph, calculada igual.
- Sin comisiones ni impuestos: en la vida real, cambiar de empresas cada mes cuesta dinero.
"""

import re
import statistics
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Price, StrategyRebalance

SIZE = 10
START_VALUE = 10_000.0
UNIVERSES = ("es", "eu", "us")
DANGER = "Señales de peligro"
MIN_MARKET_CAP = 1e9  # solo empresas de más de 1.000 millones: las pequeñas apenas se negocian
FACTORS = ("value", "quality", "growth", "solvency", "momentum", "stability")


@dataclass(frozen=True)
class Strategy:
    key: str
    name: str
    rule: str  # la regla, en una frase
    lab: str  # qué dice el Laboratorio de esa puntuación
    pick: Callable[[list[dict]], list[dict]]


GENERIC = {"banco", "grupo", "the", "compañía", "compania", "sociedad", "international", "general"}


def company_key(name: str) -> str:
    """Para no comprar dos veces la misma empresa que cotiza en dos bolsas (ASML y ASML Holding)."""
    words = re.findall(r"[a-z0-9]+", name.lower())
    words = [w for w in words if w not in GENERIC] or words
    return words[0] if words else name


def _top(rows: list[dict], key: Callable[[dict], float | None], n: int = SIZE) -> list[dict]:
    scored = [(k, r) for r in rows if (k := key(r)) is not None]
    out, seen = [], set()
    for _, r in sorted(scored, key=lambda kr: (-kr[0], kr[1]["id"])):
        ck = company_key(r["name"])
        if ck not in seen:
            seen.add(ck)
            out.append(r)
        if len(out) == n:
            break
    return out


def _factor(name: str) -> Callable[[dict], float | None]:
    return lambda r: r["factors"].get(name)


def _balanced(r: dict) -> float | None:
    vals = [v for f in FACTORS if (v := r["factors"].get(f)) is not None]
    return statistics.fmean(vals) if len(vals) >= 4 else None


def _safe(rows: list[dict]) -> list[dict]:
    """Sin «Señales de peligro» ni salud débil."""
    return [r for r in rows if r["thesis"] != DANGER and (r["health"] or 0) >= 3]


STRATEGIES = [
    Strategy(
        "tesis", "Números sólidos",
        "Las 10 con mejor Prueba de la tesis entre las de «Números sólidos» (a igualdad, más calidad).",
        "La Prueba de la tesis es la puntuación que mejor ha salido en el Laboratorio (experimento 8).",
        lambda rows: _top([r for r in rows if r["thesis"] == "Números sólidos"],
                          lambda r: r["thesis_score"] + (r["factors"].get("quality") or 0) / 1000),
    ),
    Strategy(
        "equilibrada", "Equilibrada",
        "Las 10 con mejor media de todos los factores (valor, calidad, crecimiento, solvencia, momento y estabilidad), sin señales de peligro.",
        "Combina todo: ningún factor por sí solo ha sido constante en el Laboratorio (experimento 6).",
        lambda rows: _top(_safe(rows), _balanced),
    ),
    Strategy(
        "foso", "Calidad con foso",
        "Las 10 de más calidad entre las que tienen foso económico (amplio o estrecho).",
        "El foso es prometedor pero con pocos años de prueba (experimento 9).",
        lambda rows: _top([r for r in rows if r["moat"] in ("amplio", "estrecho")], _factor("quality")),
    ),
    Strategy(
        "valor", "Valor",
        "Las 10 más baratas por sus números (factor valor), sin señales de peligro.",
        "Comprar barato funciona a muy largo plazo, pero puede pasar años sin hacerlo (experimento 6).",
        lambda rows: _top(_safe(rows), _factor("value")),
    ),
    Strategy(
        "momento", "Momento",
        "Las 10 que más han subido en 6-12 meses (factor momento), sin señales de peligro.",
        "El momento es de los efectos más estudiados, pero da sustos cuando el mercado se gira (experimento 5).",
        lambda rows: _top([r for r in rows if r["thesis"] != DANGER], _factor("momentum")),
    ),
]  # fmt: skip
BENCHMARK = Strategy(
    "todas", "Todas (referencia)",
    "Todas las empresas de más de 1.000 millones que analiza Aleph, a partes iguales: lo que hay que batir.",
    "", lambda rows: _top(rows, lambda r: 0.0, n=10**6),
)  # fmt: skip
BY_KEY = {s.key: s for s in [*STRATEGIES, BENCHMARK]}


def candidates(session: Session) -> list[dict]:
    """Las empresas que se pueden elegir, con lo que usan las reglas."""
    from app.analysis import thesis
    from app.analysis.service import analyze_universe
    from app.api.analysis import universe_insights  # evita una importación circular

    rows, seen = [], set()
    for code in UNIVERSES:
        analyses = analyze_universe(session, code)
        ins, medians = universe_insights(analyses)
        for iid, a in analyses.items():
            mcap = a.metrics.get("market_cap")
            if (
                iid in seen
                or a.data_quality["level"] == "baja"
                or not mcap
                or mcap < MIN_MARKET_CAP
            ):
                continue
            seen.add(iid)
            sector = a.profile.sector if a.profile else None
            v = thesis.verdict(
                thesis.questions(a, medians.get(sector, {})), a.metrics.get("return_12m")
            )
            i = ins.get(iid)
            rows.append({
                "id": iid, "name": a.instrument.name, "ticker": a.instrument.ticker,
                "factors": {f: fs.score for f, fs in a.factors.items() if fs.score is not None},
                "thesis": v.label, "thesis_score": v.ok - v.bad,
                "health": i.health if i else None,
                "moat": i.moat.level if i and i.moat else None,
            })  # fmt: skip
    return rows


def _adj_prices(
    session: Session, ids: list[int], since: date
) -> dict[int, list[tuple[date, float]]]:
    rows = session.execute(
        select(Price.instrument_id, Price.date, func.coalesce(Price.adj_close, Price.close))
        .where(Price.instrument_id.in_(ids), Price.date >= since)
        .order_by(Price.instrument_id, Price.date)
    )
    out: dict[int, list[tuple[date, float]]] = defaultdict(list)
    for iid, d, p in rows:
        out[iid].append((d, float(p)))
    return out


def _on(points: list[tuple[date, float]], day: date) -> float | None:
    last = None
    for d, p in points:
        if d > day:
            break
        last = p
    return last


def rebalance_if_due(
    session: Session, today: date | None = None, rows: list[dict] | None = None
) -> list[str]:
    """Si una estrategia no ha comprado este mes, compra ahora. Devuelve las que han comprado."""
    today = today or date.today()
    month = today.replace(day=1)
    last = dict(
        session.execute(
            select(StrategyRebalance.strategy, func.max(StrategyRebalance.date)).group_by(
                StrategyRebalance.strategy
            )
        ).all()
    )
    due = [s for s in BY_KEY.values() if last.get(s.key) is None or last[s.key] < month]
    from app import fund_portfolios  # las carteras de fondos compran a la vez

    fund_portfolios.rebalance_if_due(session, today)
    if not due:
        return []
    rows = rows if rows is not None else candidates(session)
    # Solo empresas con un precio de los últimos 10 días (si no, no se podrían «comprar»).
    prices = _adj_prices(session, [r["id"] for r in rows], today - timedelta(days=10))
    rows = [r | {"price": prices[r["id"]][-1][1]} for r in rows if prices.get(r["id"])]
    done = []
    for s in due:
        picked = s.pick(rows)
        if not picked:
            continue
        holdings = [
            {"id": r["id"], "name": r["name"], "ticker": r["ticker"], "price": r["price"]}
            for r in picked
        ]
        stmt = insert(StrategyRebalance).values(strategy=s.key, date=today, holdings=holdings)
        session.execute(stmt.on_conflict_do_nothing())
        done.append(s.key)
    session.commit()
    return done


def track(
    rebalances: list[tuple[date, list[dict]]],
    prices: dict[int, list[tuple[date, float]]],
    today: date,
) -> list[tuple[date, float]]:
    """Valor diario de la cartera (empieza en START_VALUE), encadenando cada compra mensual."""
    if not rebalances:
        return []
    out: list[tuple[date, float]] = []
    value = START_VALUE
    for k, (start, holdings) in enumerate(rebalances):
        end = rebalances[k + 1][0] if k + 1 < len(rebalances) else today
        day = start
        seg_value = value
        while day <= end:
            if day.weekday() < 5 or day == end:
                # Cada posición pesa lo que diga su «weight» (a partes iguales si no lo tiene).
                total_w = sum(h.get("weight", 1.0) for h in holdings)
                growth = 0.0
                for h in holdings:
                    p = _on(prices.get(h["id"], []), day)
                    ratio = p / h["price"] if p and h["price"] else 1.0
                    growth += h.get("weight", 1.0) / total_w * ratio
                seg_value = value * growth
                if not out or out[-1][0] != day:
                    out.append((day, seg_value))
                else:
                    out[-1] = (day, seg_value)
            day += timedelta(days=1)
        value = seg_value
    return out


def overview(session: Session, today: date | None = None) -> dict:
    today = today or date.today()
    all_rebalances = session.scalars(
        select(StrategyRebalance).order_by(StrategyRebalance.date)
    ).all()
    by_strategy: dict[str, list[tuple[date, list[dict]]]] = defaultdict(list)
    for r in all_rebalances:
        by_strategy[r.strategy].append((r.date, r.holdings))
    ids = {h["id"] for r in all_rebalances for h in r.holdings}
    first = min((r.date for r in all_rebalances), default=today)
    prices = _adj_prices(session, list(ids), first - timedelta(days=10)) if ids else {}

    def summary(s: Strategy) -> dict:
        rb = by_strategy.get(s.key, [])
        series = track(rb, prices, today)
        last_date, holdings = rb[-1] if rb else (None, [])
        current = []
        for h in holdings:
            p = _on(prices.get(h["id"], []), today)
            current.append(h | {"return": p / h["price"] - 1 if p and h["price"] else None})
        current.sort(key=lambda h: -(h["return"] if h["return"] is not None else -9))
        value = series[-1][1] if series else None
        return {
            "key": s.key, "name": s.name, "rule": s.rule, "lab": s.lab,
            "start": rb[0][0] if rb else None, "rebalances": len(rb), "last_rebalance": last_date,
            "value": value, "return": value / START_VALUE - 1 if value else None,
            "holdings": current if s is not BENCHMARK else [], "companies": len(holdings),
            "history": [{"time": d.isoformat(), "value": round(v, 2)} for d, v in series],
        }  # fmt: skip

    bench = summary(BENCHMARK)
    out = []
    for s in STRATEGIES:
        x = summary(s)
        x["vs_benchmark"] = (
            x["return"] - bench["return"]
            if x["return"] is not None and bench["return"] is not None
            else None
        )
        out.append(x)
    return {"start_value": START_VALUE, "strategies": out, "benchmark": bench}
