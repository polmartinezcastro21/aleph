"""Excel que se mantiene al día con todo: patrimonio, evolución, posiciones, operaciones,
impuestos por mes, gastos y objetivos.

Se regenera después de cada cambio (operaciones, importaciones) y en la actualización diaria.
Si el archivo está abierto en Excel no se puede sobrescribir: se avisa y se reintenta la
próxima vez.
"""

from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.expenses import service as expenses
from app.expenses import stats
from app.models import Portfolio, PortfolioKind, SavingsGoal, Transaction, User
from app.portfolio import service as portfolio_service
from app.portfolio.calc import daily_history
from app.tax import service as tax

EUR = '#,##0.00 "€"'
PCT = "0.00%"
HEADER = PatternFill("solid", fgColor="0E6F63")
TX_LABEL = {
    "buy": "Compra",
    "sell": "Venta",
    "dividend": "Dividendo",
    "transfer_out": "Traspaso (sale)",
    "transfer_in": "Traspaso (entra)",
}


def excel_path() -> Path:
    if settings.excel_path:
        return Path(settings.excel_path)
    return Path.home() / "Documents" / "Cartera" / "Cartera.xlsx"


def _sheet(wb: Workbook, title: str, headers: list[str], rows: list[list], formats: dict[int, str]):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEADER
        cell.alignment = Alignment(vertical="center")
    for r in rows:
        ws.append(r)
    for col, fmt in formats.items():
        for (cell,) in ws.iter_rows(min_row=2, min_col=col, max_col=col):
            cell.number_format = fmt
    for i, h in enumerate(headers, start=1):
        width = max([len(str(h))] + [len(str(r[i - 1])) for r in rows if i - 1 < len(r)])
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 10), 45)
    ws.freeze_panes = "A2"
    return ws


def month_ends(start: date, end: date) -> list[date]:
    """Último día de cada mes entre dos fechas, más el propio `end`."""
    out, y, m = [], start.year, start.month
    while (y, m) <= (end.year, end.month):
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        last = date.fromordinal(nxt.toordinal() - 1)
        out.append(min(last, end))
        y, m = nxt.year, nxt.month
    return out


