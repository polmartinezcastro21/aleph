"""Herramientas que el asistente puede usar: consultas de SOLO LECTURA y simulaciones.

Ninguna herramienta cambia nada (no compra, no borra, no apunta operaciones). Cada una
devuelve un resumen pequeño y redondeado: al modelo le va mejor con pocos datos claros.
"""

import unicodedata
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis import service as analysis
from app.expenses import service as expenses
from app.expenses import stats
from app.funds import service as funds
from app.lab import service as lab
from app.models import Portfolio, PortfolioKind, User
from app.planning.goals import goal_status
from app.planning.simulate import Plan, monthly_returns, simulate
from app.portfolio import service as portfolio_service
from app.tax import service as tax

R = 2  # decimales


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return " ".join(t.split())


def _pct(v: float | None) -> str | None:
    return None if v is None else f"{v * 100:.1f} %"


def _portfolios(session: Session, user: User) -> list[Portfolio]:
    return list(session.scalars(select(Portfolio).where(Portfolio.user_id == user.id)))


# ---------- Herramientas ----------


def resumen_carteras(session: Session, user: User) -> dict:
    out = []
    for p in _portfolios(session, user):
        s = portfolio_service.summary(session, p)
        out.append(
            {
                "cartera": p.name,
                "tipo": "práctica" if p.kind == PortfolioKind.PRACTICE else "real",
                "valor_eur": round(s.value, R),
                "aportado_eur": round(s.invested, R),
                "ganancia_eur": round(s.total_pnl, R),
                "rentabilidad_anual_twr": _pct(s.twr_annual),
                "tir_anual": _pct(s.xirr),
                "riesgo_1_a_7": s.risk.view.risk_class if s.risk else None,
                "volatilidad": _pct(s.risk.view.volatility) if s.risk else None,
                "posiciones": [
                    {
                        "nombre": v.instrument.name,
                        "valor_eur": round(v.market_value, R),
                        "peso": _pct(v.weight),
                        "ganancia_eur": round(v.unrealized_pnl, R),
                    }
                    for v in s.positions
                    if v.quantity > 0
                ][:10],
            }
        )
    return {"carteras": out} if out else {"carteras": [], "nota": "No hay carteras todavía"}


def resumen_impuestos(session: Session, user: User, anio: int | None = None) -> dict:
    anio = anio or date.today().year
    r = tax.report(session, user.id)
    y = next((x for x in r.years if x.year == anio), None)
    if y is None:
        return {"anio": anio, "nota": "Ese año no hubo ventas ni dividendos en carteras reales"}
    return {
        "anio": anio,
        "ganancias_ventas_eur": round(y.gains, R),
        "dividendos_eur": round(y.dividends, R),
        "base_ahorro_eur": round(y.base, R),
        "cuota_estimada_eur": round(y.tax, R),
        "resultado_a_pagar_eur": round(y.to_pay, R),
        "tipo_marginal": _pct(y.marginal_rate),
        "perdidas_pendientes": [
            {"de_anio": c.year, "importe_eur": round(c.amount, R)} for c in y.carry_out
        ],
        "ventas": [
            {
                "fecha": d.date.isoformat(),
                "valor": r.instruments[d.instrument_id].name,
                "resultado_eur": round(d.gain, R),
                "declarable_eur": round(d.taxable, R),
            }
            for d in r.disposals
            if d.date.year == anio
        ][:15],
    }


def resumen_gastos(session: Session, user: User, mes: str | None = None) -> dict:
    mes = mes or stats.month_key(date.today())
    y, m = (int(x) for x in mes.split("-"))
    movs = expenses.load_movs(session, user.id, since=date(y, m, 1).replace(year=y - 1))
    if not movs:
        return {"nota": "No hay movimientos del banco importados"}
    totals = stats.monthly(movs)
    t = totals.get(mes, stats.MonthTotals(mes))
    cats = {c.id: c.name for c in expenses.ensure_categories(session, user.id)}
    by_cat = sorted(stats.by_category(movs, mes).items(), key=lambda kv: -kv[1])
    full = stats.previous_months(stats.month_key(date.today()), 6)
    return {
        "mes": mes,
        "ingresos_eur": round(t.income, R),
        "gastos_eur": round(t.expenses, R),
        "ahorro_eur": round(t.savings, R),
        "tasa_ahorro": _pct(t.savings_rate),
        "por_categoria_eur": {cats.get(k, "Sin categoría"): round(v, R) for k, v in by_cat[:10]},
        "ahorro_medio_mensual_6m_eur": (
            round(v, R) if (v := stats.savings_capacity(totals, full)) is not None else None
        ),
    }


