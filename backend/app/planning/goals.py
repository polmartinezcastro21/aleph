"""Objetivos de ahorro: "quiero 20.000 € en 2030". ¿Cuánto tengo que aportar y voy bien?

Cuentas con interés compuesto mes a mes. La rentabilidad esperada es una suposición (por
defecto un 5 % al año, prudente para una cartera mayoritariamente de bolsa) y la volatilidad
da un caso malo y uno bueno: no es una predicción, es un rango razonable.
"""

import math
from dataclasses import dataclass
from datetime import date


def months_between(start: date, end: date) -> int:
    return max((end.year - start.year) * 12 + end.month - start.month, 0)


def future_value(current: float, monthly: float, months: int, annual_return: float) -> float:
    """Lo que habrá dentro de `months` meses aportando `monthly` cada mes."""
    i = (1 + annual_return) ** (1 / 12) - 1
    if abs(i) < 1e-12:
        return current + monthly * months
    growth = (1 + i) ** months
    return current * growth + monthly * (growth - 1) / i


def required_monthly(current: float, target: float, months: int, annual_return: float) -> float:
    """Aportación mensual necesaria para llegar al objetivo (0 si ya se llega sin aportar)."""
    if months <= 0:
        return max(target - current, 0.0)
    i = (1 + annual_return) ** (1 / 12) - 1
    growth = (1 + i) ** months
    missing = target - current * growth
    if missing <= 0:
        return 0.0
    return missing * i / (growth - 1) if abs(i) > 1e-12 else missing / months


@dataclass
class GoalStatus:
    months_left: int
    current: float
    progress: float  # parte del objetivo que ya tienes (0-1)
    required_monthly: float
    pace_monthly: float  # lo que vienes aportando (o lo que has planeado)
    projected: float  # dónde llegarías a ese ritmo, en el caso normal
    projected_bad: float
    projected_good: float
    on_track: bool
    reached: bool


def goal_status(
    target: float,
    target_date: date,
    current: float,
    pace_monthly: float,
    today: date,
    annual_return: float = 0.05,
    volatility: float = 0.12,
) -> GoalStatus:
    months = months_between(today, target_date)
    years = max(months / 12, 1 / 12)
    # Caso malo y bueno: la rentabilidad media de esos años, una desviación arriba o abajo.
    spread = volatility / math.sqrt(years)
    projected = future_value(current, pace_monthly, months, annual_return)
    return GoalStatus(
        months_left=months,
        current=current,
        progress=min(current / target, 1.0) if target > 0 else 1.0,
        required_monthly=required_monthly(current, target, months, annual_return),
        pace_monthly=pace_monthly,
        projected=projected,
        projected_bad=future_value(current, pace_monthly, months, annual_return - spread),
        projected_good=future_value(current, pace_monthly, months, annual_return + spread),
        on_track=projected >= target,
        reached=current >= target,
    )
