"""Clasificar y guardar las operaciones de directivos."""

import hashlib
import re
import unicodedata

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import InsiderTrade, Instrument


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def classify(text: str | None, insider: str, company: str) -> str:
    """compra / venta / recompra (la propia empresa) / otra (regalos, opciones…)."""
    t = (text or "").lower()
    first = _norm(company).split(" ")[0] if company else ""
    if first and len(first) >= 3 and first in _norm(insider).split(" "):
        return "recompra"
    if "purchase" in t or "buy" in t or "bought" in t:
        return "compra"
    if "sale" in t or "sold" in t or "sell" in t:
        return "venta"
    return "otra"


def store(session: Session, inst: Instrument, trades: list[dict]) -> int:
    rows = []
    for t in trades:
        key = hashlib.sha256(
            f"{t['date']}|{t['insider']}|{t.get('shares')}|{t.get('text')}".encode()
        ).hexdigest()
        rows.append({
            "instrument_id": inst.id, "key": key, "date": t["date"],
            "insider": t["insider"] or "?", "position": (t.get("position") or None),
            "kind": classify(t.get("text"), t["insider"], inst.name),
            "shares": t.get("shares"), "value": t.get("value"),
            "text": (t.get("text") or "")[:300] or None,
        })  # fmt: skip
    if not rows:
        return 0
    stmt = insert(InsiderTrade).values(rows).on_conflict_do_nothing(
        constraint="insider_trade_once"
    )
    return len(session.execute(stmt.returning(InsiderTrade.id)).scalars().all())


def recent(session: Session, ids: list[int], since) -> dict[int, list[InsiderTrade]]:
    from sqlalchemy import select

    out: dict[int, list[InsiderTrade]] = {}
    for t in session.scalars(
        select(InsiderTrade)
        .where(InsiderTrade.instrument_id.in_(ids), InsiderTrade.date >= since)
        .order_by(InsiderTrade.date.desc())
    ):
        out.setdefault(t.instrument_id, []).append(t)
    return out


def insider_metrics(trades: list[InsiderTrade], market_cap: float | None) -> dict:
    buys = [t for t in trades if t.kind == "compra"]
    sells = [t for t in trades if t.kind == "venta"]
    net = sum(float(t.value or 0) for t in buys) - sum(float(t.value or 0) for t in sells)
    return {
        "insider_buys_6m": float(len(buys)),
        "insider_sells_6m": float(len(sells)),
        "insider_net_6m": net / market_cap if market_cap and (buys or sells) else None,
    }
