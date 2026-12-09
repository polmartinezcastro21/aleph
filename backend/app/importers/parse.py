"""Convierte la tabla de un extracto en operaciones, reconociendo las columnas por su nombre.

No hay un formato publicado del Excel de MyInvestor (Inversis), así que el reconocimiento es
flexible: busca la fila de cabeceras, asigna cada columna a un campo por palabras clave y
deja que el usuario corrija la asignación si algo no cuadra.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime

from app.importers.reader import Cell, Table
from app.models import TransactionType

# Campo → nombres de columna (sin tildes y en minúsculas), del más claro al más dudoso.
FIELDS: dict[str, list[str]] = {
    "date": [
        "fecha operacion",
        "fecha de operacion",
        "fecha contratacion",
        "fecha de contratacion",
        "fecha ejecucion",
        "fecha de ejecucion",
        "fecha orden",
        "fecha",
        "fecha valor",
    ],
    "type": [
        "tipo operacion",
        "tipo de operacion",
        "tipo de orden",
        "tipo orden",
        "operacion",
        "tipo movimiento",
        "movimiento",
        "tipo",
        "concepto",
    ],
    "isin": ["isin", "codigo isin", "cod isin"],
    "name": [
        "nombre",
        "nombre fondo",
        "nombre del fondo",
        "nombre valor",
        "fondo",
        "valor",
        "producto",
        "instrumento",
        "descripcion",
        "denominacion",
    ],
    "quantity": [
        "participaciones",
        "n participaciones",
        "numero de participaciones",
        "titulos",
        "n titulos",
        "numero de titulos",
        "acciones",
        "cantidad",
        "unidades",
    ],
    "price": [
        "precio",
        "valor liquidativo",
        "precio ejecucion",
        "precio de ejecucion",
        "cambio",
        "precio unitario",
        "vl",
    ],
    "amount": [
        "importe bruto",
        "efectivo bruto",
        "importe",
        "efectivo",
        "importe efectivo",
        "importe operacion",
        "importe total",
    ],
    "fees": ["comision", "comisiones", "gastos", "corretaje", "canon", "canones"],
    "withholding": ["retencion", "retenciones", "retencion fiscal"],
    "currency": ["divisa", "moneda"],
    "status": ["estado", "situacion", "estado orden"],
}
REQUIRED = ("date", "type")
FIELD_LABEL = {
    "date": "Fecha", "type": "Tipo de operación", "isin": "ISIN", "name": "Nombre",
    "quantity": "Participaciones", "price": "Precio", "amount": "Importe",
    "fees": "Comisiones", "withholding": "Retención", "currency": "Divisa", "status": "Estado",
}  # fmt: skip

SKIP_STATUS = ("anulad", "rechazad", "cancelad", "pendiente", "en curso", "devuelt")
ISIN_RE = re.compile(r"\b[A-Z]{2}[A-Z0-9]{9}\d\b")


def norm(value: Cell) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return " ".join(text.replace(" n o ", " n ").split())


def _score(cell: str, synonyms: list[str]) -> int:
    """Cuánto se parece una cabecera a un campo (0 = nada)."""
    best = 0
    for rank, syn in enumerate(synonyms):
        bonus = len(synonyms) - rank  # los primeros sinónimos pesan más
        if cell == syn:
            best = max(best, 100 + bonus)
        elif re.search(rf"\b{re.escape(syn)}\b", cell):
            best = max(best, 50 + bonus - len(cell) // 10)
    return best


def guess_mapping(
    header: list[Cell],
    fields: dict[str, list[str]] = FIELDS,
    multi: tuple[str, ...] = ("fees",),
) -> dict[str, list[int]]:
    """Asigna columnas a campos. Las comisiones pueden ocupar varias columnas (se suman)."""
    cells = [norm(c) for c in header]
    options = []
    for col, cell in enumerate(cells):
        if not cell:
            continue
        scores = {f: _score(cell, syns) for f, syns in fields.items()}
        exact = max(scores.values()) >= 100
        for field_name, score in scores.items():
            # "Fecha valor" es una fecha aunque contenga "valor": si la cabecera coincide del
            # todo con un campo, no se ofrece a los demás.
            if score and (not exact or score >= 100):
                options.append((score, field_name, col))
    mapping: dict[str, list[int]] = {}
    used: set[int] = set()
    for _, field_name, col in sorted(options, reverse=True):
        if col in used:
            continue
        if field_name in mapping and field_name not in multi:
            continue
        mapping.setdefault(field_name, []).append(col)
        used.add(col)
    return mapping


def find_header(
    table: Table,
    fields: dict[str, list[str]] = FIELDS,
    required: tuple[str, ...] = REQUIRED,
    max_rows: int = 40,
) -> int | None:
    """Fila de cabeceras: la de las primeras que más campos reconoce (al menos fecha y tipo)."""
    best, best_row = 0, None
    for i, row in enumerate(table[:max_rows]):
        mapping = guess_mapping(row, fields)
        if not all(f in mapping for f in required):
            continue
        if len(mapping) > best:
            best, best_row = len(mapping), i
    return best_row


def classify(text: str) -> TransactionType | None:
    t = norm(text)
    if "traspaso" in t:
        if re.search(r"\b(entrada|destino|recibid|ent)\b", t) or "suscripcion" in t:
            return TransactionType.TRANSFER_IN
        if re.search(r"\b(salida|origen|emitid|sal)\b", t) or "reembolso" in t:
            return TransactionType.TRANSFER_OUT
        return None
    if "dividendo" in t:
        return TransactionType.DIVIDEND
    if re.search(r"\b(suscripcion|compra|aportacion)", t):
        return TransactionType.BUY
    if re.search(r"\b(reembolso|venta)", t):
        return TransactionType.SELL
    return None


def decimal_comma(table: Table, start: int) -> bool:
    """¿Los números del archivo usan coma decimal (1.234,56) o punto (1,234.56)?"""
    comma = dot = 0
    for row in table[start:]:
        for c in row:
            text = c.strip() if isinstance(c, str) else ""
            if re.fullmatch(r"-?[\d.]*\d,\d+(\s*\S{1,3})?", text):
                comma += 1
            elif re.fullmatch(r"-?[\d,]*\d\.\d+(\s*\S{1,3})?", text) and not re.fullmatch(
                r"-?\d{1,3}(\.\d{3})+", text
            ):
                dot += 1
    return comma >= dot


def parse_number(value: Cell, comma: bool = True) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text = str(value).strip()
    negative = text.startswith("-") or (text.startswith("(") and text.endswith(")"))
    text = re.sub(r"[^\d.,]", "", text)
    if not text or not re.search(r"\d", text):
        return None
    if comma:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", "")
    try:
        number = float(text)
    except ValueError:
        return None
    return -number if negative else number


def parse_date(value: Cell) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for pattern, order in (
        (r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", "dmy"),
        (r"(\d{4})[/.-](\d{1,2})[/.-](\d{1,2})", "ymd"),
        (r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2})\b", "dmy2"),
    ):
        m = re.search(pattern, text)
        if not m:
            continue
        a, b, c = (int(x) for x in m.groups())
        try:
            if order == "ymd":
                return date(a, b, c)
            return date(c + 2000 if order == "dmy2" else c, b, a)
        except ValueError:
            return None
    return None


@dataclass
class ParsedRow:
    row: int  # número de fila en el archivo (empezando en 1, como en Excel)
    date: date | None = None
    type: TransactionType | None = None
    type_text: str = ""
    isin: str | None = None
    name: str = ""
    quantity: float | None = None
    price: float | None = None
    amount: float | None = None
    fees: float = 0.0
    withholding: float = 0.0
    currency: str | None = None
    skip: str | None = None  # motivo para no importarla


@dataclass
class Parsed:
    header_row: int | None
    columns: list[str]  # cabeceras tal cual
    mapping: dict[str, list[int]]
    rows: list[ParsedRow] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)  # campos obligatorios sin columna


def parse_table(table: Table, mapping: dict[str, list[int]] | None = None) -> Parsed:
    header_row = find_header(table)
    if header_row is None and mapping is None:
        # Sin cabecera reconocible: se ofrece la primera fila no vacía para asignar a mano.
        filled = (i for i, r in enumerate(table) if any(c not in (None, "") for c in r))
        header_row = next(filled, 0)
        return Parsed(header_row, [str(c or "") for c in table[header_row]] if table else [], {},
                      missing=list(REQUIRED))  # fmt: skip
    header_row = header_row if header_row is not None else 0
    header = table[header_row]
    mapping = mapping if mapping is not None else guess_mapping(header)
    result = Parsed(header_row, [str(c or "") for c in header], mapping)
    result.missing = [f for f in REQUIRED if f not in mapping]
    if not mapping.get("quantity") and not mapping.get("amount"):
        result.missing.append("quantity")
    if result.missing:
        return result

    comma = decimal_comma(table, header_row + 1)

    def get(row: list[Cell], f: str) -> Cell:
        cols = mapping.get(f) or []
        return row[cols[0]] if cols and cols[0] < len(row) else None

    for i, row in enumerate(table[header_row + 1 :], start=header_row + 2):
        if not any(c not in (None, "") for c in row):
            continue
        r = ParsedRow(row=i)
        r.date = parse_date(get(row, "date"))
        r.type_text = str(get(row, "type") or "").strip()
        r.name = str(get(row, "name") or "").strip()
        r.type = classify(r.type_text) or (classify(r.name) if "type" not in mapping else None)
        isin_text = f"{get(row, 'isin') or ''} {r.name}".upper()
        m = ISIN_RE.search(isin_text)
        r.isin = m.group(0) if m else None
        q = parse_number(get(row, "quantity"), comma)
        r.quantity = abs(q) if q is not None else None
        p = parse_number(get(row, "price"), comma)
        r.price = abs(p) if p is not None else None
        a = parse_number(get(row, "amount"), comma)
        r.amount = abs(a) if a is not None else None
        r.fees = sum(
            abs(parse_number(row[c], comma) or 0.0) for c in mapping.get("fees", []) if c < len(row)
        )
        r.withholding = abs(parse_number(get(row, "withholding"), comma) or 0.0)
        cur = str(get(row, "currency") or "").strip().upper()
        r.currency = cur[:3] if len(cur) >= 3 else None
        status = norm(get(row, "status"))

        # Completar lo que falte con lo que hay.
        if r.price is None and r.amount and r.quantity:
            r.price = r.amount / r.quantity
        if r.quantity is None and r.amount and r.price:
            r.quantity = r.amount / r.price
        if r.type == TransactionType.DIVIDEND and r.quantity is None and r.amount:
            r.quantity, r.price = 1.0, r.amount  # solo se conoce el total cobrado

        if r.date is None:
            if norm(row[0] if row else "").startswith("total"):
                continue  # fila de totales al final
            r.skip = "No se entiende la fecha"
        elif any(s in status for s in SKIP_STATUS):
            r.skip = f"Orden {str(get(row, 'status')).strip().lower()}"
        elif r.type is None:
            r.skip = f"Tipo de operación desconocido: «{r.type_text or r.name}»"
        elif not r.quantity:
            r.skip = "Faltan las participaciones"
        elif r.price is None:
            r.skip = "Falta el precio o el importe"
        result.rows.append(r)
    return result
