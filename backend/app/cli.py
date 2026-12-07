"""Comandos de terminal para gestionar los datos de mercado.

Ejemplos (desde la carpeta backend):
    uv run python -m app.cli add IE00B03HD191          # alta por ISIN
    uv run python -m app.cli add AMP.MC                # alta por ticker
    uv run python -m app.cli add IWDA.AS --isin IE00B4L5Y983
    uv run python -m app.cli update                    # actualiza todos los precios
    uv run python -m app.cli list
"""

import argparse
import sys

from sqlalchemy import func, select

from app.db import SessionLocal
from app.market_data.ingestion import InstrumentAlreadyExists, add_instrument, update_all
from app.market_data.provider import InstrumentNotFound
from app.market_data.yahoo import YahooProvider
from app.models import Instrument, Price

ICONS = {"ok": "OK ", "warning": "AVISO", "error": "ERROR"}


def cmd_add(args: argparse.Namespace) -> int:
    provider = YahooProvider()
    with SessionLocal() as session:
        try:
            instrument = add_instrument(session, provider, args.query, isin=args.isin)
        except (InstrumentNotFound, InstrumentAlreadyExists) as e:
            print(f"No se ha añadido: {e}")
            return 1
        session.commit()
        print(
            f"Añadido: [{instrument.id}] {instrument.name} ({instrument.ticker}, {instrument.type})"
        )
    return 0


def cmd_update(_: argparse.Namespace) -> int:
    with SessionLocal() as session:
        results = update_all(session, YahooProvider())
        for r in results:
            line = f"[{ICONS[r.status]}] {r.instrument.name}: {r.rows_saved} precios"
            if r.message:
                line += f" — {r.message[:150]}"
            print(line)
    return 1 if any(r.status == "error" for r in results) else 0


def cmd_list(_: argparse.Namespace) -> int:
    with SessionLocal() as session:
        rows = session.execute(
            select(Instrument, func.count(Price.date), func.min(Price.date), func.max(Price.date))
            .outerjoin(Price)
            .group_by(Instrument.id)
            .order_by(Instrument.id)
        ).all()
    for inst, n, first, last in rows:
        rango = f"{first} → {last}" if n else "sin precios"
        print(f"[{inst.id}] {inst.ticker:<14} {inst.type:<6} {n:>6} precios  {rango}  {inst.name}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cartera", description="Datos de mercado de Cartera")
    sub = parser.add_subparsers(required=True)

    p_add = sub.add_parser("add", help="Dar de alta un fondo, ETF o acción")
    p_add.add_argument("query", help="ISIN o ticker")
    p_add.add_argument("--isin", help="ISIN, si se busca por ticker")
    p_add.set_defaults(func=cmd_add)

    sub.add_parser("update", help="Actualizar los precios").set_defaults(func=cmd_update)
    sub.add_parser("list", help="Ver los instrumentos").set_defaults(func=cmd_list)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
