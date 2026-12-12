# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Conclusiones de una empresa: valor justo, nota de salud, copo de nieve, puntos fuertes y
débiles en frases y comparativa con sus rivales.

Todo sale de las métricas que ya calculamos. Los modelos son sencillos a propósito: se puede
seguir cada cálculo. Ninguna conclusión es una recomendación de compra o venta.
"""

import math
import statistics
from dataclasses import dataclass, field

from app.analysis import moat as moat_mod

DISCOUNT_RATE = 0.09  # rentabilidad que se le pide a una acción (coste del capital)
TERMINAL_GROWTH = 0.02  # crecimiento a muy largo plazo (similar a la inflación)
FINANCIAL_SECTORS = ("Financial Services", "Real Estate")  # el flujo de caja no sirve igual


def _ok(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def sector_medians(peers: list) -> dict[str, float]:
    """Mediana del sector de cada métrica (con al menos 3 empresas)."""
    out = {}
    keys = {k for p in peers for k in p.metrics}
    for k in keys:
        vals = [p.metrics[k] for p in peers if _ok(p.metrics.get(k))]
        if len(vals) >= 3:
            out[k] = statistics.median(vals)
    return out


# ---------- Valor justo ----------


@dataclass
class FairModel:
    key: str
    name: str
    value: float  # precio por acción según el modelo (en la moneda de la cotización)
    explanation: str


@dataclass
class FairValue:
    price: float | None
    models: list[FairModel] = field(default_factory=list)

    @property
    def value(self) -> float | None:
        return statistics.median(m.value for m in self.models) if self.models else None

    @property
    def low(self) -> float | None:
        return min(m.value for m in self.models) if self.models else None

    @property
    def high(self) -> float | None:
        return max(m.value for m in self.models) if self.models else None

    @property
    def upside(self) -> float | None:
        if self.value is None or not self.price:
            return None
        return self.value / self.price - 1

    @property
    def verdict(self) -> str | None:
        u = self.upside
        if u is None or len(self.models) < 2:
            return None
        if u > 0.2:
            return "infravalorada"
        if u < -0.2:
            return "sobrevalorada"
        return "cerca de su valor justo"


def dcf_equity(fcf: float, growth: float, years_high: int = 5, years_fade: int = 5) -> float:
    """Valor de hoy de los flujos de caja futuros: unos años creciendo, luego frenando, y un
    valor final que crece al ritmo de la inflación para siempre."""
    value, cash, g = 0.0, fcf, growth
    total = years_high + years_fade
    for t in range(1, total + 1):
        if t > years_high:  # el crecimiento baja poco a poco hasta el de largo plazo
            g = growth - (growth - TERMINAL_GROWTH) * (t - years_high) / years_fade
        cash *= 1 + g
        value += cash / (1 + DISCOUNT_RATE) ** t
    terminal = cash * (1 + TERMINAL_GROWTH) / (DISCOUNT_RATE - TERMINAL_GROWTH)
    return value + terminal / (1 + DISCOUNT_RATE) ** total


def fair_value(a, medians: dict[str, float]) -> FairValue:
    m = a.metrics
    price = float(a.snapshot.price) if a.snapshot and a.snapshot.price is not None else None
    fv = FairValue(price)
    mcap, pe, ev_ebitda = m.get("market_cap"), m.get("pe"), m.get("ev_to_ebitda")
    net_debt = m.get("net_debt") or 0.0
    sector = a.profile.sector if a.profile else None
    if not price or not mcap or mcap <= 0:
        return fv

    def add(key, name, equity, why):
        if _ok(equity) and equity > 0:
            fv.models.append(FairModel(key, name, price * equity / mcap, why))

    # 1. Flujos de caja descontados (no sirve para bancos e inmobiliarias).
    fcf = m.get("free_cash_flow")
    if _ok(fcf) and fcf > 0 and sector not in FINANCIAL_SECTORS:
        growth = min(max(m.get("revenue_cagr") or 0.03, 0.0), 0.12)
        add(
            "dcf",
            "Flujos de caja descontados",
            dcf_equity(fcf, growth),
            f"Su caja libre creciendo un {growth:.0%} al año, frenando después, descontada al "
            f"{DISCOUNT_RATE:.0%}.",
        )
    # 2. PER frente al de su propia historia.
    hist = a.valuation_vs_history.get("pe", {}) if a.valuation_vs_history else {}
    if _ok(pe) and pe > 0 and _ok(hist.get("median")):
        add(
            "pe_history",
            "PER de su historia",
            mcap * hist["median"] / pe,
            f"Si cotizara a su PER mediano de los últimos años ({hist['median']:.1f}).",
        )
    # 3. PER frente al de su sector.
    if _ok(pe) and pe > 0 and _ok(medians.get("pe")):
        add(
            "pe_sector",
            "PER de su sector",
            mcap * medians["pe"] / pe,
            f"Si cotizara al PER mediano de su sector ({medians['pe']:.1f}).",
        )
    # 4. EV/EBITDA frente al de su sector (tiene en cuenta la deuda).
    if _ok(ev_ebitda) and ev_ebitda > 0 and _ok(medians.get("ev_to_ebitda")):
        ebitda = (mcap + net_debt) / ev_ebitda
        add(
            "ev_sector",
            "EV/EBITDA de su sector",
            medians["ev_to_ebitda"] * ebitda - net_debt,
            f"Si toda la empresa (con su deuda) valiera {medians['ev_to_ebitda']:.1f} veces "
            "su EBITDA, como la mediana del sector.",
        )
    # 5. Precio objetivo de los analistas (si hay suficientes).
    snap = a.snapshot
    if snap and snap.target_mean is not None and (snap.analyst_count or 0) >= 3:
        fv.models.append(
            FairModel(
                "analysts",
                "Analistas",
                float(snap.target_mean),
                f"Precio objetivo medio de {snap.analyst_count} analistas.",
            )
        )
    return fv


# ---------- Comprobaciones: salud, copo de nieve y frases ----------


@dataclass
class Check:
    key: str
    axis: str  # value, future, past, health, dividend
    passed: bool | None  # None = sin datos
    label: str  # la comprobación, en positivo
    strength: str  # frase si se cumple
    weakness: str  # frase si no se cumple
    weight: int = 1  # importancia para elegir las frases destacadas


def _cmp(v, op, ref):
    if not _ok(v) or not _ok(ref):
        return None
    return v < ref if op == "<" else v > ref


def checks(a, medians: dict[str, float], fv: FairValue) -> list[Check]:
    m = a.metrics
    snap = a.snapshot
    hist = a.valuation_vs_history or {}
    sector = a.profile.sector if a.profile else None
    financial = sector in FINANCIAL_SECTORS
    nd_ebitda = m.get("net_debt_to_ebitda")
    net_cash = _ok(m.get("net_debt")) and m["net_debt"] < 0
    target_up = (
        float(snap.target_mean) / float(snap.price) - 1
        if snap and snap.target_mean and snap.price
        else None
    )
    payout = (
        m["dividend_yield"] / m["earnings_yield"]
        if _ok(m.get("dividend_yield")) and _ok(m.get("earnings_yield")) and m["earnings_yield"] > 0
        else None
    )
    altman = a.altman.zone if a.altman else None
    pio = a.piotroski.score if a.piotroski else None
    debt_ok = True if net_cash else (_cmp(nd_ebitda, "<", 2.0) if not financial else None)
    covered = (
        _cmp(m.get("fcf_yield"), ">", m.get("dividend_yield"))
        if (m.get("dividend_yield") or 0) > 0
        else None
    )
    # Neutral si está cerca de su valor justo: ni punto fuerte ni débil.
    up = fv.upside if len(fv.models) >= 2 else None
    fair_ok = None if up is None or -0.2 <= up <= 0.2 else up > 0.2
    C = Check
    out = [
        # Valoración
        C("pe_sector", "value", _cmp(m.get("pe"), "<", medians.get("pe")),
          "PER por debajo de su sector", "Cotiza a un PER más bajo que su sector.",
          "Cotiza a un PER más alto que su sector.", 2),
        C("pe_history", "value", _cmp(m.get("pe"), "<", hist.get("pe", {}).get("median")),
          "PER por debajo de su media histórica", "Está más barata que su media histórica.",
          "Está más cara que su media histórica.", 2),
        C("ev_sector", "value", _cmp(m.get("ev_to_ebitda"), "<", medians.get("ev_to_ebitda")),
          "EV/EBITDA por debajo de su sector", "Valorada por debajo del sector, deuda incluida.",
          "Valorada por encima del sector, deuda incluida."),
        C("fair_value", "value", fair_ok,
          "Más de un 20 % por debajo de su valor justo",
          "Cotiza claramente por debajo de nuestro valor justo.",
          "Cotiza claramente por encima de nuestro valor justo.", 3),
        C("fcf_yield", "value", _cmp(m.get("fcf_yield"), ">", 0.05),
          "Rentabilidad por flujo de caja superior al 5 %",
          "Genera mucha caja libre para lo que cuesta.",
          "Genera poca caja libre para lo que cuesta."),
        C("pb_sector", "value", _cmp(m.get("price_to_book"), "<", medians.get("price_to_book")),
          "Precio/valor contable por debajo de su sector",
          "Barata frente a su patrimonio, comparada con su sector.",
          "Cara frente a su patrimonio, comparada con su sector."),
        # Futuro
        C("target", "future", (target_up > 0.1) if target_up is not None else None,
          "Los analistas ven más de un 10 % de subida",
          "Los analistas ven margen de subida.", "Los analistas ven poco margen de subida.", 2),
        C("consensus", "future",
          (snap.recommendation_mean <= 2.5) if snap and snap.recommendation_mean else None,
          "Consenso de los analistas: comprar",
          "El consenso de los analistas es comprar.", "Los analistas no la recomiendan comprar."),
        C("rev_growth", "future", _cmp(m.get("revenue_growth"), ">", 0.05),
          "Ventas creciendo más de un 5 %", "Sus ventas crecen con fuerza.",
          "Sus ventas crecen poco o bajan.", 2),
        C("rev_vs_sector", "future",
          _cmp(m.get("revenue_growth"), ">", medians.get("revenue_growth")),
          "Crece más que su sector", "Crece más rápido que su sector.",
          "Crece más despacio que su sector."),
        C("ni_growth", "future", _cmp(m.get("net_income_growth"), ">", 0.05),
          "Beneficio creciendo más de un 5 %", "Su beneficio está creciendo.",
          "Su beneficio no crece."),
        C("no_dilution", "future", _cmp(m.get("share_dilution"), "<", 0.02),
          "No emite muchas acciones nuevas", "No diluye a sus accionistas.",
          "Está emitiendo acciones nuevas y diluye a sus accionistas."),
        # Pasado
        C("cagr", "past", _cmp(m.get("revenue_cagr"), ">", 0.05),
          "Ventas crecieron más de un 5 % anual", "Lleva años haciendo crecer sus ventas.",
          "Sus ventas apenas han crecido en los últimos años."),
        C("roe", "past", _cmp(m.get("roe"), ">", 0.15),
          "Rentabilidad sobre fondos propios (ROE) > 15 %",
          "Muy rentable para sus accionistas (ROE alto).",
          "Rentabilidad baja para sus accionistas (ROE)."),
        C("roic", "past", _cmp(m.get("roic"), ">", 0.10),
          "Rentabilidad sobre el capital (ROIC) > 10 %",
          "Saca mucho rendimiento del dinero que invierte (ROIC).",
          "Saca poco rendimiento del dinero que invierte (ROIC).", 2),
        C("margin_sector", "past", _cmp(m.get("net_margin"), ">", medians.get("net_margin")),
          "Margen por encima de su sector", "Tiene mejores márgenes que su sector.",
          "Tiene peores márgenes que su sector."),
        C("piotroski", "past", (pio >= 6) if pio is not None else None,
          "Piotroski de 6 o más", "Sus cuentas mejoran año a año (Piotroski alto).",
          "Sus cuentas no muestran mejoras claras (Piotroski bajo)."),
        C("momentum", "past", _cmp(m.get("return_12m"), ">", 0.0),
          "Sube en el último año", "Su cotización sube en el último año.",
          "Su cotización baja en el último año."),
        # Salud
        C("debt", "health", debt_ok,
          "Deuda neta menor que 2 veces su EBITDA",
          "Tiene más caja que deuda." if net_cash else "Su deuda es manejable.",
          "Está muy endeudada para lo que gana.", 3),
        C("coverage", "health", _cmp(m.get("interest_coverage"), ">", 5.0),
          "Paga sus intereses con holgura", "Cubre los intereses de su deuda con holgura.",
          "Le cuesta cubrir los intereses de su deuda.", 2),
        C("liquidity", "health", _cmp(m.get("current_ratio"), ">", 1.0) if not financial else None,
          "Más activos a corto plazo que deudas a corto",
          "Puede pagar sus deudas a corto plazo.", "Tiene poca liquidez a corto plazo."),
        C("leverage", "health", _cmp(m.get("debt_to_equity"), "<", 1.0) if not financial else None,
          "Deuda menor que su patrimonio", "Se financia más con capital propio que con deuda.",
          "Tiene más deuda que patrimonio."),
        C("cash_quality", "health",
          _cmp(m.get("fcf_to_net_income"), ">", 0.8) if not financial else None,
          "El beneficio se convierte en caja", "Su beneficio se convierte de verdad en caja.",
          "Su beneficio no se convierte en caja (cuidado con la calidad)."),
        C("altman", "health", altman.startswith("segura") if altman and not financial else None,
          "Altman en zona segura", "Riesgo de quiebra bajo (Altman).",
          "Altman indica riesgo financiero.", 2),
        # Dividendo
        C("pays", "dividend", _cmp(m.get("dividend_yield"), ">", 0.0),
          "Paga dividendo", "Reparte dividendo.", "No reparte dividendo."),
        C("yield2", "dividend", _cmp(m.get("dividend_yield"), ">", 0.02),
          "Dividendo superior al 2 %", "Su dividendo es atractivo.", "Su dividendo es bajo."),
        C("yield_sector", "dividend",
          _cmp(m.get("dividend_yield"), ">", medians.get("dividend_yield")),
          "Dividendo mayor que el de su sector", "Paga más dividendo que su sector.",
          "Paga menos dividendo que su sector."),
        C("yield4", "dividend", _cmp(m.get("dividend_yield"), ">", 0.04),
          "Dividendo superior al 4 %", "Su dividendo es alto.", "No tiene un dividendo alto."),
        C("covered_fcf", "dividend",
          covered,
          "El dividendo está cubierto por la caja",
          "Su caja libre cubre el dividendo.", "Paga más dividendo del que genera en caja.", 2),
        C("payout", "dividend", (payout < 0.8) if payout is not None else None,
          "Reparte menos del 80 % del beneficio",
          "Su dividendo es sostenible con su beneficio.",
          "Reparte casi todo o más de lo que gana."),
    ]  # fmt: skip
    # Bancos: su salud se mide con rentabilidad, eficiencia y colchón de capital (no con deuda
    # neta ni caja libre, que en un banco no significan lo mismo).
    if m.get("rote") is not None or m.get("cost_to_income") is not None:
        out += [
            C("bank_rote", "health", _cmp(m.get("rote"), ">", 0.10),
              "ROTE superior al 10 %", "Es un banco muy rentable (ROTE alto).",
              "Su rentabilidad como banco es baja (ROTE).", 2),
            C("bank_efficiency", "health", _cmp(m.get("cost_to_income"), "<", 0.55),
              "Eficiencia mejor del 55 %", "Es un banco eficiente: gasta poco por cada euro que ingresa.",
              "Es un banco caro de llevar (eficiencia alta).", 2),
            C("bank_capital", "health", _cmp(m.get("tangible_equity_ratio"), ">", 0.045),
              "Colchón de capital suficiente", "Tiene un buen colchón de capital.",
              "Su colchón de capital es justo.", 2),
            C("bank_nii", "future", _cmp(m.get("nii_growth"), ">", 0),
              "Gana más prestando que hace un año", "Su margen de intereses crece.",
              "Su margen de intereses baja."),
        ]  # fmt: skip
    return out


AXES = {
    "value": "Valoración",
    "future": "Futuro",
    "past": "Trayectoria",
    "health": "Salud",
    "dividend": "Dividendo",
}
HEALTH_LABELS = {5: "Excelente", 4: "Buena", 3: "Correcta", 2: "Débil", 1: "Preocupante"}


def snowflake(items: list[Check]) -> dict[str, dict]:
    """Cada eje, de 0 a 6: cuántas comprobaciones cumple (sobre las que tienen datos)."""
    out = {}
    for axis, label in AXES.items():
        own = [c for c in items if c.axis == axis]
        known = [c for c in own if c.passed is not None]
        passed = sum(1 for c in known if c.passed)
        # Con menos de 2 comprobaciones con datos no se puntúa (p. ej. la salud de un banco).
        score = round(6 * passed / len(known)) if len(known) >= 2 else None
        out[axis] = {"label": label, "score": score, "passed": passed, "known": len(known)}
    return out


def health_score(items: list[Check]) -> tuple[int | None, str | None]:
    """Nota de 1 a 5 con las comprobaciones de salud, trayectoria y futuro, ponderadas."""
    relevant = [c for c in items if c.axis in ("health", "past", "future") and c.passed is not None]
    if len(relevant) < 5:
        return None, None
    total = sum(c.weight for c in relevant)
    got = sum(c.weight for c in relevant if c.passed)
    score = max(1, min(5, round(1 + 4 * got / total)))
    return score, HEALTH_LABELS[score]


def highlights(items: list[Check], n: int = 4) -> tuple[list[str], list[str]]:
    """Las frases más importantes a favor y en contra."""
    good = sorted((c for c in items if c.passed), key=lambda c: -c.weight)
    bad = sorted((c for c in items if c.passed is False), key=lambda c: -c.weight)
    return [c.strength for c in good[:n]], [c.weakness for c in bad[:n]]


def closest_peers(a, peers: list, n: int = 5) -> list:
    """Las empresas del mismo sector de tamaño más parecido."""
    mcap = a.metrics.get("market_cap")
    others = [p for p in peers if p.instrument.id != a.instrument.id]
    if not mcap or mcap <= 0:
        return others[:n]

    def distance(p):
        pm = p.metrics.get("market_cap")
        return abs(math.log(pm / mcap)) if pm and pm > 0 else float("inf")

    return sorted(others, key=distance)[:n]


@dataclass
class Insights:
    fair: FairValue
    health: int | None
    health_label: str | None
    flake: dict
    strengths: list[str]
    weaknesses: list[str]
    items: list[Check]
    moat: "moat_mod.Moat | None" = None
    stars: "moat_mod.Stars | None" = None


def analyze(a, medians: dict[str, float]) -> Insights:
    fv = fair_value(a, medians)
    items = checks(a, medians, fv)
    score, label = health_score(items)
    # Lección de Nextil (dic-2026): con riesgo de quiebra (Altman) o patrimonio negativo, la
    # nota no puede pasar de «Débil» aunque otras comprobaciones salgan bien.
    fin = getattr(a, "financials", None)
    equity = fin.latest("equity") if fin else None
    altman = getattr(a, "altman", None)
    at_risk = bool(altman and (altman.zone or "").startswith("riesgo"))
    distressed = at_risk or (equity is not None and equity <= 0)
    if score is not None and distressed and score > 2:
        score, label = 2, HEALTH_LABELS[2]
    good, bad = highlights(items)
    sector = a.profile.sector if getattr(a, "profile", None) else None
    foso = moat_mod.moat(fin, sector) if fin else None
    rated = (
        moat_mod.rate(fv.price, fv.value, [m.value for m in fv.models], a.metrics, fin)
        if fin
        else None
    )
    return Insights(fv, score, label, snowflake(items), good, bad, items, foso, rated)
