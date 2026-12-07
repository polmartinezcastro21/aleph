from datetime import date, timedelta

from app.market_data.provider import InstrumentInfo, InstrumentNotFound, PriceBar
from app.models import InstrumentType


class FakeProvider:
    """Fuente de datos falsa para los tests: no usa internet."""

    name = "fake"

    def __init__(self):
        self.instruments = {
            "IE00B03HD191": InstrumentInfo(
                ticker="FUND.F",
                name="Fondo Global",
                type=InstrumentType.FUND,
                currency="EUR",
                isin="IE00B03HD191",
            ),
            "AMP.MC": InstrumentInfo(
                ticker="AMP.MC", name="Amper", type=InstrumentType.STOCK, currency="EUR"
            ),
        }
        self.prices: dict[str, list[PriceBar]] = {
            "FUND.F": [
                PriceBar(date(2026, 11, 2) + timedelta(days=i), 100 + i, 100 + i) for i in range(10)
            ],
            "AMP.MC": [PriceBar(date(2026, 11, 2), 4.5), PriceBar(date(2026, 11, 3), 4.6)],
        }
        self.calls: list[tuple[str, date | None]] = []
        self.fail = False

    def find(self, query: str) -> InstrumentInfo:
        try:
            return self.instruments[query.upper()]
        except KeyError:
            raise InstrumentNotFound(query) from None

    def history(self, ticker: str, start: date | None) -> list[PriceBar]:
        self.calls.append((ticker, start))
        if self.fail:
            raise ConnectionError("sin conexión")
        return [b for b in self.prices.get(ticker, []) if start is None or b.date >= start]
