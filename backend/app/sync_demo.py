"""Copia los datos de mercado de este ordenador a la base de datos de la demo publicada.

Yahoo bloquea las descargas desde los servidores de la nube, pero no desde casa: por eso los
datos se descargan aquí y se copian allí. Solo se copian datos de MERCADO (precios, cuentas de
empresas, fondos, noticias...). Nunca usuarios, carteras, operaciones, gastos ni alertas.

Los ids de cada base de datos son distintos: los instrumentos se emparejan por
(fuente, ticker) y las noticias por su dirección web.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy import Engine, Table, create_engine, func, select
from sqlalchemy.dialects.postgresql import insert

from app.models import (
    AnalystEstimate,
    CategoryValuation,
    CompanyProfile,
    EsefFiling,
    FinancialItem,
    FundProfile,
    FxRate,
    InsiderTrade,
    Instrument,
    MacroObservation,
    MacroRate,
    MarketSnapshot,
    NewsAnalysis,
    NewsItem,
    Price,
    UniverseMember,
)

MAX_PARAMS = 30_000  # muy por debajo del límite de PostgreSQL (65.535 valores por consulta)


@dataclass
class SyncReport:
    rows: dict[str, int] = field(default_factory=dict)

    def add(self, table: str, n: int) -> None:
        self.rows[table] = self.rows.get(table, 0) + n


def _upsert(
    target: Engine,
    table: Table,
    rows: list[dict],
    report: SyncReport,
    keys: list[str] | None = None,
) -> None:
    """Inserta o actualiza por la clave primaria (o por `keys`), en bloques."""
    if not rows:
        return
    if keys:  # la clave es otra: el id de aquí no sirve allí
        rows = [{k: v for k, v in r.items() if k != "id"} for r in rows]
    pk = keys or [c.name for c in table.primary_key.columns]
    chunk = max(1, MAX_PARAMS // len(rows[0]))
    with target.begin() as conn:
        for start in range(0, len(rows), chunk):
            stmt = insert(table).values(rows[start : start + chunk])
            others = {c: stmt.excluded[c] for c in rows[0] if c not in pk}
            stmt = (
                stmt.on_conflict_do_update(index_elements=pk, set_=others)
                if others
                else stmt.on_conflict_do_nothing(index_elements=pk)
            )
            conn.execute(stmt)
    report.add(table.name, len(rows))


def _rows(source: Engine, stmt) -> list[dict]:
    with source.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(stmt)]


def _remap(rows: Iterable[dict], ids: dict[int, int], *cols: str) -> list[dict]:
    out = []
    for r in rows:
        if any(r.get(c) is not None and r[c] not in ids for c in cols):
            continue
        out.append(r | {c: ids[r[c]] for c in cols if r.get(c) is not None})
    return out


def sync_instruments(source: Engine, target: Engine, report: SyncReport) -> dict[int, int]:
    """Da de alta (o actualiza) los instrumentos y devuelve id de aquí → id de la demo."""
    table = Instrument.__table__
    rows = _rows(source, select(table).where(table.c.data_source != "demo"))
    cols = [c for c in rows[0] if c not in ("id", "created_at")] if rows else []
    with target.begin() as conn:
        for start in range(0, len(rows), 500):
            values = [{c: r[c] for c in cols} for r in rows[start : start + 500]]
            stmt = insert(table).values(values)
            stmt = stmt.on_conflict_do_update(
                constraint="ticker_per_source",
                set_={c: stmt.excluded[c] for c in cols if c not in ("data_source", "ticker")},
            )
            conn.execute(stmt)
        there = {
            (s, t): i
            for i, s, t in conn.execute(select(table.c.id, table.c.data_source, table.c.ticker))
        }
    report.add("instruments", len(rows))
    return {r["id"]: there[(r["data_source"], r["ticker"])] for r in rows}


def sync_prices(source: Engine, target: Engine, ids: dict[int, int], report: SyncReport) -> None:
    """Solo los precios nuevos de cada instrumento (los anteriores ya están allí)."""
    table = Price.__table__
    with target.connect() as conn:
        last = dict(
            conn.execute(
                select(table.c.instrument_id, func.max(table.c.date)).group_by(
                    table.c.instrument_id
                )
            ).all()
        )
    for local_id, remote_id in ids.items():
        stmt = select(table).where(table.c.instrument_id == local_id)
        if remote_id in last:
            stmt = stmt.where(table.c.date > last[remote_id])
        _upsert(target, table, _remap(_rows(source, stmt), ids, "instrument_id"), report)


def sync_by_instrument(
    source: Engine, target: Engine, ids: dict[int, int], model, report: SyncReport, *cols: str
) -> None:
    """Copia la tabla (inserta o actualiza). En las grandes, solo los instrumentos que han
    cambiado: los que tienen un número distinto de filas aquí y allí."""
    table = model.__table__
    stmt = select(table)
    if model in (FinancialItem, MarketSnapshot):
        count = select(table.c.instrument_id, func.count()).group_by(table.c.instrument_id)
        with source.connect() as conn:
            here = dict(conn.execute(count).all())
        with target.connect() as conn:
            there = dict(conn.execute(count).all())
        changed = [i for i, n in here.items() if i in ids and there.get(ids[i]) != n]
        if not changed:
            return
        stmt = stmt.where(table.c.instrument_id.in_(changed))
    _upsert(target, table, _remap(_rows(source, stmt), ids, *cols), report)


def sync_news(source: Engine, target: Engine, ids: dict[int, int], report: SyncReport) -> None:
    items = NewsItem.__table__
    rows = _remap(_rows(source, select(items)), ids, "instrument_id")
    local_url = {r["id"]: r["url"] for r in rows}
    if rows:
        cols = [c for c in rows[0] if c != "id"]
        with target.begin() as conn:
            for start in range(0, len(rows), 1000):
                batch = [{c: r[c] for c in cols} for r in rows[start : start + 1000]]
                stmt = insert(items).values(batch)
                conn.execute(stmt.on_conflict_do_nothing(index_elements=["url"]))
            remote = dict(conn.execute(select(items.c.url, items.c.id)).all())
        report.add("news_items", len(rows))
        news_ids = {i: remote[u] for i, u in local_url.items() if u in remote}
        analyses = NewsAnalysis.__table__
        _upsert(
            target, analyses, _remap(_rows(source, select(analyses)), news_ids, "news_id"), report
        )


def sync(source_url: str, target_url: str) -> SyncReport:
    source, target = create_engine(source_url), create_engine(target_url, pool_pre_ping=True)
    report = SyncReport()
    try:
        ids = sync_instruments(source, target, report)
        sync_prices(source, target, ids, report)
        for model, cols in (
            (UniverseMember, ("instrument_id",)),
            (CompanyProfile, ("instrument_id",)),
            (FinancialItem, ("instrument_id",)),
            (MarketSnapshot, ("instrument_id",)),
            (EsefFiling, ("instrument_id",)),
            (FundProfile, ("instrument_id", "benchmark_id")),
            (AnalystEstimate, ("instrument_id",)),
        ):
            sync_by_instrument(source, target, ids, model, report, *cols)
        trades = InsiderTrade.__table__
        rows = _remap(_rows(source, select(trades)), ids, "instrument_id")
        _upsert(target, trades, rows, report, keys=["instrument_id", "key"])
        for model in (FxRate, MacroRate, MacroObservation, CategoryValuation):
            _upsert(target, model.__table__, _rows(source, select(model.__table__)), report)
        sync_news(source, target, ids, report)
    finally:
        source.dispose()
        target.dispose()
    return report
