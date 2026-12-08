"""Fiabilidad: ¿podemos creernos los datos y los cálculos de una empresa?

Tres tipos de comprobación:
1. Coherencia interna de las cuentas (un balance tiene que cuadrar, la caja libre es flujo
   operativo menos inversión, etc.). Si no cuadra, la fuente tiene un error.
2. Contraste con las cifras que publica el proveedor de datos. Diferencias grandes indican
   un error o una definición distinta (últimos 12 meses frente a último año cerrado, moneda...).
3. Señales de alerta contable (Beneish M-score).
"""

from dataclasses import dataclass
from datetime import date

from app.analysis.financials import Financials
from app.analysis.metrics import Criterion, ScoreResult, _div


@dataclass
class Check:
    name: str
    status: str  # "ok", "aviso", "error", "sin_dato"
    ours: float | None
    theirs: float | None
    detail: str


def _rel_diff(a: float | None, b: float | None) -> float | None:
    if a is None or b is None:
        return None
    base = max(abs(a), abs(b))
    return abs(a - b) / base if base else 0.0


def _status(diff: float | None, ok: float, warn: float) -> str:
    if diff is None:
        return "sin_dato"
    return "ok" if diff <= ok else "aviso" if diff <= warn else "error"


def internal_checks(f: Financials, market_cap: float | None, price: float | None) -> list[Check]:
    """Comprobaciones de que las cuentas del último año son coherentes entre sí."""
    g = f.latest
    checks = []

    # Activo = pasivo + patrimonio (incluidos los socios minoritarios)
    assets = g("total_assets")
    equity = g("total_equity_with_minorities") or g("equity")
    liabilities = g("total_liabilities")
    other_side = liabilities + equity if liabilities is not None and equity is not None else None
    diff = _rel_diff(assets, other_side)
    checks.append(
        Check(
            "El balance cuadra (activo = pasivo + patrimonio)",
            _status(diff, 0.01, 0.05),
            assets,
            other_side,
            "Si no cuadra, falta o sobra alguna partida en los datos",
        )
    )

    # Caja libre = flujo operativo + capex (el capex viene en negativo)
    cfo, capex, fcf = g("operating_cash_flow"), g("capex"), g("free_cash_flow")
    computed = cfo + capex if cfo is not None and capex is not None else None
    diff = _rel_diff(fcf, computed)
    checks.append(
        Check(
            "Caja libre = flujo operativo - inversión",
            _status(diff, 0.02, 0.10),
            computed,
            fcf,
            "Comprueba que el flujo de caja está completo",
        )
    )

    # Capitalización ≈ precio × acciones
    # Último número de acciones conocido (a veces falta en el último ejercicio).
    shares_year = next((y for y in f.years if f.get("shares", y)), None)
    shares = f.get("shares", shares_year)
    implied = price * shares if price is not None and shares is not None else None
    diff = _rel_diff(market_cap, implied)
    status = _status(diff, 0.10, 0.30)
    detail = (
        "Una diferencia grande suele indicar varias clases de acciones, una "
        "ampliación reciente o un error en el número de acciones"
    )
    if shares_year is not None and shares_year != f.years[0]:
        # Con un número de acciones antiguo, una diferencia puede deberse a una ampliación.
        status = status.replace("error", "aviso")
        detail = f"Número de acciones de {shares_year.year} (el último disponible). " + detail
    checks.append(
        Check("Capitalización ≈ precio × número de acciones", status, market_cap, implied, detail)
    )

    # Años consecutivos sin huecos
    years = sorted(f.years)
    gaps = [b.year - a.year for a, b in zip(years, years[1:], strict=False) if b.year - a.year > 1]
    checks.append(
        Check(
            "Años de cuentas seguidos, sin huecos",
            "sin_dato" if len(years) < 2 else "aviso" if gaps else "ok",
            float(len(years)),
            None,
            "Faltan ejercicios intermedios" if gaps else f"{len(years)} ejercicios",
        )
    )
    return checks


