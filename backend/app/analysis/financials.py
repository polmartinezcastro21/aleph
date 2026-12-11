"""Acceso cómodo a las cuentas anuales de una empresa.

Cada fuente llama a las partidas a su manera (y no siempre igual entre empresas), así que aquí
se define, para cada concepto, la lista de nombres posibles por orden de preferencia.
"""

from dataclasses import dataclass, field
from datetime import date

# concepto -> nombres posibles en la fuente (Yahoo)
CONCEPTS: dict[str, tuple[str, ...]] = {
    "revenue": ("Total Revenue", "Operating Revenue"),
    "gross_profit": ("Gross Profit",),
    "operating_income": ("Operating Income", "EBIT"),
    "ebit": ("EBIT", "Operating Income"),
    "ebitda": ("EBITDA", "Normalized EBITDA"),
    "net_income": ("Net Income Common Stockholders", "Net Income"),
    "pretax_income": ("Pretax Income",),
    "tax_rate": ("Tax Rate For Calcs",),
    "interest_expense": ("Interest Expense", "Interest Expense Non Operating"),
    "total_assets": ("Total Assets",),
    "total_liabilities": ("Total Liabilities Net Minority Interest",),
    "equity": ("Stockholders Equity", "Common Stock Equity"),
    "current_assets": ("Current Assets",),
    "current_liabilities": ("Current Liabilities",),
    "retained_earnings": ("Retained Earnings",),
    "long_term_debt": ("Long Term Debt", "Long Term Debt And Capital Lease Obligation"),
    "total_debt": ("Total Debt",),
    "cash": ("Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"),
    "invested_capital": ("Invested Capital",),
    "shares": ("Ordinary Shares Number", "Share Issued"),
    "operating_cash_flow": ("Operating Cash Flow",),
    "capex": ("Capital Expenditure",),
    "free_cash_flow": ("Free Cash Flow",),
    "dividends_paid": ("Cash Dividends Paid",),
    # Para el Beneish M-score y las comprobaciones de coherencia
    "receivables": ("Accounts Receivable", "Receivables"),
    "cost_of_revenue": ("Cost Of Revenue", "Reconciled Cost Of Revenue"),
    "sga": ("Selling General And Administration",),
    "depreciation": (
        "Reconciled Depreciation",
        "Depreciation And Amortization",
        "Depreciation Amortization Depletion",
    ),
    "net_ppe": ("Net PPE",),
    "total_equity_with_minorities": ("Total Equity Gross Minority Interest",),
    # Caja en sentido estricto (sin inversiones a corto plazo), para comparar entre fuentes.
    "cash_strict": ("Cash And Cash Equivalents",),
    # Bancos
    "net_interest_income": ("Net Interest Income",),
    "tangible_book": ("Tangible Book Value", "Net Tangible Assets"),
    "net_loans": ("Net Loan",),
    "buybacks": ("Repurchase Of Capital Stock",),
    "operating_expense": ("Operating Expense",),
}


# Lo mismo para los informes oficiales ESEF, que usan los conceptos de las normas IFRS.
ESEF_CONCEPTS: dict[str, tuple[str, ...]] = {
    "revenue": ("ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers"),
    "gross_profit": ("ifrs-full:GrossProfit",),
    "operating_income": ("ifrs-full:ProfitLossFromOperatingActivities",),
    "ebit": ("ifrs-full:ProfitLossFromOperatingActivities",),
    "net_income": ("ifrs-full:ProfitLossAttributableToOwnersOfParent", "ifrs-full:ProfitLoss"),
    "pretax_income": ("ifrs-full:ProfitLossBeforeTax",),
    "interest_expense": ("ifrs-full:FinanceCosts",),
    "depreciation": ("ifrs-full:DepreciationAndAmortisationExpense",),
    "total_assets": ("ifrs-full:Assets",),
    "current_assets": ("ifrs-full:CurrentAssets",),
    "total_liabilities": ("ifrs-full:Liabilities",),
    "current_liabilities": ("ifrs-full:CurrentLiabilities",),
    "equity": ("ifrs-full:EquityAttributableToOwnersOfParent", "ifrs-full:Equity"),
    "total_equity_with_minorities": ("ifrs-full:Equity",),
    "retained_earnings": ("ifrs-full:RetainedEarnings",),
    "cash": ("ifrs-full:CashAndCashEquivalents",),
    "cash_strict": ("ifrs-full:CashAndCashEquivalents",),
    "net_ppe": ("ifrs-full:PropertyPlantAndEquipment",),
    "receivables": ("ifrs-full:TradeAndOtherCurrentReceivables",),
    "operating_cash_flow": ("ifrs-full:CashFlowsFromUsedInOperatingActivities",),
    "capex": ("ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",),
    "dividends_paid": ("ifrs-full:DividendsPaidClassifiedAsFinancingActivities",),
}

# Partidas que no son dinero y no se convierten de moneda.
NON_MONETARY = {*CONCEPTS["shares"], *CONCEPTS["tax_rate"]}


@dataclass
class Financials:
    """Cuentas anuales: {fecha de cierre: {partida: valor}}. Años ordenados del más reciente."""

    by_year: dict[date, dict[str, float]] = field(default_factory=dict)
    concepts: dict[str, tuple[str, ...]] = field(default_factory=lambda: CONCEPTS)

    @property
    def years(self) -> list[date]:
        return sorted(self.by_year, reverse=True)

    def get(self, concept: str, year: date | None) -> float | None:
        if year is None or year not in self.by_year:
            return None
        items = self.by_year[year]
        for name in self.concepts.get(concept, ()):
            if name in items:
                return items[name]
        return None

    def latest(self, concept: str, offset: int = 0) -> float | None:
        """Valor del año más reciente (offset=1: el anterior, etc.)."""
        years = self.years
        return self.get(concept, years[offset]) if len(years) > offset else None

    def converted(self, rate: float) -> "Financials":
        """Copia con las partidas de dinero multiplicadas por `rate` (p. ej. de MXN a EUR)."""
        if rate == 1:
            return self
        return Financials(
            {
                y: {k: v if k in NON_MONETARY else v * rate for k, v in items.items()}
                for y, items in self.by_year.items()
            },
            self.concepts,
        )

    def on_or_near(self, concept: str, day: date, tolerance_days: int = 10) -> float | None:
        """Valor del ejercicio que cierra en `day` (con unos días de margen entre fuentes)."""
        for y in self.by_year:
            if abs((y - day).days) <= tolerance_days:
                return self.get(concept, y)
        return None

    def series(self, concept: str) -> list[tuple[date, float]]:
        """Histórico del concepto, del año más antiguo al más reciente."""
        return [(y, v) for y in sorted(self.by_year) if (v := self.get(concept, y)) is not None]
