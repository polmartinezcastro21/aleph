# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Carteras de fondos en directo: los repartos clásicos de la inversión indexada, con fondos de verdad.

Las mismas carteras que propone el constructor (Fondos → Constructor de cartera), hechas con los
fondos indexados de Vanguard que se pueden comprar en MyInvestor (en euros y traspasables):
- se siguen desde el día en que empezaron, con precios reales y rebalanceo mensual, y
- se simula cómo les habría ido desde enero de 2019, para no tener que esperar años.

Sirven para ver, con números, lo que se gana y lo que se sufre con cada nivel de riesgo.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Instrument, StrategyRebalance
from app.strategies import START_VALUE, _adj_prices, _on, track

PREFIX = "fondos:"
SIM_START = date(2019, 1, 2)

WORLD, EMERGING, GLOBAL_BONDS, EURO_GOV, ALL_WORLD = (
    "IE00B03HD191",  # Vanguard Global Stock Index
    "IE0031786696",  # Vanguard Emerging Markets Stock Index
    "IE00B18GC888",  # Vanguard Global Bond Index (cubierto a euros)
    "IE0007472115",  # Vanguard Euro Government Bond Index
    "IE00BK5BQT80",  # Vanguard FTSE All-World (ETF)
)


@dataclass(frozen=True)
class FundPortfolio:
    key: str
    name: str
    equity: int  # % en acciones
    sentence: str
    weights: dict[str, float]  # ISIN -> peso


PORTFOLIOS = [
    FundPortfolio("mundo", "Mundo 100 %", 100, "Todo en acciones de todo el mundo (90 % desarrollados, 10 % emergentes).", {WORLD: 90, EMERGING: 10}),
    FundPortfolio("80-20", "Dinámica 80/20", 80, "80 % acciones del mundo y 20 % bonos.", {WORLD: 72, EMERGING: 8, GLOBAL_BONDS: 20}),
    FundPortfolio("60-40", "Equilibrada 60/40", 60, "La cartera clásica: 60 % acciones y 40 % bonos.", {WORLD: 54, EMERGING: 6, GLOBAL_BONDS: 20, EURO_GOV: 20}),
    FundPortfolio("40-60", "Prudente 40/60", 40, "Más bonos que acciones.", {WORLD: 36, EMERGING: 4, GLOBAL_BONDS: 30, EURO_GOV: 30}),
    FundPortfolio("todo-en-uno", "Todo en uno", 100, "Un solo ETF con todo el mundo (FTSE All-World): lo más sencillo posible.", {ALL_WORLD: 100}),
]  # fmt: skip


def _instruments(session: Session) -> dict[str, Instrument]:
    isins = {i for p in PORTFOLIOS for i in p.weights}
    return {
        i.isin: i for i in session.scalars(select(Instrument).where(Instrument.isin.in_(isins)))
    }


def _holdings(
    p: FundPortfolio, insts: dict[str, Instrument], prices: dict, day: date
) -> list[dict] | None:
    out = []
    for isin, w in p.weights.items():
        inst = insts.get(isin)
        price = _on(prices.get(inst.id, []), day) if inst else None
        if not price:
            return None  # sin precio de algún fondo ese día, no se puede comprar
        out.append({"id": inst.id, "name": inst.name, "isin": isin, "price": price, "weight": w})
    return out


def rebalance_if_due(session: Session, today: date | None = None) -> list[str]:
    """Cada mes, cada cartera vuelve a su reparto (lo que hace quien rebalancea)."""
    today = today or date.today()
    month = today.replace(day=1)
    insts = _instruments(session)
    if not insts:
        return []
    last = dict(
        session.execute(
            select(StrategyRebalance.strategy, func.max(StrategyRebalance.date))
            .where(StrategyRebalance.strategy.like(f"{PREFIX}%"))
            .group_by(StrategyRebalance.strategy)
        ).all()
    )
    prices = _adj_prices(session, [i.id for i in insts.values()], today - timedelta(days=10))
    done = []
    for p in PORTFOLIOS:
        key = PREFIX + p.key
        if last.get(key) is not None and last[key] >= month:
            continue
        holdings = _holdings(p, insts, prices, today)
        if holdings:
            session.execute(
                insert(StrategyRebalance)
                .values(strategy=key, date=today, holdings=holdings)
                .on_conflict_do_nothing()
            )
            done.append(key)
    session.commit()
    return done


