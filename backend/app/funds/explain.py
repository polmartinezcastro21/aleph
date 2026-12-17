# ruff: noqa: E501 - instrucciones largas en español, más claras en una línea
"""«Explícame la diferencia»: la IA local compara varios fondos con sus datos reales.

Se le pasan solo cifras de Aleph (coste, rentabilidad, riesgo, valoración, si se puede traspasar…)
y se le pide que explique en sencillo en qué se diferencian. No debe recomendar ni inventar datos.
"""

SYSTEM = (
    "Eres el asistente de Aleph, una app de inversión para principiantes en España. "
    "Explica en español, con frases cortas y sencillas, en qué se diferencian los fondos que te pasan. "
    "Usa SOLO los datos que te doy; si falta un dato, dilo. No recomiendes comprar ni vender. "
    "Habla de: qué índice o mercado copia cada uno (y si es casi lo mismo), lo que cuesta al año, si es "
    "fondo (traspasable sin impuestos en España) o ETF (al vender se tributa), si reparte dividendos o "
    "acumula, si está cubierto a euros, su rentabilidad y su riesgo (peor caída), y si su mercado está "
    "barato o caro. Acaba con 2-3 frases de «para quién encaja cada uno». Máximo 220 palabras, sin tablas."
)


def _pct(v, d=1):
    return "sin dato" if v is None else f"{v * 100:.{d}f} %".replace(".", ",")


def facts(fund: dict, valuation: dict | None) -> str:
    m = fund.get("metrics") or {}
    lines = [
        f"- {fund['name']} (ISIN {fund.get('isin') or '?'})",
        f"  Categoría: {fund['category_label']}. Índice: {fund.get('index_name') or '?'}.",
        f"  Tipo: {'ETF (se compra en bolsa; no se traspasa)' if fund['is_etf'] else 'fondo indexado (traspasable sin impuestos)'}.",
        f"  Dividendos: {'los reparte' if fund.get('distributes') else 'los acumula' if fund.get('distributes') is False else 'sin dato'}. Cubierto a euros: {'sí' if fund.get('hedged') else 'no'}.",
        f"  Comisión anual (TER): {'sin dato' if fund.get('expense_ratio') is None else str(fund['expense_ratio']).replace('.', ',') + ' %'}.",
        f"  Rentabilidad: 1 año {_pct(m.get('return_1y'))}, 5 años {_pct(m.get('return_5y'))} al año. Peor caída: {_pct(m.get('max_drawdown'), 0)}. Volatilidad: {_pct(m.get('volatility_3y'))}.",
    ]
    if valuation and valuation.get("pe"):
        lines.append(
            f"  Valoración de su mercado: PER {valuation['pe']:.1f} ({valuation.get('verdict') or 'sin juicio'}; lo normal ~{valuation.get('ref_pe')}).".replace(
                ".", ",", 1
            )
        )
    return "\n".join(lines)


def explain(
    funds: list[dict], valuations: dict[str, dict], correlations: dict[str, float | None], client
) -> str:
    text = "\n".join(facts(f, valuations.get(f["category"])) for f in funds)
    pairs = [f"{a} y {b}: {v:.2f}" for (a, b), v in correlations.items() if v is not None]
    if pairs:
        text += "\nCorrelación (1 = se mueven igual): " + "; ".join(pairs)
    reply = client.chat(
        [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": "Compara estos fondos:\n" + text},
        ]
    )
    return (reply.get("content") or "").strip()
