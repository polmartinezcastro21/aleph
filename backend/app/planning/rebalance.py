"""Cómo repartir una aportación para acercarse al reparto objetivo.

Por defecto NO se vende nada: en España vender tributa (y en fondos se puede traspasar sin
tributar, pero eso es otra operación). Con el dinero nuevo se compra primero lo que esté por
debajo de su objetivo. Si sobra, se reparte según los pesos objetivo.
"""

from dataclasses import dataclass

EPS = 1e-9


@dataclass(frozen=True)
class Holding:
    instrument_id: int
    value: float  # valor actual en euros
    target: float  # peso objetivo, en tanto por uno (0,7 = 70 %)


@dataclass
class Move:
    instrument_id: int
    amount: float  # euros a comprar (+) o vender (-)
    value_before: float
    value_after: float
    weight_before: float
    weight_after: float
    target: float


def drift(holdings: list[Holding]) -> dict[int, float]:
    """Diferencia entre el peso actual y el objetivo (en tanto por uno; + = te sobra peso)."""
    total = sum(h.value for h in holdings)
    if total <= EPS:
        return {h.instrument_id: -h.target for h in holdings}
    return {h.instrument_id: h.value / total - h.target for h in holdings}


def plan_contribution(
    holdings: list[Holding], amount: float, allow_sells: bool = False
) -> list[Move]:
    """Compras (y, si se permite, ventas) para acercarse al objetivo con `amount` euros nuevos."""
    targets = sum(h.target for h in holdings)
    if holdings and abs(targets - 1) > 0.001:
        raise ValueError(f"El reparto objetivo suma {targets:.1%}, debe sumar 100 %")
    total_after = sum(h.value for h in holdings) + amount
    ideal = {h.instrument_id: total_after * h.target for h in holdings}

    if allow_sells:
        # Rebalanceo completo: cada uno queda exactamente en su objetivo.
        amounts = {h.instrument_id: ideal[h.instrument_id] - h.value for h in holdings}
    else:
        if amount < 0:
            raise ValueError("Sin ventas, la aportación no puede ser negativa")
        gaps = {h.instrument_id: max(ideal[h.instrument_id] - h.value, 0.0) for h in holdings}
        total_gap = sum(gaps.values())
        if total_gap <= EPS:
            amounts = {h.instrument_id: amount * h.target for h in holdings}
        elif total_gap <= amount:
            # Se cubren todos los huecos y lo que sobra se reparte según el objetivo.
            extra = amount - total_gap
            amounts = {h.instrument_id: gaps[h.instrument_id] + extra * h.target for h in holdings}
        else:
            # No llega para todo: se reparte en proporción a lo que le falta a cada uno.
            amounts = {k: amount * g / total_gap for k, g in gaps.items()}

    total_before = sum(h.value for h in holdings)
    moves = []
    for h in holdings:
        a = amounts[h.instrument_id]
        after = h.value + a
        moves.append(
            Move(
                h.instrument_id,
                a,
                h.value,
                after,
                h.value / total_before if total_before > EPS else 0.0,
                after / total_after if total_after > EPS else 0.0,
                h.target,
            )
        )
    return moves