def simular_inversion(
    session: Session,
    user: User,
    aportacion_mensual: float,
    anios: int,
    inicial: float = 0.0,
    parte_bolsa: float = 1.0,
) -> dict:
    """Montecarlo con la historia del MSCI World (o el índice más largo disponible)."""
    indices = lab.lab_indices(session)
    if not indices:
        return {"error": "No hay índices descargados para simular"}
    preferred = next((i for i in indices if "990100" in i["ticker"]), None)
    idx = preferred or max(indices, key=lambda i: i["years"])
    rets = monthly_returns(lab.index_series(session, idx["id"]))
    anios = max(1, min(int(anios), 50))
    plan = Plan(
        initial=max(inicial, 0),
        monthly=max(aportacion_mensual, 0),
        years=anios,
        equity_share=min(max(parte_bolsa, 0), 1),
        paths=2000,
    )
    r = simulate(rets, plan)
    final = {p: r.percentiles[p][-1] for p in r.percentiles}
    final_real = {p: r.percentiles_real[p][-1] for p in r.percentiles_real}
    low, mid, high = sorted(final)[0], 50, sorted(final)[-1]
    return {
        "historia_usada": f"{idx['name']} ({idx['years']} años)",
        "aportado_total_eur": round(r.contributed[-1], R),
        "caso_malo_eur": round(final[low], R),
        "caso_normal_eur": round(final[mid], R),
        "caso_bueno_eur": round(final[high], R),
        "caso_normal_en_euros_de_hoy": round(final_real[mid], R),
        "probabilidad_de_perder": _pct(r.prob_loss),
        "percentiles": f"malo = percentil {low}, bueno = percentil {high}",
    }


def simular_venta(session: Session, user: User, valor: str, participaciones: float) -> dict:
    rep = tax.report(session, user.id)
    wanted = _norm(valor)
    pos = next((p for p in rep.positions if wanted in _norm(p.instrument.name)), None)
    if pos is None:
        return {
            "error": "No encuentro ese valor en tus carteras reales",
            "valores": [p.instrument.name for p in rep.positions],
        }
    s = tax.simulate_sale(session, user.id, pos.instrument.id, min(participaciones, pos.quantity))
    return {
        "valor": pos.instrument.name,
        "participaciones": round(s.quantity, 4),
        "cobrarias_eur": round(s.disposal.proceeds, R),
        "coste_fiscal_eur": round(s.disposal.cost, R),
        "ganancia_eur": round(s.disposal.gain, R),
        "impuesto_extra_este_anio_eur": round(s.extra_tax, R),
        "perdida_aplazada_por_regla_dos_meses": s.blocked,
    }


def buscar_empresa(session: Session, user: User, nombre: str) -> dict:
    wanted = _norm(nombre)
    for code in ("es", "eu", "us"):
        for a in analysis.analyze_universe(session, code).values():
            inst = a.instrument
            if wanted in _norm(inst.name) or wanted == _norm(inst.ticker):
                return {
                    "empresa": inst.name,
                    "ticker": inst.ticker,
                    "mercado": {"es": "España", "eu": "Europa", "us": "EE. UU."}[code],
                    "sector": a.profile.sector if a.profile else None,
                    "puntuaciones_0_100": {
                        k: round(f.score) for k, f in a.factors.items() if f.score is not None
                    },
                    "metricas": {
                        k: round(v, 3)
                        for k, v in a.metrics.items()
                        if v is not None
                        and k
                        in (
                            "pe",
                            "dividend_yield",
                            "roe",
                            "net_debt_to_ebitda",
                            "revenue_growth",
                            "volatility_1y",
                            "return_12m",
                        )
                    },  # fmt: skip
                    "analistas": {k: v for k, v in a.analysts.items() if v is not None},
                    "riesgo_quiebra_altman": a.altman.zone,
                    "piotroski_0_9": a.piotroski.score,
                }
    return {"error": f"No encuentro «{nombre}» entre las empresas analizadas"}


