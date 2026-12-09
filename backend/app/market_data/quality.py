"""Control de calidad de los precios antes de guardarlos.

Las fuentes gratuitas a veces devuelven datos raros: precios vacíos, ceros, fechas futuras
o saltos imposibles. Aquí se descartan los datos inválidos y se avisa de los sospechosos.
"""

import math
from dataclasses import dataclass, field
from datetime import date

from app.market_data.provider import PriceBar

# Una variación diaria mayor que esto es sospechosa (puede ser real en acciones pequeñas).
MAX_DAILY_CHANGE = 0.40
# Más días naturales seguidos sin precio que esto es un hueco a revisar.
MAX_GAP_DAYS = 10


@dataclass
class QualityReport:
    valid: list[PriceBar] = field(default_factory=list)
    discarded: list[str] = field(default_factory=list)  # motivos de los datos descartados
    warnings: list[str] = field(default_factory=list)  # datos guardados pero sospechosos

    @property
    def has_issues(self) -> bool:
        return bool(self.discarded or self.warnings)

    def summary(self) -> str:
        return "; ".join(self.discarded + self.warnings)


def _is_valid_number(x: float | None) -> bool:
    return x is not None and not math.isnan(x) and not math.isinf(x)


MAX_PRICE = 1e11


def check_prices(bars: list[PriceBar], today: date | None = None) -> QualityReport:
    today = today or date.today()
    report = QualityReport()

    by_date: dict[date, PriceBar] = {}
    for bar in bars:
        # Más de 10^11 no cabe en la base de datos (Numeric(18, 6)) ni es un precio real.
        if not _is_valid_number(bar.close) or bar.close <= 0 or bar.close >= MAX_PRICE:
            report.discarded.append(f"{bar.date}: precio inválido ({bar.close})")
        elif bar.date > today:
            report.discarded.append(f"{bar.date}: fecha futura")
        else:
            if bar.adj_close is not None and (
                not _is_valid_number(bar.adj_close) or abs(bar.adj_close) >= MAX_PRICE
            ):
                bar = PriceBar(bar.date, bar.close, None)
            by_date[bar.date] = bar  # si hay fechas repetidas, se queda la última
    report.valid = [by_date[d] for d in sorted(by_date)]

    for prev, cur in zip(report.valid, report.valid[1:], strict=False):
        change = cur.close / prev.close - 1
        if abs(change) > MAX_DAILY_CHANGE:
            report.warnings.append(
                f"{cur.date}: variación del {change:+.0%} respecto al día anterior"
            )
        gap = (cur.date - prev.date).days
        if gap > MAX_GAP_DAYS:
            report.warnings.append(f"{prev.date} → {cur.date}: {gap} días sin precios")

    return report