def provider_checks(
    f: Financials, metrics: dict[str, float | None], reported: dict[str, float | None]
) -> list[Check]:
    """Contraste de nuestros cálculos (último año cerrado) con los del proveedor (12 meses).

    `f` son las cuentas en su moneda original: el proveedor da los importes en esa moneda.
    """
    pairs = [
        ("Ventas", f.latest("revenue"), reported.get("reported_revenue"), 0.10, 0.30),
        ("EBITDA", f.latest("ebitda"), reported.get("reported_ebitda"), 0.15, 0.40),
        ("Margen neto", metrics.get("net_margin"), reported.get("reported_net_margin"), 0.15, 0.50),
        (
            "Margen operativo",
            metrics.get("operating_margin"),
            reported.get("reported_operating_margin"),
            0.15,
            0.50,
        ),
        ("ROE", metrics.get("roe"), reported.get("reported_roe"), 0.20, 0.50),
        (
            "Deuda / patrimonio",
            metrics.get("debt_to_equity"),
            _div(reported.get("reported_debt_to_equity"), 100.0),
            0.15,
            0.40,
        ),
        ("Deuda total", f.latest("total_debt"), reported.get("reported_total_debt"), 0.10, 0.30),
        (
            "Caja libre",
            f.latest("free_cash_flow"),
            reported.get("reported_free_cashflow"),
            0.25,
            0.60,
        ),
    ]
    checks = []
    for name, ours, theirs, ok, warn in pairs:
        diff = _rel_diff(ours, theirs)
        # Comparamos periodos distintos (último año cerrado frente a últimos 12 meses), así que
        # una diferencia grande es solo un aviso. Es error si una fuente dice beneficio y la otra
        # pérdida, salvo que las cifras sean casi cero (márgenes por debajo del 1 %).
        tiny = name.startswith(("Margen", "ROE")) and max(abs(ours or 0), abs(theirs or 0)) < 0.01
        opposite = ours and theirs and (ours > 0) != (theirs > 0) and not tiny
        status = "error" if opposite else _status(diff, ok, warn).replace("error", "aviso")
        detail = "" if diff is None else f"diferencia del {diff:.0%}"
        if opposite:
            detail += " · una fuente da beneficio y la otra pérdida"
        checks.append(Check(name, status, ours, theirs, detail))
    return checks


CROSS_SOURCE_CONCEPTS = [
    ("revenue", "Ventas"),
    ("operating_income", "Beneficio operativo"),
    ("net_income", "Beneficio neto"),
    ("total_assets", "Activos totales"),
    ("total_liabilities", "Pasivos totales"),
    ("equity", "Patrimonio"),
    ("cash_strict", "Caja"),
    ("operating_cash_flow", "Flujo de caja operativo"),
    ("retained_earnings", "Beneficios retenidos"),
]


def cross_source_checks(yahoo: Financials, official: Financials) -> tuple[list[Check], date | None]:
    """Compara Yahoo con el informe anual oficial (ESEF) en el último ejercicio común.

    Las dos fuentes deberían dar exactamente la misma cifra: ambas salen de las mismas cuentas.
    Una diferencia indica un error de una de ellas o que clasifican la partida de otra forma.
    """
    common = [y for y in yahoo.years if any(abs((y - o).days) <= 10 for o in official.years)]
    # La segunda fuente también puede fallar (informes mal etiquetados): se usa el ejercicio
    # más reciente cuyo balance oficial cuadre.
    common = [y for y in common if official_balance_ok(official, y)]
    if not common:
        return [], None
    year = common[0]  # el más reciente
    checks = []
    for concept, label in CROSS_SOURCE_CONCEPTS:
        ours = yahoo.get(concept, year)
        theirs = official.on_or_near(concept, year)
        diff = _rel_diff(ours, theirs)
        status = (
            "error" if ours and theirs and (ours > 0) != (theirs > 0) else _status(diff, 0.02, 0.10)
        )
        detail = (
            "" if diff is None else ("idénticas" if diff < 0.0005 else f"diferencia del {diff:.1%}")
        )
        if concept == "retained_earnings" and status == "error":
            detail += " · en cuentas españolas suele deberse a las reservas"
        if concept == "operating_income" and status == "error" and (ours > 0) == (theirs > 0):
            # Yahoo usa un beneficio operativo "normalizado" (sin deterioros ni ventas de
            # activos); el informe, el de las normas IFRS. Es una definición distinta, no un error.
            status = "aviso"
            detail += " · definiciones distintas (Yahoo lo «normaliza»)"
        checks.append(Check(label, status, ours, theirs, detail))
    return checks, year


def official_balance_ok(official: Financials, year: date) -> bool:
    """¿Cuadra el balance del informe oficial (activo = pasivo + patrimonio total)?

    Si falta alguna partida no se puede comprobar y se da por bueno.
    """
    assets = official.on_or_near("total_assets", year)
    liabilities = official.on_or_near("total_liabilities", year)
    equity = official.on_or_near("total_equity_with_minorities", year)
    if assets is None or liabilities is None or equity is None:
        return True
    diff = _rel_diff(assets, liabilities + equity)
    return diff is not None and diff <= 0.02


