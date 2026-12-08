"""Índices con mucha historia para el laboratorio (Yahoo Finance, gratis)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LabIndex:
    ticker: str
    name: str
    currency: str
    with_dividends: bool
    note: str


LAB_INDICES = [
    LabIndex(
        "^GSPC",
        "S&P 500 (EE. UU.)",
        "USD",
        False,
        "Desde 1928: incluye la Gran Depresión. Sin dividendos, que históricamente han "
        "aportado alrededor de un 2-4 % al año.",
    ),
    LabIndex(
        "^SP500TR",
        "S&P 500 con dividendos (EE. UU.)",
        "USD",
        True,
        "Desde 1988. Es la rentabilidad real de invertir en el S&P 500 reinvirtiendo los "
        "dividendos.",
    ),
    LabIndex(
        "^990100-USD-STRD",
        "MSCI World (mundo desarrollado)",
        "USD",
        False,
        "Desde 1972, en dólares y sin dividendos. Es el índice que copian la mayoría de "
        "fondos globales.",
    ),
    LabIndex(
        "^IBEX",
        "IBEX 35 (España)",
        "EUR",
        False,
        "Desde 1993, sin dividendos. En España los dividendos pesan mucho: este índice "
        "subestima bastante la rentabilidad real.",
    ),
    LabIndex("^STOXX50E", "Euro Stoxx 50 (zona euro)", "EUR", False, "Desde 2007, sin dividendos."),
    LabIndex(
        "^N225",
        "Nikkei 225 (Japón)",
        "JPY",
        False,
        "Desde 1965. Tras el máximo de 1989 tardó 34 años en recuperarse: el ejemplo "
        "clásico de que «a largo plazo la bolsa siempre sube» no es una ley.",
    ),
]
