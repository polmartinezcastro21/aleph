"""Lee el extracto de una cuenta bancaria (cualquier banco español, en CSV o Excel)."""

import hashlib
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from app.importers.parse import (
    decimal_comma,
    find_header,
    guess_mapping,
    norm,
    parse_date,
    parse_number,
)
from app.importers.reader import Cell, Table

BANK_FIELDS: dict[str, list[str]] = {
    "date": [
        "fecha operacion", "fecha de operacion", "f operacion", "fecha", "fecha contable",
        "fecha valor", "f valor",
    ],
    "description": [
        "concepto", "descripcion", "movimiento", "detalle", "concepto comun",
        "concepto propio", "observaciones", "beneficiario", "comercio",
    ],
    "amount": ["importe", "importe eur", "cantidad", "importe euros", "valor"],
    "debit": ["cargo", "cargos", "debe", "gasto", "gastos", "salida"],
    "credit": ["abono", "abonos", "haber", "ingreso", "ingresos", "entrada"],
    "balance": ["saldo", "saldo disponible", "saldo contable"],
}  # fmt: skip
BANK_LABELS = {
    "date": "Fecha", "description": "Concepto", "amount": "Importe (con signo)",
    "debit": "Cargo (gasto)", "credit": "Abono (ingreso)", "balance": "Saldo",
}  # fmt: skip
REQUIRED = ("date", "description")


@dataclass
class BankRow:
    date: date
    description: str
    amount: float
    fingerprint: str


@dataclass
class BankParsed:
    columns: list[str]
    mapping: dict[str, list[int]]
    missing: list[str]
    rows: list[BankRow] = field(default_factory=list)
    skipped: int = 0  # filas que no parecen movimientos (totales, saldos iniciales...)


def fingerprint(d: date, amount: float, description: str, n: int) -> str:
    """Huella de un movimiento. `n` distingue dos movimientos iguales el mismo día."""
    key = f"{d.isoformat()}|{amount:.2f}|{norm(description)}|{n}"
    return hashlib.sha256(key.encode()).hexdigest()


def parse_bank(table: Table, mapping: dict[str, list[int]] | None = None) -> BankParsed:
    header_row = find_header(table, BANK_FIELDS, REQUIRED)
    if header_row is None and mapping is None:
        first = next((i for i, r in enumerate(table) if any(c not in (None, "") for c in r)), 0)
        cols = [str(c or "") for c in table[first]] if table else []
        return BankParsed(cols, {}, list(REQUIRED) + ["amount"])
    header_row = header_row or 0
    header = table[header_row]
    mapping = mapping if mapping is not None else guess_mapping(header, BANK_FIELDS, ())
    missing = [f for f in REQUIRED if f not in mapping]
    if "amount" not in mapping and not ("debit" in mapping or "credit" in mapping):
        missing.append("amount")
    result = BankParsed([str(c or "") for c in header], mapping, missing)
    if missing:
        return result

    comma = decimal_comma(table, header_row + 1)

    def get(row: list[Cell], f: str) -> Cell:
        cols = mapping.get(f) or []
        return row[cols[0]] if cols and cols[0] < len(row) else None

    seen: Counter = Counter()
    for row in table[header_row + 1 :]:
        if not any(c not in (None, "") for c in row):
            continue
        d = parse_date(get(row, "date"))
        description = " ".join(str(get(row, "description") or "").split())
        if "amount" in mapping:
            amount = parse_number(get(row, "amount"), comma)
        else:
            debit = abs(parse_number(get(row, "debit"), comma) or 0.0)
            credit = abs(parse_number(get(row, "credit"), comma) or 0.0)
            amount = credit - debit if (debit or credit) else None
        if d is None or amount is None or not description:
            result.skipped += 1
            continue
        amount = round(amount, 2)
        key = (d, amount, norm(description))
        n = seen[key]
        seen[key] += 1
        result.rows.append(BankRow(d, description, amount, fingerprint(d, amount, description, n)))
    return result
