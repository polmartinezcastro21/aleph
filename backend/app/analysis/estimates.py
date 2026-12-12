"""Lo que esperan los analistas y cómo cambian sus previsiones («revisiones»).

Las revisiones de beneficios son uno de los factores con más evidencia de funcionar: cuando los
analistas suben sus previsiones, la acción suele hacerlo mejor en los meses siguientes (y al
revés). Aleph lo comprobará en el Laboratorio cuando tenga historia suficiente guardada.

Se usan el ejercicio actual ("0y") y el siguiente ("+1y"): los trimestres cambian demasiado.
"""

import statistics

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AnalystEstimate

YEARS = ("0y", "+1y")


def latest_estimates(session: Session, ids: list[int]) -> dict[int, dict[str, AnalystEstimate]]:
    """Las previsiones más recientes de cada empresa, por periodo."""
    last = (
        select(AnalystEstimate.instrument_id, func.max(AnalystEstimate.date).label("d"))
        .where(AnalystEstimate.instrument_id.in_(ids))
        .group_by(AnalystEstimate.instrument_id)
        .subquery()
    )
    rows = session.scalars(
        select(AnalystEstimate).join(
            last,
            (AnalystEstimate.instrument_id == last.c.instrument_id)
            & (AnalystEstimate.date == last.c.d),
        )
    )
    out: dict[int, dict[str, AnalystEstimate]] = {}
    for r in rows:
        out.setdefault(r.instrument_id, {})[r.period] = r
    return out


def _f(v) -> float | None:
    return float(v) if v is not None else None


def _change(now, before) -> float | None:
    now, before = _f(now), _f(before)
    if now is None or before is None or before == 0:
        return None
    return (now - before) / abs(before)


def estimate_metrics(
    est: dict[str, AnalystEstimate] | None, price: float | None, quote_currency: str
) -> dict[str, float | None]:
    empty = {k: None for k in ("eps_revision_30d", "eps_revision_90d", "revision_breadth",
                               "forward_pe", "eps_growth_next", "revenue_growth_next")}  # fmt: skip
    if not est:
        return empty
    years = [est[p] for p in YEARS if p in est]
    rev30 = [c for e in years if (c := _change(e.eps_avg, e.eps_30d)) is not None]
    rev90 = [c for e in years if (c := _change(e.eps_avg, e.eps_90d)) is not None]
    # Se suman los dos años arriba y abajo, así que también los analistas de los dos años.
    counted = [e for e in years if e.analysts]
    up = sum(e.up_30d or 0 for e in counted)
    down = sum(e.down_30d or 0 for e in counted)
    analysts = sum(e.analysts for e in counted)
    nxt = est.get("+1y")
    same_currency = nxt is not None and (nxt.currency or quote_currency).upper() == quote_currency
    eps_next = _f(nxt.eps_avg) if nxt is not None else None
    return {
        # Cambio medio de la previsión de beneficio en 30 y 90 días (este año y el siguiente).
        "eps_revision_30d": statistics.fmean(rev30) if rev30 else None,
        "eps_revision_90d": statistics.fmean(rev90) if rev90 else None,
        # Analistas que suben menos los que bajan, sobre los que la siguen (de −1 a +1).
        "revision_breadth": max(-1.0, min(1.0, (up - down) / analysts)) if analysts else None,
        "forward_pe": (
            price / eps_next if same_currency and price and eps_next and eps_next > 0 else None
        ),
        "eps_growth_next": _f(nxt.eps_growth) if nxt is not None else None,
        "revenue_growth_next": _f(nxt.revenue_growth) if nxt is not None else None,
    }
