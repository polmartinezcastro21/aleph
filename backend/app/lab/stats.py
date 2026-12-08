"""Estadística sencilla para el laboratorio: resúmenes y "¿podría ser casualidad?"."""

import random
import statistics
from collections.abc import Callable, Sequence


def summarize(values: Sequence[float]) -> dict:
    """Resumen de una lista de rentabilidades."""
    if not values:
        return {"n": 0}
    v = sorted(values)
    q = statistics.quantiles(v, n=10) if len(v) >= 10 else [v[0]] * 9
    return {
        "n": len(v),
        "mean": statistics.fmean(v),
        "median": statistics.median(v),
        "p10": q[0],
        "p90": q[-1],
        "min": v[0],
        "max": v[-1],
        "pct_positive": sum(x > 0 for x in v) / len(v),
    }


def random_baseline_pvalue(
    observed: float,
    population: Sequence[float],
    sample_size: int,
    stat: Callable[[Sequence[float]], float] = statistics.median,
    trials: int = 2000,
    seed: int = 42,
) -> float | None:
    """¿Qué parte de las veces se obtiene un resultado igual o mejor eligiendo fechas al azar?

    Si escoger `sample_size` momentos al azar da un resultado tan bueno como `observed` en, por
    ejemplo, el 30 % de los intentos, la "señal" no se distingue de la suerte.
    Un valor pequeño (menos de 0,05) indica que difícilmente es casualidad.
    """
    if sample_size < 2 or len(population) <= sample_size:
        return None
    rng = random.Random(seed)
    hits = sum(stat(rng.sample(list(population), sample_size)) >= observed for _ in range(trials))
    return hits / trials


def bootstrap_ci(
    values: Sequence[float],
    stat: Callable[[Sequence[float]], float] = statistics.fmean,
    trials: int = 2000,
    seed: int = 42,
) -> tuple[float, float] | None:
    """Intervalo de confianza del 90 %: dónde estaría el resultado con otra "historia" parecida."""
    if len(values) < 5:
        return None
    rng = random.Random(seed)
    stats = sorted(stat(rng.choices(values, k=len(values))) for _ in range(trials))
    return stats[int(0.05 * trials)], stats[int(0.95 * trials) - 1]


def t_stat(values: Sequence[float]) -> float | None:
    """Cuántas "desviaciones" se aleja la media de cero.

    Más de ~2 (o menos de -2) suele considerarse significativo.
    """
    if len(values) < 3:
        return None
    sd = statistics.stdev(values)
    return statistics.fmean(values) / (sd / len(values) ** 0.5) if sd else None
