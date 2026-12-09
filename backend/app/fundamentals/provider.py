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
class CompanyData:
    profile: Profile
    snapshot: Snapshot
    items: list[StatementItem]


class FundamentalsProvider(Protocol):
    name: str

    def universe(self, code: str) -> list[UniverseEntry]:
        """Empresas de un universo (p. ej. "es" = bolsa española)."""
        ...

    def company(self, ticker: str) -> CompanyData: ...
