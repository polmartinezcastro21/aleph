"""Contrato de las fuentes de datos fundamentales (igual idea que market_data/provider.py)."""

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from app.models import PeriodType, Statement


@dataclass(frozen=True)
class UniverseEntry:
    ticker: str
    name: str
    market_cap: float | None
    currency: str = "EUR"


@dataclass(frozen=True)
class StatementItem:
    statement: Statement
    period_type: PeriodType
    period_end: date
    item: str
    value: float


@dataclass
class Profile:
    sector: str | None = None
    industry: str | None = None
    country: str | None = None
    employees: int | None = None
    website: str | None = None
    summary: str | None = None
    financial_currency: str | None = None


@dataclass
class Snapshot:
    """Valoración y analistas en el momento de la descarga. Los campos que falten van a None."""

    values: dict[str, float | int | None] = field(default_factory=dict)


@dataclass
class Estimate:
    """Previsión de los analistas para un periodo ("0q", "+1q", "0y", "+1y")."""

    period: str
    values: dict[str, float | int | str | None] = field(default_factory=dict)


@dataclass
class CompanyData:
    profile: Profile
    snapshot: Snapshot
    items: list[StatementItem]
    estimates: list[Estimate] = field(default_factory=list)
    # Próxima presentación de resultados y próxima fecha sin derecho a dividendo.
    calendar: dict[str, date | None] = field(default_factory=dict)
    # Operaciones de directivos: dicts con date, insider, position, shares, value, text.
    insiders: list[dict] = field(default_factory=list)


class FundamentalsProvider(Protocol):
    name: str

    def universe(self, code: str) -> list[UniverseEntry]:
        """Empresas de un universo (p. ej. "es" = bolsa española)."""
        ...

    def company(self, ticker: str) -> CompanyData: ...
