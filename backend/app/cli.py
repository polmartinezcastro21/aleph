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
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select

from app.alerts.engine import generate as generate_alerts
from app.api.deps import users_for_tasks
from app.db import SessionLocal
from app.fundamentals.esef_ingestion import update_esef_universe
from app.fundamentals.ingestion import load_universe, update_universe
from app.fundamentals.yahoo import YahooFundamentals
from app.funds.ingestion import load_catalog, update_ecb_rate, update_fund_profiles
from app.lab.service import load_lab_indices
from app.market_data.fx import update_fx
from app.market_data.ingestion import InstrumentAlreadyExists, add_instrument, update_all
from app.market_data.provider import InstrumentNotFound
from app.market_data.yahoo import YahooProvider
from app.models import (
    CompanyProfile,
    FundProfile,
    Instrument,
    InstrumentType,
    MarketSnapshot,
    Price,
    PriceIngestion,
    UniverseMember,
)
from app.news.ingestion import analyze_pending, purge_old, update_news
from app.news.llm import OllamaClient
from app.reports.monthly import generate as generate_report
from app.reports.monthly import previous_month, report_path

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


def cmd_universe(args: argparse.Namespace) -> int:
    with SessionLocal() as session:
        new, total = load_universe(session, YahooFundamentals(), args.code)
    print(f"Universo «{args.code}»: {total} empresas ({new} nuevas)")
    return 0


def cmd_fundamentals(args: argparse.Namespace) -> int:
    with SessionLocal() as session:
        results = update_universe(
            session, YahooFundamentals(), YahooProvider() if args.prices else None, args.code
        )
        errors = [(i.ticker, m) for i, s, m in results if s == "error"]
    print(f"Terminado: {len(results)} empresas, {len(errors)} con error")
    for ticker, message in errors:
        print(f"  {ticker}: {message[:150]}")
    return 0


def cmd_fx(_: argparse.Namespace) -> int:
    with SessionLocal() as session:
        currencies = set(session.scalars(select(CompanyProfile.financial_currency).distinct()))
        currencies |= set(session.scalars(select(Instrument.currency).distinct()))
        print(f"Tipos de cambio descargados: {update_fx(session, currencies)}")
    return 0


def cmd_esef(args: argparse.Namespace) -> int:
    with SessionLocal() as session:
        results = update_esef_universe(session, args.code, relink=args.relink)
        errors = [(i.ticker, m) for i, s, m in results if s == "error"]
    print(f"Terminado: {len(results)} empresas con informe oficial, {len(errors)} con error")
    for ticker, message in errors:
        print(f"  {ticker}: {message[:150]}")
    return 0


def cmd_funds(_: argparse.Namespace) -> int:
    provider = YahooProvider()
    with SessionLocal() as session:
        for r in load_catalog(session, provider):
            print(f"{r.status:<10} {r.isin}  {r.message}")
        update_fund_profiles(session, provider)
        from app.funds.ingestion import verify_identity

        print(f"Comprobación con OpenFIGI: {verify_identity(session)} dudosos")
        print(f"Tipo del BCE: {update_ecb_rate(session)} datos nuevos")
        from app.funds import valuation

        print(f"Valoración de las categorías de fondos: {valuation.update(session)}")
    return 0


def cmd_lab(_: argparse.Namespace) -> int:
    with SessionLocal() as session:
        load_lab_indices(session, YahooProvider())
    return 0


def cmd_news(args: argparse.Namespace) -> int:
    with SessionLocal() as session:
        client = OllamaClient()
        if args.only_analyze:
            if not client.available():
                print(
                    f"La IA local no está disponible (¿está Ollama en marcha con {client.model}?)"
                )
                return 1
            print(f"Analizados: {analyze_pending(session, client)}")
        else:
            update_news(session, args.code, client)
            if args.code == "es":
                from app.news import cnmv

                try:
                    print(f"Comunicaciones de la CNMV nuevas: {cnmv.store(session, cnmv.fetch())}")
                except Exception as e:  # noqa: BLE001 - si la CNMV no responde, se sigue
                    print(f"CNMV no disponible: {e}")
            print(f"Titulares antiguos borrados: {purge_old(session)}")
    return 0


def cmd_macro(_: argparse.Namespace) -> int:
    from app.macro import service as macro

    with SessionLocal() as session:
        macro.update(session)
    return 0


def cmd_strategies(_: argparse.Namespace) -> int:
    from app import strategies

    with SessionLocal() as session:
        done = strategies.rebalance_if_due(session)
    print(f"Estrategias que han comprado este mes: {', '.join(done) or 'ninguna (ya lo hicieron)'}")
    return 0


