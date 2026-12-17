"""Carga del catálogo de fondos, sus perfiles (Yahoo) y el tipo de interés del BCE."""

import csv
import io
import math
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime

import yfinance as yf
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.funds.catalog import CATALOG, CATEGORIES
from app.funds.known_ter import KNOWN_TER
from app.funds.known_ter import SOURCE as KNOWN_SOURCE
from app.market_data.ingestion import InstrumentAlreadyExists, add_instrument, update_prices
from app.market_data.provider import InstrumentNotFound, PriceProvider
from app.models import FundProfile, Instrument, InstrumentType, MacroRate, Price

ECB_DEPOSIT_RATE = "ecb_deposit_rate"
ECB_URL = (
    "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV"
    "?format=csvdata&startPeriod={start}"
)


@dataclass
class LoadResult:
    isin: str
    status: str  # "nuevo", "ya estaba", "descartado"
    message: str


def load_catalog(session: Session, provider: PriceProvider) -> list[LoadResult]:
    """Da de alta los fondos del catálogo, comprobando que cada ISIN es el fondo esperado."""
    results = []
    for entry in CATALOG:
        inst = session.scalar(select(Instrument).where(Instrument.isin == entry.isin))
        status = "ya estaba"
        if inst is not None and entry.ticker and inst.ticker != entry.ticker:
            # Estaba guardado con otra cotización (p. ej. en dólares): se cambia a la indicada
            # y se vuelven a descargar sus precios, que estaban en otra moneda.
            session.execute(delete(Price).where(Price.instrument_id == inst.id))
            info = provider.find(entry.ticker)
            inst.ticker, inst.currency, inst.name = entry.ticker, info.currency, info.name
            session.flush()
            status = "cotización cambiada"
        if inst is None:
            try:
                info = provider.find(entry.ticker or entry.isin)
            except InstrumentNotFound as e:
                results.append(LoadResult(entry.isin, "descartado", str(e)))
                continue
            name = info.name.lower()
            if not any(k in name for k in entry.keywords):
                results.append(
                    LoadResult(
                        entry.isin,
                        "descartado",
                        f"Yahoo lo llama «{info.name}», que no es lo esperado",
                    )
                )
                continue
            # El oro físico cotiza como «ETC»: Yahoo lo da como acción, pero es lo que buscamos.
            if info.type == InstrumentType.STOCK and entry.category != "gold":
                results.append(LoadResult(entry.isin, "descartado", "no es un fondo ni un ETF"))
                continue
            try:
                inst = add_instrument(
                    session, provider, entry.ticker or entry.isin, isin=entry.isin
                )
            except InstrumentAlreadyExists as e:
                results.append(LoadResult(entry.isin, "descartado", str(e)))
                continue
            status = "nuevo"

        profile = session.get(FundProfile, inst.id) or FundProfile(instrument_id=inst.id)
        profile.category = entry.category
        profile.index_name = entry.index_name
        session.add(profile)
        session.flush()
        results.append(LoadResult(entry.isin, status, inst.name))

    link_benchmarks(session)
    session.commit()
    return results


def link_benchmarks(session: Session) -> None:
    """Enlaza cada fondo con el ETF de referencia de su categoría (para medir su coste real)."""
    by_isin = {
        i.isin: i.id
        for i in session.scalars(select(Instrument).where(Instrument.isin.is_not(None)))
    }
    for profile in session.scalars(select(FundProfile)):
        ref_id = by_isin.get(CATEGORIES.get(profile.category, (None, None))[1])
        profile.benchmark_id = ref_id if ref_id != profile.instrument_id else None


def add_fund(
    session: Session,
    provider: PriceProvider,
    isin: str,
    category: str,
    index_name: str | None,
    fetch=None,
) -> Instrument:
    """Alta de un fondo o ETF cualquiera por su ISIN, elegido por el usuario."""
    inst = session.scalar(select(Instrument).where(Instrument.isin == isin))
    if inst is None:
        try:
            info = provider.find(isin)
        except InstrumentNotFound as e:
            raise ValueError(f"No se encuentra ningún fondo con el ISIN {isin}") from e
        if info.type == InstrumentType.STOCK:
            raise ValueError(f"{isin} es una acción, no un fondo ni un ETF")
        try:
            inst = add_instrument(session, provider, isin, isin=isin)
        except InstrumentAlreadyExists as e:
            raise ValueError(str(e)) from e
    profile = session.get(FundProfile, inst.id) or FundProfile(instrument_id=inst.id)
    profile.category = category
    profile.index_name = index_name or profile.index_name or CATEGORIES[category][0]
    session.add(profile)
    session.flush()
    link_benchmarks(session)
    session.commit()
    update_fund_profiles(
        session, provider, fetch or fetch_fund_profile, progress=lambda _: None, ids=[inst.id]
    )
    if fetch is None:  # en las pruebas no se consulta OpenFIGI
        verify_identity(session, progress=lambda _: None)
    return inst


