"""Base del ahorro del IRPF: compensación de pérdidas, escala y cuota estimada.

En el IRPF las inversiones van a la "base del ahorro", que tributa aparte del sueldo. Tiene
dos cajones:
- Ganancias y pérdidas patrimoniales (GP): lo que se gana o pierde al vender.
- Rendimientos del capital mobiliario (RCM): dividendos e intereses.
Si un cajón sale negativo, compensa hasta el 25 % del positivo del otro. Lo que no se pueda
compensar se arrastra a los 4 años siguientes.
"""

from dataclasses import dataclass, field

EPS = 1e-9
CARRY_YEARS = 4
CROSS_LIMIT = 0.25

# Escala de la base del ahorro (estatal + autonómica), por año: (hasta, tipo).
SCALES: list[tuple[int, list[tuple[float, float]]]] = [
    (2015, [(6_000, 0.195), (50_000, 0.215), (float("inf"), 0.235)]),
    (2016, [(6_000, 0.19), (50_000, 0.21), (float("inf"), 0.23)]),
    (2021, [(6_000, 0.19), (50_000, 0.21), (200_000, 0.23), (float("inf"), 0.26)]),
    (
        2023,
        [(6_000, 0.19), (50_000, 0.21), (200_000, 0.23), (300_000, 0.27), (float("inf"), 0.28)],
    ),
    (
        2025,
        [(6_000, 0.19), (50_000, 0.21), (200_000, 0.23), (300_000, 0.27), (float("inf"), 0.30)],
    ),
]


def scale_for(year: int) -> list[tuple[float, float]]:
    """Escala vigente ese año (la última conocida si el año es posterior)."""
    chosen = SCALES[0][1]
    for since, scale in SCALES:
        if year >= since:
            chosen = scale
    return chosen


def tax_on(base: float, year: int) -> float:
    """Cuota de la base del ahorro aplicando la escala por tramos."""
    tax, lower = 0.0, 0.0
    for upper, rate in scale_for(year):
        if base <= lower:
            break
        tax += (min(base, upper) - lower) * rate
        lower = upper
    return tax


@dataclass
class Carry:
    """Saldo negativo pendiente de compensar en años siguientes."""

    year: int  # año en que se generó
    bucket: str  # "gp" o "rcm"
    amount: float  # lo que queda (positivo)


@dataclass
class YearInput:
    year: int
    gains: float  # suma de ganancias y pérdidas declarables del año (GP)
    dividends: float  # dividendos netos de gastos (RCM)
    withholding_es: float = 0.0  # retenciones españolas (se restan enteras)
    withholding_foreign: float = 0.0  # impuestos pagados fuera (deducción por doble imposición)
    foreign_income: float = 0.0  # dividendos extranjeros (límite de la deducción)


@dataclass
class YearResult:
    year: int
    gains: float
    dividends: float
    cross_compensation: float  # lo compensado entre cajones este año
    carry_used: list[Carry]  # pérdidas de años anteriores usadas (amount = lo usado)
    carry_expired: list[Carry]
    gp_balance: float  # saldo de GP tras compensar
    rcm_balance: float
    base: float
    tax: float  # cuota íntegra
    double_taxation: float  # deducción por doble imposición internacional
    withholding_es: float
    to_pay: float  # cuota − deducción − retenciones (negativo: a devolver por esta parte)
    marginal_rate: float  # tipo del último tramo alcanzado
    carry_out: list[Carry] = field(default_factory=list)  # pendiente para años siguientes


def marginal_rate(base: float, year: int) -> float:
    """Tipo del tramo en el que cae el siguiente euro."""
    scale = scale_for(year)
    for upper, rate in scale:
        if base < upper:
            return rate
    return scale[-1][1]


def compute_years(inputs: list[YearInput], prior: list[Carry] | None = None) -> list[YearResult]:
    """Calcula cada año en orden, arrastrando las pérdidas pendientes.

    `prior`: pérdidas de años anteriores a la app que aún quedan por compensar."""
    results = []
    carries: list[Carry] = [Carry(c.year, c.bucket, c.amount) for c in prior or []]
    for inp in sorted(inputs, key=lambda i: i.year):
        gp, rcm = inp.gains, inp.dividends
        # Límites del 25 %: sobre el saldo positivo de cada cajón antes de compensar.
        cap_rcm = CROSS_LIMIT * max(rcm, 0.0)  # cuánto de RCM pueden comerse las pérdidas de GP
        cap_gp = CROSS_LIMIT * max(gp, 0.0)
        cross = 0.0
        if gp < 0 < rcm:
            use = min(-gp, cap_rcm)
            gp, rcm, cap_rcm, cross = gp + use, rcm - use, cap_rcm - use, use
        elif rcm < 0 < gp:
            use = min(-rcm, cap_gp)
            gp, rcm, cap_gp, cross = gp - use, rcm + use, cap_gp - use, use

        # Pérdidas de años anteriores: primero las más antiguas.
        expired = [c for c in carries if inp.year - c.year > CARRY_YEARS]
        carries = [c for c in carries if inp.year - c.year <= CARRY_YEARS]
        used: list[Carry] = []
        for c in sorted(carries, key=lambda c: c.year):
            if c.bucket == "gp":
                same = min(c.amount, max(gp, 0.0))
                gp -= same
                other = min(c.amount - same, cap_rcm, max(rcm, 0.0))
                rcm -= other
                cap_rcm -= other
            else:
                same = min(c.amount, max(rcm, 0.0))
                rcm -= same
                other = min(c.amount - same, cap_gp, max(gp, 0.0))
                gp -= other
                cap_gp -= other
            take = same + other
            if take > EPS:
                used.append(Carry(c.year, c.bucket, take))
                c.amount -= take
        carries = [c for c in carries if c.amount > EPS]
        if gp < -EPS:
            carries.append(Carry(inp.year, "gp", -gp))
        if rcm < -EPS:
            carries.append(Carry(inp.year, "rcm", -rcm))

        base = max(gp, 0.0) + max(rcm, 0.0)
        tax = tax_on(base, inp.year)
        # Doble imposición: se recupera lo pagado fuera, como mucho lo que pagaría aquí esa renta.
        avg_rate = tax / base if base > EPS else 0.0
        double = min(inp.withholding_foreign, max(inp.foreign_income, 0.0) * avg_rate)
        results.append(
            YearResult(
                year=inp.year,
                gains=inp.gains,
                dividends=inp.dividends,
                cross_compensation=cross,
                carry_used=used,
                carry_expired=expired,
                gp_balance=max(gp, 0.0) if gp > -EPS else gp,
                rcm_balance=max(rcm, 0.0) if rcm > -EPS else rcm,
                base=base,
                tax=tax,
                double_taxation=double,
                withholding_es=inp.withholding_es,
                to_pay=tax - double - inp.withholding_es,
                marginal_rate=marginal_rate(base, inp.year),
                carry_out=[Carry(c.year, c.bucket, c.amount) for c in carries],
            )
        )
    return results
