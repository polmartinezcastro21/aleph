"""Métricas de fondos y ETFs, como funciones puras.

Para comparar fondos con ETFs (o fondos entre sí) se usan rentabilidades SEMANALES: los fondos
publican su valor liquidativo con días de retraso y las fechas diarias no casan bien; por
semanas, sí.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta

Series = list[tuple[date, float]]


def price_on_or_before(points: Series, day: date) -> tuple[date, float] | None:
    i = bisect_right([d for d, _ in points], day)
    return points[i - 1] if i else None


def annualized_return(points: Series, years: float, today: date) -> float | None:
    """Rentabilidad anual media de los últimos `years` años (None si no hay tanta historia)."""
    if len(points) < 2:
        return None
    start_target = today - timedelta(days=round(years * 365.25))
    if points[0][0] > start_target + timedelta(days=7):
        return None  # el histórico no llega tan atrás
    start = price_on_or_before(points, start_target) or points[0]
    end = points[-1]
    span = (end[0] - start[0]).days / 365.25
    if span <= 0 or start[1] <= 0:
        return None
    total = end[1] / start[1]
    return total ** (1 / span) - 1 if span >= 1 else total - 1


def calendar_year_returns(points: Series) -> dict[int, float]:
    """Rentabilidad de cada año natural completo (y del año en curso, hasta hoy)."""
    out = {}
    if not points:
        return out
    years = sorted({d.year for d, _ in points})
    for y in years:
        prev = price_on_or_before(points, date(y - 1, 12, 31))
        last = price_on_or_before(points, date(y, 12, 31))
        if prev and last and prev[0].year == y - 1:
            out[y] = last[1] / prev[1] - 1
    return out


def weekly(points: Series) -> dict[tuple[int, int], float]:
    """Último precio de cada semana ISO: {(año, semana): precio}."""
    out = {}
    for d, p in points:
        iso = d.isocalendar()
        out[(iso[0], iso[1])] = p
    return out


def weekly_returns(points: Series, since: date | None = None) -> dict[tuple[int, int], float]:
    w = weekly([(d, p) for d, p in points if since is None or d >= since])
    keys = sorted(w)
    return {k: w[k] / w[prev] - 1 for prev, k in zip(keys, keys[1:], strict=False) if w[prev] > 0}


def _std(values: list[float]) -> float | None:
    if len(values) < 10:
        return None
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


def volatility(points: Series, years: float, today: date) -> float | None:
    """Volatilidad anualizada con rentabilidades semanales de los últimos `years` años."""
    since = today - timedelta(days=round(years * 365.25))
    if not points or points[0][0] > since + timedelta(days=7):
        return None
    std = _std(list(weekly_returns(points, since).values()))
    return std * math.sqrt(52) if std is not None else None


@dataclass
class Drawdown:
    depth: float  # caída máxima (negativa)
    peak: date
    trough: date
    recovered: date | None  # cuándo volvió al máximo anterior (None = aún no)


def max_drawdown(points: Series) -> Drawdown | None:
    if len(points) < 2:
        return None
    peak_date, peak = points[0]
    worst = Drawdown(0.0, peak_date, peak_date, peak_date)
    for d, p in points:
        if p >= peak:
            peak, peak_date = p, d
        dd = p / peak - 1
        if dd < worst.depth:
            worst = Drawdown(dd, peak_date, d, None)
    if worst.depth < 0:
        peak_value = dict(points)[worst.peak]
        worst.recovered = next((d for d, p in points if d > worst.trough and p >= peak_value), None)
    return worst


def sharpe(ann_return: float | None, vol: float | None, risk_free: float) -> float | None:
    """Rentabilidad extra sobre el tipo sin riesgo por cada unidad de riesgo (volatilidad)."""
    if ann_return is None or not vol:
        return None
    return (ann_return - risk_free) / vol


@dataclass
class Tracking:
    difference: float  # rentabilidad anual del fondo - la de la referencia (≈ coste real)
    error: float  # cuánto se separa semana a semana (anualizado)
    correlation: float
    weeks: int


def monthly(points: Series) -> dict[tuple[int, int], float]:
    """Último precio de cada mes: {(año, mes): precio}."""
    return {(d.year, d.month): p for d, p in points}


def tracking(fund: Series, benchmark: Series, years: float, today: date) -> Tracking | None:
    """Compara un fondo con el ETF que copia su índice, en el periodo que tienen en común.

    Se usan rentabilidades MENSUALES: el fondo calcula su valor con los precios del cierre de
    otros mercados (EE. UU., Tokio) y el ETF cotiza en Europa a otra hora. Semana a semana ese
    desfase de horas parece una diferencia enorme que en realidad no existe.
    """
    since = today - timedelta(days=round(years * 365.25))
    f = monthly([(d, p) for d, p in fund if d >= since])
    b = monthly([(d, p) for d, p in benchmark if d >= since])
    common = sorted(set(f) & set(b))[:-1]  # el mes en curso aún no está cerrado
    if len(common) < 13:
        return None  # menos de un año en común: no es fiable
    fr, br = [], []
    for prev, k in zip(common, common[1:], strict=False):
        fr.append(f[k] / f[prev] - 1)
        br.append(b[k] / b[prev] - 1)
    diffs = [x - y for x, y in zip(fr, br, strict=True)]
    years_common = len(diffs) / 12
    f_total = f[common[-1]] / f[common[0]]
    b_total = b[common[-1]] / b[common[0]]
    difference = f_total ** (1 / years_common) - b_total ** (1 / years_common)
    return Tracking(difference, _std(diffs) * math.sqrt(12), correlation(fr, br), len(diffs))


def correlation(x: list[float], y: list[float]) -> float | None:
    n = len(x)
    if n < 10:
        return None
    mx, my = sum(x) / n, sum(y) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    vx = sum((a - mx) ** 2 for a in x)
    vy = sum((b - my) ** 2 for b in y)
    return cov / math.sqrt(vx * vy) if vx and vy else None


def correlation_matrix(series: dict[int, Series], years: float, today: date) -> dict:
    """Correlación de las rentabilidades semanales entre fondos (1 = se mueven igual)."""
    since = today - timedelta(days=round(years * 365.25))
    rets = {k: weekly_returns(s, since) for k, s in series.items()}
    out = {}
    for a in series:
        for b in series:
            common = sorted(set(rets[a]) & set(rets[b]))
            out[(a, b)] = correlation([rets[a][k] for k in common], [rets[b][k] for k in common])
    return out


def cost_impact(amount: float, years: int, gross_return: float, ter: float) -> float:
    """Lo que acabas teniendo tras `years` años si el fondo cobra `ter` (en tanto por uno)."""
    return amount * (1 + gross_return - ter) ** years