def cmd_wealth(_: argparse.Namespace) -> int:
    from app import wealth

    with SessionLocal() as session:
        for user in users_for_tasks(session):
            wealth.overview(session, user)  # guarda la foto del día
    return 0


def cmd_backup(_: argparse.Namespace) -> int:
    from app import backup

    path = backup.run()
    print(f"Copia de seguridad: {path} ({path.stat().st_size / 1e6:.0f} MB)")
    return 0


def cmd_alerts(_: argparse.Namespace) -> int:
    with SessionLocal() as session:
        new = sum(generate_alerts(session, user) for user in users_for_tasks(session))
    # La última línea la lee la actualización diaria para mostrar una notificación de Windows.
    print(f"ALERTAS_NUEVAS={new}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    year, month = map(int, args.month.split("-")) if args.month else previous_month(date.today())
    path = report_path(year, month)
    if args.if_missing and path.exists():
        print(f"El informe {path.name} ya existe")
        return 0
    with SessionLocal() as session:
        # Los informes son de la persona que usa la app en este ordenador (la primera cuenta).
        path = generate_report(session, users_for_tasks(session)[0], year, month)
    print(f"Informe generado: {path}")
    return 0


def cmd_market_data(_: argparse.Namespace) -> int:
    """Descarga solo lo que falte o esté viejo (para servidores que se reinician a menudo)."""
    today = date.today()
    with SessionLocal() as session:
        has_indices = session.scalar(
            select(func.count()).where(Instrument.type == InstrumentType.INDEX)
        )
        has_funds = session.scalar(select(func.count()).select_from(FundProfile))
        has_universe = session.scalar(select(func.count()).where(UniverseMember.universe == "es"))
        last_snapshot = session.scalar(select(func.max(MarketSnapshot.date)))
        last_prices = session.scalar(select(func.max(PriceIngestion.finished_at)))
    steps: list[tuple[str, object, argparse.Namespace]] = []
    if not has_indices:
        steps.append(("índices del laboratorio", cmd_lab, argparse.Namespace()))
    if not has_funds:
        steps.append(("fondos y ETFs", cmd_funds, argparse.Namespace()))
    if not has_universe:
        steps.append(("empresas españolas", cmd_universe, argparse.Namespace(code="es")))
    if last_snapshot is None or last_snapshot < today - timedelta(days=7):
        args = argparse.Namespace(code="es", prices=True)
        steps.append(("cuentas y valoración", cmd_fundamentals, args))
        steps.append(("tipos de cambio", cmd_fx, argparse.Namespace()))
    if last_prices is None or last_prices < datetime.now(UTC) - timedelta(days=1):
        steps.append(("precios", cmd_update, argparse.Namespace()))
    if not steps:
        print("Datos de mercado al día: no hace falta descargar nada")
    for name, func_, args in steps:
        print(f"Descargando {name}...")
        try:
            func_(args)  # type: ignore[operator]
        except Exception as e:  # un paso que falla no impide los demás
            print(f"Fallo en {name}: {e}")
    return 0


def cmd_sync_demo(_: argparse.Namespace) -> int:
    from app.config import settings
    from app.sync_demo import sync

    if not settings.demo_database_url:
        print("No hay DEMO_DATABASE_URL en el .env: no se copia nada a la demo")
        return 0
    report = sync(settings.database_url, settings.demo_database_url)
    for table, n in report.rows.items():
        print(f"  {table}: {n} filas")
    print("Datos de mercado copiados a la demo")
    return 0


def cmd_excel(_: argparse.Namespace) -> int:
    from app.exports.excel import export

    with SessionLocal() as session:
        try:
            path = export(session, users_for_tasks(session)[0])
        except PermissionError:
            print("El Excel está abierto: no se ha podido actualizar (se hará la próxima vez)")
            return 0
    print(f"Excel actualizado: {path}")
    return 0


def cmd_bank(_: argparse.Namespace) -> int:
    """Movimientos del banco (si está conectado) y extractos nuevos de la carpeta vigilada."""
    from app.bank import service as bank
    from app.bank.enable import BankError
    from app.models import BankConnection

    with SessionLocal() as session:
        user = users_for_tasks(session)[0]
        if bank.configured():
            api = bank.client()
            conns = session.scalars(
                select(BankConnection).where(
                    BankConnection.user_id == user.id, BankConnection.session_id.is_not(None)
                )
            ).all()
            for conn in conns:
                if bank.expired(conn):
                    print(f"{conn.bank}: el permiso ha caducado, vuelve a conectarlo en Gastos")
                    continue
                try:
                    print(f"{conn.bank}: {bank.sync(session, conn, api)} movimientos nuevos")
                except BankError as e:
                    print(f"{conn.bank}: {e}")
        for f in bank.scan_folder(session, user, YahooProvider()):
            print(f"Carpeta vigilada: {f['file']}: {f['message']}")
    return 0


def cmd_demo(_: argparse.Namespace) -> int:
    from app.demo import seed

    with SessionLocal() as session:
        email = seed(session).email
    print(f"Demo creada: usuario {email} con datos inventados")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aleph", description="Datos de mercado de Aleph")
    sub = parser.add_subparsers(required=True)

    p_add = sub.add_parser("add", help="Dar de alta un fondo, ETF o acción")
    p_add.add_argument("query", help="ISIN o ticker")
    p_add.add_argument("--isin", help="ISIN, si se busca por ticker")
    p_add.set_defaults(func=cmd_add)

    sub.add_parser("update", help="Actualizar los precios").set_defaults(func=cmd_update)
    sub.add_parser("list", help="Ver los instrumentos").set_defaults(func=cmd_list)

    p_uni = sub.add_parser("universe", help="Cargar la lista de empresas de un universo")
    p_uni.add_argument("code", nargs="?", default="es", help="es = bolsa española")
    p_uni.set_defaults(func=cmd_universe)

    p_fun = sub.add_parser("fundamentals", help="Actualizar cuentas, valoración y analistas")
    p_fun.add_argument("code", nargs="?", default="es")
    p_fun.add_argument("--prices", action="store_true", help="actualizar también los precios")
    p_fun.set_defaults(func=cmd_fundamentals)

    sub.add_parser("fx", help="Actualizar tipos de cambio a euros").set_defaults(func=cmd_fx)

    sub.add_parser(
        "funds", help="Cargar el catálogo de fondos y ETFs, su composición y el tipo del BCE"
    ).set_defaults(func=cmd_funds)

    sub.add_parser(
        "lab", help="Cargar los índices con mucha historia para el laboratorio"
    ).set_defaults(func=cmd_lab)

    p_news = sub.add_parser("news", help="Recoger titulares y analizarlos con la IA local")
    p_news.add_argument("code", nargs="?", default="es")
    p_news.add_argument(
        "--only-analyze", action="store_true", help="solo analizar los titulares pendientes"
    )
    p_news.set_defaults(func=cmd_news)

    sub.add_parser("alerts", help="Revisar y guardar alertas nuevas").set_defaults(func=cmd_alerts)
    sub.add_parser("macro", help="Actualizar el panel macro").set_defaults(func=cmd_macro)
    sub.add_parser("backup", help="Copia de seguridad de la base de datos").set_defaults(
        func=cmd_backup
    )
    sub.add_parser("wealth", help="Foto diaria del patrimonio").set_defaults(func=cmd_wealth)
    sub.add_parser("strategies", help="Compra mensual de las estrategias en directo").set_defaults(
        func=cmd_strategies
    )

    p_rep = sub.add_parser("report", help="Generar el informe mensual en PDF")
    p_rep.add_argument("--month", help="AAAA-MM (por defecto, el mes pasado)")
    p_rep.add_argument("--if-missing", action="store_true", help="solo si aún no existe")
    p_rep.set_defaults(func=cmd_report)

    sub.add_parser(
        "market-data", help="Descargar los datos de mercado que falten o estén viejos"
    ).set_defaults(func=cmd_market_data)
    sub.add_parser("excel", help="Actualizar el Excel con todo").set_defaults(func=cmd_excel)
    sub.add_parser(
        "bank", help="Traer movimientos del banco y extractos de la carpeta vigilada"
    ).set_defaults(func=cmd_bank)
    sub.add_parser(
        "sync-demo", help="Copiar los datos de mercado a la base de datos de la demo"
    ).set_defaults(func=cmd_sync_demo)
    sub.add_parser(
        "demo", help="Crear (o rehacer) el usuario de la demo con datos inventados"
    ).set_defaults(func=cmd_demo)

    p_esef = sub.add_parser("esef", help="Descargar los informes anuales oficiales (ESEF)")
    p_esef.add_argument("code", nargs="?", default="es")
    p_esef.add_argument(
        "--relink", action="store_true", help="volver a emparejar empresas sin LEI (lento)"
    )
    p_esef.set_defaults(func=cmd_esef)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
