# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Junta los datos de fondos de la base de datos con las métricas."""

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.funds import metrics as fm
from app.funds.catalog import CATEGORIES, CATEGORY_GROUPS
from app.funds.ingestion import ECB_DEPOSIT_RATE
from app.models import FundProfile, Instrument, MacroRate, Price
from app.risk import explain, risk_class

GROUP_OF = {c: g for g, cats in CATEGORY_GROUPS.items() for c in cats}


def load_series(session: Session, ids: list[int]) -> dict[int, fm.Series]:
    """Precio de cada día. Se usa el ajustado (incluye dividendos) si lo hay."""
    rows = session.execute(
        select(Price.instrument_id, Price.date, func.coalesce(Price.adj_close, Price.close))
        .where(Price.instrument_id.in_(ids))
        .order_by(Price.instrument_id, Price.date)
    )
    out: dict[int, fm.Series] = defaultdict(list)
    for inst, d, p in rows:
        out[inst].append((d, float(p)))
    return out


def risk_free_rate(session: Session, years: float, today: date) -> float:
    """Tipo medio de la facilidad de depósito del BCE en el periodo (en tanto por uno)."""
    avg = session.scalar(
        select(func.avg(MacroRate.value)).where(
            MacroRate.series == ECB_DEPOSIT_RATE,
            MacroRate.date >= today - timedelta(days=round(years * 365.25)),
        )
    )
    return float(avg) / 100 if avg is not None else 0.0


def fund_metrics(points: fm.Series, bench: fm.Series | None, rf3: float, today: date) -> dict:
    r1 = fm.annualized_return(points, 1, today)
    r3 = fm.annualized_return(points, 3, today)
    vol3 = fm.volatility(points, 3, today)
    dd = fm.max_drawdown(points)
    track = fm.tracking(points, bench, 3, today) if bench else None
    history_years = (points[-1][0] - points[0][0]).days / 365.25 if points else 0
    return {
        "return_1y": r1,
        "return_3y": r3,
        "return_5y": fm.annualized_return(points, 5, today),
        "return_max": (
            fm.annualized_return(points, history_years, today) if history_years >= 1 else None
        ),
        "volatility_3y": vol3,
        "risk_class": risk_class(vol3),
        "risk_sentence": view.sentence if (view := explain(vol3)) else None,
        "sharpe_3y": fm.sharpe(r3, vol3, rf3),
        "max_drawdown": dd.depth if dd else None,
        "tracking_difference": track.difference if track else None,
        "tracking_error": track.error if track else None,
        "tracking_correlation": track.correlation if track else None,
        # Si el fondo y su referencia se mueven distinto, la referencia no es buena comparación.
        "benchmark_fit_warning": bool(
            track and track.correlation is not None and track.correlation < 0.9
        ),
        "history_start": points[0][0] if points else None,
        "last_date": points[-1][0] if points else None,
        "history_years": history_years,
    }


def is_etf(inst: Instrument) -> bool:
    return not (inst.ticker or "").upper().startswith("0P")


def _funds(session: Session) -> list[tuple[Instrument, FundProfile]]:
    return list(
        session.execute(
            select(Instrument, FundProfile).join(
                FundProfile, FundProfile.instrument_id == Instrument.id
            )
        ).all()
    )


def list_funds(session: Session, today: date | None = None) -> list[dict]:
    today = today or date.today()
    funds = _funds(session)
    ids = {i.id for i, _ in funds} | {p.benchmark_id for _, p in funds if p.benchmark_id}
    series = load_series(session, list(ids))
    names = {i.id: i.name for i, _ in funds}
    rf3 = risk_free_rate(session, 3, today)
    from app.funds import valuation

    valuations = valuation.latest(session)
    rows = []
    for inst, p in funds:
        points = series.get(inst.id, [])
        bench = series.get(p.benchmark_id) if p.benchmark_id else None
        rows.append(
            {
                "id": inst.id,
                "name": inst.name,
                "isin": inst.isin,
                "ticker": inst.ticker,
                # Los fondos indexados cotizan en Yahoo con códigos «0P…» (de Morningstar); el resto
                # se compra en bolsa. Solo los fondos se traspasan sin pagar impuestos en España.
                "is_etf": is_etf(inst),
                "transferable": not is_etf(inst),
                "hedged": share_class(inst.name)["hedged"],
                "distributes": share_class(inst.name)["distributes"],
                "category": p.category,
                "category_label": CATEGORIES.get(p.category, (p.category, None))[0],
                "category_group": GROUP_OF.get(p.category, "Otros"),
                "index_name": p.index_name,
                "benchmark_id": p.benchmark_id,
                "benchmark_name": names.get(p.benchmark_id),
                "family": p.family,
                "expense_ratio": float(p.expense_ratio) if p.expense_ratio is not None else None,
                "expense_ratio_source": p.expense_ratio_source,
                "total_assets_m": float(p.total_assets_m) if p.total_assets_m else None,
                "morningstar_rating": p.morningstar_rating,
                "metrics": fund_metrics(points, bench, rf3, today) if points else {},
                "valuation_verdict": (valuations.get(p.category) or {}).get("verdict"),
                "identity": p.identity,
            }
        )
    return rows