def info_fondo(session: Session, user: User, nombre: str) -> dict:
    wanted = _norm(nombre)
    rows = funds.list_funds(session)
    matches = [f for f in rows if wanted in _norm(f["name"]) or wanted in _norm(f["isin"] or "")]
    if not matches:
        return {"error": "No encuentro ese fondo", "fondos": [f["name"] for f in rows][:30]}
    out = []
    for f in matches[:5]:
        m = f["metrics"]
        out.append(
            {
                "fondo": f["name"],
                "isin": f["isin"],
                "categoria": f["category_label"],
                "comision_ter": _pct(f["expense_ratio"]),
                "rentabilidad_1a": _pct(m.get("return_1y")),
                "rentabilidad_anual_3a": _pct(m.get("return_3y")),
                "rentabilidad_anual_5a": _pct(m.get("return_5y")),
                "volatilidad_3a": _pct(m.get("volatility_3y")),
                "riesgo_1_a_7": m.get("risk_class"),
                "peor_caida": _pct(m.get("max_drawdown")),
                "coste_real_frente_al_indice": _pct(m.get("tracking_difference")),
            }
        )
    return {"fondos": out}


def objetivo_ahorro(session: Session, user: User, cantidad: float, fecha: str) -> dict:
    target_date = date.fromisoformat(fecha)
    current = sum(
        portfolio_service.summary(session, p).value
        for p in _portfolios(session, user)
        if p.kind == PortfolioKind.REAL
    )
    st = goal_status(cantidad, target_date, current, 0.0, date.today())
    return {
        "objetivo_eur": cantidad,
        "fecha": fecha,
        "ya_tienes_eur": round(current, R),
        "meses": st.months_left,
        "aportacion_mensual_necesaria_eur": round(st.required_monthly, R),
        "suponiendo_rentabilidad_anual": "5 %",
    }


# ---------- Descripción para el modelo (formato de herramientas de Ollama) ----------


def _tool(name: str, description: str, props: dict, required: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": props, "required": required},
        },
    }


TOOLS = {
    "resumen_carteras": resumen_carteras,
    "resumen_impuestos": resumen_impuestos,
    "resumen_gastos": resumen_gastos,
    "simular_inversion": simular_inversion,
    "simular_venta": simular_venta,
    "buscar_empresa": buscar_empresa,
    "info_fondo": info_fondo,
    "objetivo_ahorro": objetivo_ahorro,
}

TOOL_SPECS = [
    _tool(
        "resumen_carteras",
        "Valor, rentabilidad, riesgo y posiciones de las carteras del usuario.",
        {},
        [],
    ),  # noqa: E501
    _tool(
        "resumen_impuestos",
        "Lo que las inversiones suman a la declaración de la renta (IRPF) de un año.",
        {"anio": {"type": "integer", "description": "Año, p. ej. 2025"}},
        [],
    ),
    _tool(
        "resumen_gastos",
        "Ingresos, gastos, ahorro y gasto por categoría de un mes (extracto del banco).",
        {"mes": {"type": "string", "description": "Mes en formato AAAA-MM"}},
        [],
    ),
    _tool(
        "simular_inversion",
        "Simula cuánto dinero habría al invertir cada mes durante unos años (Montecarlo con "
        "historia real de la bolsa mundial). Da un caso malo, uno normal y uno bueno.",
        {
            "aportacion_mensual": {"type": "number", "description": "Euros al mes"},
            "anios": {"type": "integer", "description": "Años de inversión"},
            "inicial": {"type": "number", "description": "Euros al empezar (opcional)"},
            "parte_bolsa": {
                "type": "number",
                "description": "Parte en bolsa de 0 a 1; el resto en bonos",
            },  # noqa: E501
        },
        ["aportacion_mensual", "anios"],
    ),
    _tool(
        "simular_venta",
        "Cuánto se ganaría y cuántos impuestos se pagarían vendiendo hoy un valor de las "
        "carteras reales (FIFO, regla de los dos meses).",
        {
            "valor": {"type": "string", "description": "Nombre (o parte) del fondo o acción"},
            "participaciones": {"type": "number", "description": "Cuántas vender"},
        },
        ["valor", "participaciones"],
    ),
    _tool(
        "buscar_empresa",
        "Datos de análisis de una empresa cotizada (España, Europa o EE. UU.): puntuaciones, "
        "métricas, analistas y riesgos.",
        {"nombre": {"type": "string", "description": "Nombre o ticker de la empresa"}},
        ["nombre"],
    ),
    _tool(
        "info_fondo",
        "Datos de un fondo indexado o ETF: comisión, rentabilidad, volatilidad, riesgo y coste "
        "real frente a su índice.",
        {"nombre": {"type": "string", "description": "Nombre, gestora o ISIN"}},
        ["nombre"],
    ),
    _tool(
        "objetivo_ahorro",
        "Cuánto hay que aportar al mes para llegar a una cantidad en una fecha.",
        {
            "cantidad": {"type": "number", "description": "Euros objetivo"},
            "fecha": {"type": "string", "description": "Fecha AAAA-MM-DD"},
        },
        ["cantidad", "fecha"],
    ),
]