def build(session: Session, user: User, today: date | None = None) -> Workbook:
    today = today or date.today()
    wb = Workbook()
    wb.remove(wb.active)
    portfolios = list(
        session.scalars(
            select(Portfolio).where(Portfolio.user_id == user.id).order_by(Portfolio.kind)
        )
    )
    real = [p for p in portfolios if p.kind == PortfolioKind.REAL]

    # --- Resumen ---
    summaries = {p.id: portfolio_service.summary(session, p, today) for p in portfolios}
    rows = []
    for p in portfolios:
        s = summaries[p.id]
        rows.append([
            p.name, "real" if p.kind == PortfolioKind.REAL else "práctica", s.value, s.invested,
            s.total_pnl, (s.total_pnl / s.invested) if s.invested > 0 else None, s.twr_annual,
            s.xirr, s.risk.view.risk_class if s.risk else None,
        ])  # fmt: skip
    total_value = sum(summaries[p.id].value for p in real)
    total_inv = sum(summaries[p.id].invested for p in real)
    rows.append(["TOTAL (carteras reales)", "", total_value, total_inv, total_value - total_inv,
                 (total_value - total_inv) / total_inv if total_inv > 0 else None, None, None,
                 None])  # fmt: skip
    ws = _sheet(
        wb, "Resumen",
        ["Cartera", "Tipo", "Valor", "Aportado", "Ganancia", "Ganancia %", "Rentab. anual (TWR)",
         "TIR anual", "Riesgo 1-7"],
        rows, {3: EUR, 4: EUR, 5: EUR, 6: PCT, 7: PCT, 8: PCT},
    )  # fmt: skip
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)
    ws.append([])
    ws.append([f"Actualizado el {today:%d/%m/%Y}. Se rehace solo después de cada cambio."])

    # --- Evolución mes a mes (carteras reales sumadas; si no hay, las de práctica) ---
    totals: dict[date, list[float]] = {}
    for p in real or portfolios:
        txs = portfolio_service.load_txs(session, p.id)
        if not txs:
            continue
        prices = portfolio_service.load_prices(session, {t.instrument_id for t in txs})
        hist = daily_history(txs, prices, today)
        by_day = {h.date: h for h in hist}
        days = sorted(by_day)
        for me in month_ends(days[0], today):
            last = max((d for d in days if d <= me), default=None)
            if last is None:
                continue
            h = by_day[last]
            t = totals.setdefault(me, [0.0, 0.0])
            t[0] += h.value
            t[1] += h.invested
    evo_rows = [[d, v, inv, v - inv] for d, (v, inv) in sorted(totals.items())]
    ws = _sheet(wb, "Evolución", ["Fin de mes", "Valor", "Aportado", "Ganancia"], evo_rows,
                {1: "dd/mm/yyyy", 2: EUR, 3: EUR, 4: EUR})  # fmt: skip
    if len(evo_rows) > 1:
        chart = LineChart()
        chart.title = "Cuánto tienes y cuánto has aportado"
        chart.height, chart.width = 9, 22
        data = Reference(ws, min_col=2, max_col=3, min_row=1, max_row=len(evo_rows) + 1)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=len(evo_rows) + 1))
        ws.add_chart(chart, "F2")

    # --- Posiciones ---
    pos_rows = []
    for p in portfolios:
        for v in summaries[p.id].positions:
            if v.quantity > 0:
                pos_rows.append([
                    p.name, v.instrument.name, v.instrument.isin or v.instrument.ticker,
                    v.quantity, v.last_price, v.market_value, v.cost_basis, v.unrealized_pnl,
                    v.unrealized_pct, v.weight,
                ])  # fmt: skip
    _sheet(wb, "Posiciones",
           ["Cartera", "Valor", "ISIN / ticker", "Participaciones", "Último precio", "Valor actual",
            "Coste", "Ganancia", "Ganancia %", "Peso"],
           pos_rows,
           {4: "0.0000", 5: "0.0000", 6: EUR, 7: EUR, 8: EUR, 9: PCT, 10: PCT})  # fmt: skip

    # --- Operaciones ---
    names = {p.id: p.name for p in portfolios}
    txs = session.scalars(
        select(Transaction)
        .where(Transaction.portfolio_id.in_(names))
        .order_by(Transaction.date.desc(), Transaction.id.desc())
    )
    _sheet(wb, "Operaciones",
           ["Fecha", "Cartera", "Tipo", "Valor", "Participaciones", "Precio", "Importe",
            "Comisiones", "Retención"],
           [[t.date, names[t.portfolio_id], TX_LABEL.get(t.type.value, t.type.value),
             t.instrument.name, float(t.quantity), float(t.price), float(t.quantity * t.price),
             float(t.fees), float(t.withholding or 0)] for t in txs],
           {1: "dd/mm/yyyy", 5: "0.0000", 6: "0.0000", 7: EUR, 8: EUR, 9: EUR})  # fmt: skip

    # --- Impuestos por mes ---
    try:
        rep = tax.report(session, user.id, today)
        months = tax.monthly_breakdown(rep)
        _sheet(wb, "Impuestos por mes",
               ["Mes", "Ventas: resultado declarable", "Dividendos (neto)", "Retenciones",
                "Acumulado del año (ventas + dividendos)", "Impuesto estimado acumulado"],
               [[m.month, m.gains, m.dividends, m.withholding, m.ytd_base_items, m.ytd_tax]
                for m in months],
               {2: EUR, 3: EUR, 4: EUR, 5: EUR, 6: EUR})  # fmt: skip
    except ValueError:
        pass  # operaciones incoherentes: se ve en la app

    # --- Gastos por mes ---
    movs = expenses.load_movs(session, user.id)
    if movs:
        mt = stats.monthly(movs)
        _sheet(wb, "Gastos por mes",
               ["Mes", "Ingresos", "Gastos", "Ahorro", "Tasa de ahorro", "Enviado a inversión"],
               [[k, t.income, t.expenses, t.savings, t.savings_rate, t.invested]
                for k, t in sorted(mt.items())],
               {2: EUR, 3: EUR, 4: EUR, 5: PCT, 6: EUR})  # fmt: skip

    # --- Objetivos ---
    goals = session.scalars(select(SavingsGoal).where(SavingsGoal.user_id == user.id))
    goal_rows = [[g.name, float(g.target_amount), g.target_date,
                  float(g.monthly_plan) if g.monthly_plan is not None else None]
                 for g in goals]  # fmt: skip
    if goal_rows:
        _sheet(wb, "Objetivos", ["Objetivo", "Cantidad", "Fecha", "Aportación prevista/mes"],
               goal_rows, {2: EUR, 3: "dd/mm/yyyy", 4: EUR})  # fmt: skip
    return wb


def export(session: Session, user: User, path: Path | None = None) -> Path:
    """Guarda el Excel. Lanza PermissionError si está abierto en Excel."""
    path = path or excel_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = build(session, user)
    tmp = path.with_suffix(".tmp.xlsx")
    wb.save(tmp)
    tmp.replace(path)  # de golpe: nunca queda un archivo a medias
    return path
