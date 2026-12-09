"""Lee un extracto (Excel nuevo o antiguo, HTML disfrazado de Excel o CSV) como una tabla.

Muchos bancos españoles descargan "Excel" que en realidad son páginas HTML con una tabla:
se detecta por el contenido, no por la extensión.
"""

import csv
import io
from datetime import date, datetime
from html.parser import HTMLParser

Cell = str | float | int | date | datetime | None
Table = list[list[Cell]]


class UnreadableFile(ValueError):
    pass


def read_table(data: bytes, filename: str = "") -> Table:
    head = data[:2048].lstrip().lower()
    if data[:4] == b"PK\x03\x04":  # .xlsx (un zip)
        return _xlsx(data)
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":  # .xls antiguo
        return _xls(data)
    if head.startswith((b"<", b"\xef\xbb\xbf<")) or b"<table" in head:
        return _html(data)
    return _csv(data)


def _xlsx(data: bytes) -> Table:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    return [list(row) for row in wb.worksheets[0].iter_rows(values_only=True)]


def _xls(data: bytes) -> Table:
    import xlrd

    book = xlrd.open_workbook(file_contents=data)
    sheet = book.sheet_by_index(0)
    rows: Table = []
    for r in range(sheet.nrows):
        row: list[Cell] = []
        for c in range(sheet.ncols):
            cell = sheet.cell(r, c)
            if cell.ctype == xlrd.XL_CELL_DATE:
                row.append(xlrd.xldate_as_datetime(cell.value, book.datemode))
            elif cell.ctype == xlrd.XL_CELL_EMPTY:
                row.append(None)
            else:
                row.append(cell.value)
        rows.append(row)
    return rows


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _csv(data: bytes) -> Table:
    text = _decode(data)
    if not text.strip():
        raise UnreadableFile("El archivo está vacío")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=";,\t|")
    except csv.Error:
        dialect = _Semicolon  # lo habitual en España (la coma es el decimal)
    return [row for row in csv.reader(io.StringIO(text), dialect)]


class _Semicolon(csv.excel):
    delimiter = ";"


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: Table = []
        self._row: list[Cell] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def _html(data: bytes) -> Table:
    parser = _TableParser()
    parser.feed(_decode(data))
    if not parser.rows:
        raise UnreadableFile("El archivo parece una página web, pero no tiene ninguna tabla")
    return parser.rows