def verify_identity(session: Session, only_new: bool = True, lookup=None, progress=print) -> int:
    """Comprueba con OpenFIGI que cada fondo es el de su ISIN (solo los no comprobados, salvo
    only_new=False). Devuelve cuántos han salido dudosos."""
    from app.funds import openfigi

    query = select(FundProfile, Instrument).join(
        Instrument, Instrument.id == FundProfile.instrument_id
    )
    if only_new:
        query = query.where(FundProfile.official_name.is_(None))
    rows = [(p, i) for p, i in session.execute(query).all() if i.isin]
    if not rows:
        return 0
    try:
        found = (lookup or openfigi.lookup)([i.isin for _, i in rows])
    except Exception as e:  # noqa: BLE001 - sin OpenFIGI se sigue como estaba
        progress(f"OpenFIGI no disponible: {e}")
        return 0
    doubtful = 0
    for profile, inst in rows:
        figi = found.get(inst.isin)
        status, note = openfigi.check(inst.ticker, inst.name, figi, inst.isin)
        profile.official_name = figi["name"][:200] if figi else ""
        profile.identity, profile.identity_note = status, note
        if status == "dudoso":
            doubtful += 1
            progress(f"  dudoso {inst.isin} {inst.ticker}: {note}")
    session.commit()
    return doubtful


def _num(x) -> float | None:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


def fetch_fund_profile(ticker: str) -> dict:
    """Composición y datos del fondo según Yahoo (lo que no dé, queda vacío)."""
    t = yf.Ticker(ticker)
    info = t.info or {}
    out: dict = {
        "family": info.get("fundFamily"),
        "morningstar_rating": info.get("morningStarOverallRating"),
        "inception": (
            datetime.fromtimestamp(info["fundInceptionDate"]).date()
            if info.get("fundInceptionDate")
            else None
        ),
    }
    try:
        fd = t.funds_data
        out["family"] = out["family"] or fd.fund_overview.get("family")
        out["asset_classes"] = {k: _num(v) for k, v in (fd.asset_classes or {}).items()}
        out["sectors"] = {k: _num(v) for k, v in (fd.sector_weightings or {}).items()}
        holdings = fd.top_holdings
        if holdings is not None and not holdings.empty:
            out["top_holdings"] = [
                {"symbol": str(sym), "name": row["Name"], "weight": _num(row["Holding Percent"])}
                for sym, row in holdings.iterrows()
            ]
        ops = fd.fund_operations
        if ops is not None and not ops.empty:
            col = ops.columns[0]
            ter = _num(ops.loc["Annual Report Expense Ratio", col])
            assets = _num(ops.loc["Total Net Assets", col])
            if ter is not None:
                out["expense_ratio"] = ter * 100  # Yahoo lo da en tanto por uno
            if assets is not None:
                out["total_assets_m"] = assets  # Yahoo lo da en millones
    except Exception:  # noqa: BLE001 - los datos de composición son opcionales
        pass
    if out.get("expense_ratio") is None and _num(info.get("netExpenseRatio")) is not None:
        out["expense_ratio"] = _num(info["netExpenseRatio"])  # ya viene en %
    return out


def update_fund_profiles(
    session: Session,
    provider: PriceProvider,
    fetch=fetch_fund_profile,
    progress=print,
    ids: list[int] | None = None,
) -> None:
    query = select(FundProfile)
    if ids is not None:  # solo estos (p. ej. el que se acaba de añadir)
        query = query.where(FundProfile.instrument_id.in_(ids))
    profiles = session.scalars(query).all()
    for n, profile in enumerate(profiles, 1):
        inst = session.get(Instrument, profile.instrument_id)
        try:
            data = fetch(inst.ticker)
        except Exception as e:  # noqa: BLE001
            progress(f"[{n}/{len(profiles)}] error {inst.ticker}: {e}")
            continue
        manual_ter = profile.expense_ratio_source and profile.expense_ratio_source not in (
            "Yahoo",
            KNOWN_SOURCE,
        )
        for key, value in data.items():
            if key == "expense_ratio":
                if value is not None and not manual_ter:  # la comisión manual no se pisa
                    profile.expense_ratio = value
                    profile.expense_ratio_source = "Yahoo"
            elif value is not None:
                setattr(profile, key, value)
        # Si Yahoo no la da, la comisión pública de la gestora (si la conocemos).
        if profile.expense_ratio is None and inst.isin in KNOWN_TER:
            profile.expense_ratio = KNOWN_TER[inst.isin]
            profile.expense_ratio_source = KNOWN_SOURCE
        update_prices(session, provider, inst)
        session.commit()
        progress(f"[{n}/{len(profiles)}] ok {inst.ticker:<14} {inst.name}")


def download_ecb_rates(start: date) -> list[tuple[date, float]]:
    req = urllib.request.Request(
        ECB_URL.format(start=start.isoformat()), headers={"User-Agent": "Aleph/2.4"}
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        text = r.read().decode("utf-8")
    rows = csv.DictReader(io.StringIO(text))
    return [
        (date.fromisoformat(r["TIME_PERIOD"]), float(r["OBS_VALUE"]))
        for r in rows
        if r.get("OBS_VALUE")
    ]


def update_ecb_rate(session: Session, download=download_ecb_rates) -> int:
    """Tipo de la facilidad de depósito del BCE (el "tipo sin riesgo" del euro)."""
    last = session.scalar(
        select(func.max(MacroRate.date)).where(MacroRate.series == ECB_DEPOSIT_RATE)
    )
    rows = download(last or date(2015, 1, 1))
    if rows:
        stmt = insert(MacroRate).values(
            [{"series": ECB_DEPOSIT_RATE, "date": d, "value": v} for d, v in rows]
        )
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=[MacroRate.series, MacroRate.date],
                set_={"value": stmt.excluded.value},
            )
        )
    session.commit()
    return len(rows)