def stats(series: list[tuple[date, float]]) -> dict:
    """Rentabilidad anual, peor caída y peor año (12 meses seguidos) de una serie de valores."""
    if len(series) < 2:
        return {}
    (d0, v0), (d1, v1) = series[0], series[-1]
    years = (d1 - d0).days / 365.25
    peak, worst_dd = v0, 0.0
    for _, v in series:
        peak = max(peak, v)
        worst_dd = min(worst_dd, v / peak - 1)
    worst_12m = None
    j = 0
    for i, (d, v) in enumerate(series):
        while j < i and series[j][0] < d - timedelta(days=365):
            j += 1
        if (d - series[j][0]).days >= 360:
            r = v / series[j][1] - 1
            worst_12m = r if worst_12m is None else min(worst_12m, r)
    return {
        "total": v1 / v0 - 1,
        "annual": (v1 / v0) ** (1 / years) - 1 if years >= 1 else None,
        "max_drawdown": worst_dd,
        "worst_12m": worst_12m,
        "years": round(years, 1),
    }


def simulate(
    p: FundPortfolio,
    insts: dict[str, Instrument],
    prices: dict,
    today: date,
    start: date = SIM_START,
) -> list[tuple[date, float]]:
    """Cómo le habría ido desde `start`, volviendo a su reparto el primer día de cada mes."""
    rebalances, day = [], start
    while day <= today:
        h = _holdings(p, insts, prices, day)
        if h:
            rebalances.append((day, h))
        day = (day.replace(day=1) + timedelta(days=32)).replace(day=1)
    return track(rebalances, prices, today) if rebalances else []


def _thin(series: list[tuple[date, float]]) -> list[dict]:
    """Un punto por semana (el gráfico no necesita más)."""
    out, seen = [], set()
    for d, v in series:
        w = d.isocalendar()[:2]
        if w not in seen:
            seen.add(w)
            out.append({"time": d.isoformat(), "value": round(v, 2)})
    if series and out[-1]["time"] != series[-1][0].isoformat():
        out.append({"time": series[-1][0].isoformat(), "value": round(series[-1][1], 2)})
    return out


def overview(session: Session, today: date | None = None) -> list[dict]:
    today = today or date.today()
    insts = _instruments(session)
    if not insts:
        return []
    prices = _adj_prices(session, [i.id for i in insts.values()], SIM_START - timedelta(days=10))
    live: dict[str, list] = {}
    for r in session.scalars(
        select(StrategyRebalance)
        .where(StrategyRebalance.strategy.like(f"{PREFIX}%"))
        .order_by(StrategyRebalance.date)
    ):
        live.setdefault(r.strategy, []).append((r.date, r.holdings))
    out = []
    for p in PORTFOLIOS:
        sim = simulate(p, insts, prices, today)
        rb = live.get(PREFIX + p.key, [])
        real = track(rb, prices, today) if rb else []
        out.append({
            "key": p.key, "name": p.name, "equity": p.equity, "sentence": p.sentence,
            "funds": [{"id": insts[i].id, "name": insts[i].name, "weight": w} for i, w in p.weights.items() if i in insts],
            "simulation": {"start": sim[0][0] if sim else None, "history": _thin(sim), **stats(sim)},
            "live": {"start": rb[0][0] if rb else None, "value": real[-1][1] if real else None,
                     "return": real[-1][1] / START_VALUE - 1 if real else None},
        })  # fmt: skip
    return out