def with_official_retained_earnings(yahoo: Financials, official: Financials) -> Financials:
    """Copia de las cuentas de Yahoo con los beneficios retenidos del informe oficial.

    Yahoo suele dejar fuera las reservas en cuentas españolas; el informe oficial las incluye.
    """
    by_year = {}
    replaced = False
    for y, items in yahoo.by_year.items():
        if not official_balance_ok(official, y):
            by_year[y] = items
            continue
        official_value = official.on_or_near("retained_earnings", y)
        if official_value is not None:
            items = {
                **items,
                **{name: official_value for name in yahoo.concepts["retained_earnings"]},
            }
            replaced = True
        by_year[y] = items
    return Financials(by_year, yahoo.concepts) if replaced else yahoo


def reliability_summary(checks: list[Check]) -> dict:
    counted = [c for c in checks if c.status != "sin_dato"]
    errors = sum(c.status == "error" for c in counted)
    warnings = sum(c.status == "aviso" for c in counted)
    level = (
        "sin datos"
        if not counted
        else "baja"
        if errors >= 2
        else "media"
        if errors or warnings >= 2
        else "alta"
    )
    return {"checked": len(counted), "errors": errors, "warnings": warnings, "level": level}


FINANCIAL_SECTORS = {"Financial Services", "Real Estate"}


def beneish(f: Financials, sector: str | None) -> ScoreResult:
    """Beneish M-score (8 variables): probabilidad de que la empresa maquille sus beneficios.

    M > -1,78 → posible manipulación. Es una señal para investigar, no una prueba: muchas
    empresas que crecen muy rápido o cambian de negocio también dan valores altos.
    """
    if sector in FINANCIAL_SECTORS:
        return ScoreResult(None, 0, 0, note="No aplicable a bancos, seguros e inmobiliarias")
    g = f.latest

    def ratio(concept_a, concept_b, offset):
        return _div(g(concept_a, offset), g(concept_b, offset))

    def gross_margin(o):
        rev, cost = g("revenue", o), g("cost_of_revenue", o)
        if rev and cost is not None:
            return (rev - cost) / rev
        return ratio("gross_profit", "revenue", o)

    def asset_quality(o):
        ta, ca, ppe = g("total_assets", o), g("current_assets", o), g("net_ppe", o)
        return 1 - (ca + ppe) / ta if ta and ca is not None and ppe is not None else None

    def dep_rate(o):
        dep, ppe = g("depreciation", o), g("net_ppe", o)
        return dep / (dep + ppe) if dep is not None and ppe is not None and dep + ppe else None

    def leverage(o):
        cl, ltd, ta = (
            g("current_liabilities", o),
            g("long_term_debt", o) or 0.0,
            g("total_assets", o),
        )
        return (cl + ltd) / ta if cl is not None and ta else None

    variables = {
        "DSRI": (
            "Cobro a clientes (cuentas por cobrar / ventas)",
            0.92,
            _div(ratio("receivables", "revenue", 0), ratio("receivables", "revenue", 1)),
        ),
        "GMI": ("Deterioro del margen bruto", 0.528, _div(gross_margin(1), gross_margin(0))),
        "AQI": ("Calidad de los activos", 0.404, _div(asset_quality(0), asset_quality(1))),
        "SGI": ("Crecimiento de ventas", 0.892, _div(g("revenue"), g("revenue", 1))),
        "DEPI": ("Ritmo de amortización", 0.115, _div(dep_rate(1), dep_rate(0))),
        "SGAI": (
            "Gastos generales / ventas",
            -0.172,
            _div(ratio("sga", "revenue", 0), ratio("sga", "revenue", 1)),
        ),
        "LVGI": ("Endeudamiento", -0.327, _div(leverage(0), leverage(1))),
        "TATA": (
            "Beneficio no respaldado por caja (devengos)",
            4.679,
            _div(_sub(g("net_income"), g("operating_cash_flow")), g("total_assets")),
        ),
    }
    criteria = [
        Criterion(
            f"{k}: {label}",
            None if v is None else True,
            "sin dato" if v is None else f"{v:.3f} × {w}",
        )
        for k, (label, w, v) in variables.items()
    ]
    available = [v for _, _, v in variables.values() if v is not None]
    # Se toleran como mucho 2 variables sin dato (se sustituyen por 1, el valor "neutro",
    # salvo TATA, cuyo neutro es 0). Con más huecos, el resultado no sería fiable.
    if len(available) < 6:
        return ScoreResult(None, 0, len(available), criteria, note="Faltan datos para calcularlo")
    m = -4.84 + sum(
        w * (v if v is not None else (0.0 if k == "TATA" else 1.0))
        for k, (_, w, v) in variables.items()
    )
    zone = "posible manipulación" if m > -1.78 else "sin señales"
    note = None if len(available) == 8 else f"Calculado con {len(available)} de 8 variables"
    return ScoreResult(m, 0, len(available), criteria, zone, note)


def _sub(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else a - b
