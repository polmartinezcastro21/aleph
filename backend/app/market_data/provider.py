"""Contrato que debe cumplir cualquier fuente de datos de mercado.

El resto de la app solo conoce este contrato, no la fuente concreta. Así se puede cambiar
Yahoo por otra fuente (o usar una falsa en los tests) sin tocar nada más.
"""

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from app.models import InstrumentType


@dataclass(frozen=True)
class InstrumentInfo:
    ticker: str
    name: str
    type: InstrumentType
    currency: str
    market: str | None = None
    isin: str | None = None


@dataclass(frozen=True)
class PriceBar:
    date: date
    close: float
    adj_close: float | None = None


class InstrumentNotFound(Exception):
    pass


class PriceProvider(Protocol):
    name: str

    def find(self, query: str) -> InstrumentInfo:
        """Busca un instrumento por ISIN o ticker. Lanza InstrumentNotFound si no existe."""
        ...

    def history(self, ticker: str, start: date | None) -> list[PriceBar]:
        """Precios diarios desde `start` (o todo el histórico si es None)."""
        ...
