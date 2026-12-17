# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""¿Está barato o caro? Valoración de cada categoría de fondo (la del índice que copia).

Cada día se guarda el PER y la rentabilidad por dividendo de cada categoría:
- de un ETF de EE. UU. que copia el mismo índice (Yahoo da bien sus datos; los de los fondos
  europeos vienen mal), y
- para S&P 500, zona euro y España, además, calculado con las empresas que analiza Aleph
  (suma de lo que valen en bolsa entre la suma de sus beneficios). Se prefiere este.

El veredicto compara el PER con lo normal en ese mercado (app/funds/info.py) y, cuando haya
historia suficiente, con su propia historia. Ojo: la valoración sirve para esperar más o menos
rentabilidad a 10 años, no para adivinar el año que viene.
"""

import re
import statistics
from collections.abc import Callable
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.funds.info import INFO, OWN_UNIVERSE, verdict
from app.models import CategoryValuation, MacroObservation

PE_RANGE = (5.0, 80.0)  # fuera de ahí, casi seguro un dato mal dado por la fuente


def fetch_proxy(ticker: str) -> tuple[float | None, float | None]:
    import yfinance as yf

    info = yf.Ticker(ticker).info or {}
    pe = info.get("trailingPE")
    dy = info.get("yield") or info.get("dividendYield")
    return (float(pe) if pe else None, float(dy) if dy else None)


def universe_pe(session: Session, code: str) -> float | None:
    """PER del conjunto: lo que valen todas en bolsa entre lo que ganan todas (las que pierden restan)."""
    from app.analysis.service import analyze_universe

    caps = earnings = 0.0
    for a in analyze_universe(session, code).values():
        mcap, ey = a.metrics.get("market_cap"), a.metrics.get("earnings_yield")
        if mcap and ey is not None and a.data_quality["level"] != "baja":
            caps += mcap
            earnings += mcap * ey
    return caps / earnings if earnings > 0 else None


def update(
    session: Session, today: date | None = None, fetch: Callable = fetch_proxy, progress=print
) -> int:
    today = today or date.today()
    rows = []
    for cat, info in INFO.items():
        pe = dy = None
        source = None
        if info.proxy:
            try:
                pe, dy = fetch(info.proxy)
                source = f"proxy:{info.proxy}"
            except Exception as e:  # noqa: BLE001 - una fuente caída no para las demás
                progress(f"  {cat}: sin datos de {info.proxy} ({e})")
        # Fuera de rango, o menos de la mitad de lo normal en ese mercado: casi seguro mal dado.
        if pe is not None and (
            not PE_RANGE[0] <= pe <= PE_RANGE[1] or (info.ref_pe and pe < info.ref_pe / 2)
        ):
            pe = None
        if info.kind != "equity":
            pe = None
        if cat in OWN_UNIVERSE:
            own = universe_pe(session, OWN_UNIVERSE[cat])
            if own and PE_RANGE[0] <= own <= PE_RANGE[1]:
                pe, source = own, f"aleph:{OWN_UNIVERSE[cat]}"
        if pe is None and dy is None:
            continue
        rows.append(
            {
                "category": cat,
                "date": today,
                "pe": pe,
                "dividend_yield": dy,
                "source": source or "?",
            }
        )
    if rows:
        stmt = insert(CategoryValuation).values(rows)
        session.execute(stmt.on_conflict_do_update(
            index_elements=["category", "date"],
            set_={"pe": stmt.excluded.pe, "dividend_yield": stmt.excluded.dividend_yield, "source": stmt.excluded.source},
        ))  # fmt: skip
        session.commit()
    return len(rows)


def _bond_yield(session: Session) -> float | None:
    """Bono a 10 años de la zona euro (en %), del panel de economía."""
    v = session.scalar(
        select(MacroObservation.value)
        .where(MacroObservation.series == "ea_10y")
        .order_by(MacroObservation.date.desc())
        .limit(1)
    )
    return float(v) if v is not None else None


def summary(
    category: str, history: list[tuple[date, float | None, float | None, str]], bond: float | None
) -> dict | None:
    """Lo que se enseña de la valoración de una categoría. history: (fecha, PER, dividendo, fuente)."""
    info = INFO.get(category)
    if info is None or not history:
        return None
    d, pe, dy, source = history[-1]
    label, sentence = verdict(pe, info.ref_pe)
    out = {
        "date": d, "pe": pe, "dividend_yield": dy, "source": source, "ref_pe": info.ref_pe,
        "verdict": label, "sentence": sentence,
        "earnings_yield": 1 / pe if pe else None, "bond_yield": bond / 100 if bond is not None else None,
    }  # fmt: skip
    # Frente a su propia historia (cuando haya al menos un año de datos guardados).
    pes = [p for day, p, _, _ in history if p and day >= d - timedelta(days=10 * 366)]
    if pe and len(pes) >= 250:
        out["history_median"] = statistics.median(pes)
        out["history_years"] = round((d - history[0][0]).days / 365.25, 1)
    if pe and info.ref_pe and bond is not None:
        gap = 1 / pe - bond / 100
        out["premium"] = gap
        out["premium_sentence"] = (
            f"Las empresas ganan un {1 / pe:.1%} de lo que cuestan al año, frente al {bond / 100:.1%} del bono del euro a 10 años: "
            + (
                "la bolsa compensa bien su riesgo extra."
                if gap > 0.03
                else "la bolsa compensa algo su riesgo extra."
                if gap > 0.01
                else "la bolsa apenas compensa su riesgo extra frente a un bono."
            )
        )
    # Decimales con coma, como se escriben en español.
    for k in ("sentence", "premium_sentence"):
        if out.get(k):
            out[k] = re.sub(r"(\d)\.(\d)", r"\1,\2", out[k])
    return out


def latest(session: Session) -> dict[str, dict]:
    """Valoración de cada categoría, con su historia guardada."""
    rows = session.execute(
        select(CategoryValuation.category, CategoryValuation.date, CategoryValuation.pe,
               CategoryValuation.dividend_yield, CategoryValuation.source)
        .order_by(CategoryValuation.category, CategoryValuation.date)
    ).all()  # fmt: skip
    by_cat: dict[str, list] = {}
    for cat, d, pe, dy, src in rows:
        by_cat.setdefault(cat, []).append(
            (d, float(pe) if pe is not None else None, float(dy) if dy is not None else None, src)
        )
    bond = _bond_yield(session)
    return {cat: s for cat, h in by_cat.items() if (s := summary(cat, h, bond))}