def fund_detail(session: Session, instrument_id: int, today: date | None = None) -> dict | None:
    today = today or date.today()
    row = next((r for r in list_funds(session, today) if r["id"] == instrument_id), None)
    if row is None:
        return None
    profile = session.get(FundProfile, instrument_id)
    ids = [instrument_id] + ([profile.benchmark_id] if profile.benchmark_id else [])
    series = load_series(session, ids)
    points = series[instrument_id]
    bench = series.get(profile.benchmark_id) if profile.benchmark_id else None

    # Gráfico: los dos normalizados a 100 desde la primera fecha común de los últimos 5 años.
    since = max(today - timedelta(days=5 * 365), points[0][0], bench[0][0] if bench else date.min)
    chart = {"fund": _normalized(points, since)}
    if bench:
        chart["benchmark"] = _normalized(bench, since)

    dd = fm.max_drawdown(points)
    return {
        **row,
        "calendar_years": fm.calendar_year_returns(points),
        "benchmark_calendar_years": fm.calendar_year_returns(bench) if bench else {},
        "drawdown": (
            {"depth": dd.depth, "peak": dd.peak, "trough": dd.trough, "recovered": dd.recovered}
            if dd
            else None
        ),
        "asset_classes": profile.asset_classes,
        "sectors": profile.sectors,
        "top_holdings": profile.top_holdings,
        "inception": profile.inception,
        "risk_free_3y": risk_free_rate(session, 3, today),
        "chart": chart,
    }


def _normalized(points: fm.Series, since: date) -> list[dict]:
    pts = [(d, p) for d, p in points if d >= since]
    if not pts:
        return []
    base = pts[0][1]
    return [{"time": d.isoformat(), "value": 100 * p / base} for d, p in pts]


def compare(session: Session, ids: list[int], today: date | None = None) -> dict:
    """Varios fondos a la vez: evolución desde una fecha común (base 100) y correlaciones."""
    today = today or date.today()
    series = {i: s for i, s in load_series(session, ids).items() if s}
    if not series:
        return {"since": None, "series": {}, "correlation": {}}
    since = max([today - timedelta(days=5 * 365)] + [s[0][0] for s in series.values()])
    m = fm.correlation_matrix(series, 3, today)
    return {
        "since": since,
        "series": {i: _normalized(s, since) for i, s in series.items()},
        "correlation": {f"{a}-{b}": v for (a, b), v in m.items()},
    }


def share_class(name: str) -> dict:
    """Lo que dice el nombre del fondo: si reparte dividendos y si cubre la divisa."""
    n = f" {name.lower()} "
    dist = (
        any(k in n for k in (" dist", "(dist)", " inc ", " income", "(d)", " d "))
        and " acc" not in n
    )
    acc = any(
        k in n for k in (" acc", "(acc)", "accumulat", " cap ", "-c ", " 1c", "(c)", " ae-c", " c ")
    )
    hedged = any(k in n for k in (" hedged", " h acc", " eur h", "-h ", " h ", " ahe", "(h)"))
    return {
        "distributes": True if dist and not acc else False if acc else None,
        "hedged": hedged,
    }


def fund_sheet(session: Session, instrument_id: int) -> dict | None:
    """Todo lo de un fondo en una ficha: en qué invierte, valoración, coste y composición."""
    from app.funds import valuation
    from app.funds.info import INFO

    row = next((r for r in list_funds(session) if r["id"] == instrument_id), None)
    if row is None:
        return None
    profile = session.get(FundProfile, instrument_id)
    info = INFO.get(row["category"])
    cls = share_class(row["name"])
    notes = []
    if row["transferable"]:
        notes.append(
            {
                "tone": "good",
                "text": "Es un fondo: en España puedes traspasarlo a otro fondo sin pagar impuestos.",
            }
        )
    else:
        notes.append(
            {
                "tone": "neutral",
                "text": "Es un ETF: se compra en bolsa; al venderlo pagas impuestos por lo ganado (no se puede traspasar).",
            }
        )
    if cls["distributes"]:
        notes.append(
            {
                "tone": "warn",
                "text": "Reparte dividendos: en España tributan cada año. Para largo plazo suele convenir uno de acumulación (los reinvierte sin pagar impuestos).",
            }
        )
    elif cls["distributes"] is False:
        notes.append(
            {
                "tone": "good",
                "text": "Es de acumulación: reinvierte los dividendos sin que pagues impuestos hasta que vendas.",
            }
        )
    if cls["hedged"]:
        notes.append(
            {
                "tone": "neutral",
                "text": "Está cubierto a euros: no le afectan los cambios del dólar, pero la cobertura tiene un coste y suele rendir algo distinto.",
            }
        )
    if (
        info
        and info.kind == "equity"
        and row["category"]
        in ("tech", "semis", "clean_energy", "defense", "robotics", "water", "india", "china")
    ):
        notes.append(
            {
                "tone": "warn",
                "text": "Es temático o de un solo país: mucho más concentrado y volátil que un fondo mundial.",
            }
        )
    return row | {
        "focus": info.focus if info else None,
        "fits": info.fits if info else None,
        "asset_kind": info.kind if info else None,
        "share_class": cls,
        "valuation": valuation.latest(session).get(row["category"]),
        "official_name": profile.official_name if profile else None,
        "identity": profile.identity if profile else None,
        "identity_note": profile.identity_note if profile else None,
        "top_holdings": profile.top_holdings if profile else None,
        "sectors": profile.sectors if profile else None,
        "asset_classes": profile.asset_classes if profile else None,
        "notes": notes,
    }
