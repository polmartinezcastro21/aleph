"""Conexión bancaria (Enable Banking) y carpeta vigilada de extractos."""

import hashlib
import secrets
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bank.enable import BankError, EnableBanking
from app.config import settings
from app.expenses import service as expenses
from app.expenses.bank import BankRow, fingerprint, parse_bank
from app.importers import service as importer
from app.importers.parse import parse_table
from app.importers.reader import read_table
from app.models import BankConnection, ImportedFile, Portfolio, PortfolioKind, User

FIRST_SYNC_DAYS = 90  # la primera vez se traen los últimos 3 meses
OVERLAP_DAYS = 5  # cada vez se vuelven a pedir unos días por si el banco los corrige


def configured() -> bool:
    return bool(settings.enable_banking_app_id and settings.enable_banking_key_path
                and Path(settings.enable_banking_key_path).exists())  # fmt: skip


def client() -> EnableBanking:
    if not configured():
        raise BankError("Falta configurar Enable Banking (ID de la aplicación y archivo de clave)")
    return EnableBanking(settings.enable_banking_app_id, settings.enable_banking_key_path)


def start_connection(session: Session, user: User, bank: str, api: EnableBanking) -> str:
    state = secrets.token_urlsafe(24)
    session.add(BankConnection(user_id=user.id, bank=bank, country="ES", state=state))
    session.flush()
    url = api.start(bank, "ES", settings.bank_redirect_url, state)
    session.commit()
    return url


def finish_connection(
    session: Session, code: str, state: str, api: EnableBanking
) -> BankConnection:
    conn = session.scalar(select(BankConnection).where(BankConnection.state == state))
    if conn is None:
        raise BankError("Esta autorización no corresponde a ninguna conexión pendiente")
    data = api.create_session(code)
    conn.session_id = data.get("session_id")
    conn.state = None
    conn.accounts = [
        {
            "uid": a.get("uid"),
            "name": a.get("name") or a.get("product") or "Cuenta",
            "iban": _mask((a.get("account_id") or {}).get("iban")),
        }
        for a in data.get("accounts", [])
    ]
    until = (data.get("access") or {}).get("valid_until")
    conn.valid_until = datetime.fromisoformat(until.replace("Z", "+00:00")) if until else None
    session.commit()
    return conn


def _mask(iban: str | None) -> str | None:
    """Solo los últimos 4 dígitos: no hace falta guardar la cuenta entera."""
    return f"···{iban[-4:]}" if iban else None


def sync(
    session: Session, conn: BankConnection, api: EnableBanking, today: date | None = None
) -> int:
    """Trae los movimientos nuevos de todas las cuentas de la conexión a Gastos."""
    today = today or date.today()
    since = (
        conn.last_sync - timedelta(days=OVERLAP_DAYS)
        if conn.last_sync
        else today - timedelta(days=FIRST_SYNC_DAYS)
    )
    created = 0
    try:
        for account in conn.accounts or []:
            rows = []
            for t in api.transactions(account["uid"], since):
                # La referencia del banco identifica el movimiento: así nunca se duplica.
                key = f"ref:{t.reference}" if t.reference else t.description
                rows.append(BankRow(t.date, t.description, t.amount,
                                    fingerprint(t.date, t.amount, key, 0)))  # fmt: skip
            label = f"{conn.bank} {account.get('iban') or ''}".strip()
            created += expenses.import_movements(session, conn.user_id, rows, label).created
        conn.last_sync, conn.last_error = today, None
    except BankError as e:
        conn.last_error = str(e)
        raise
    finally:
        session.commit()
    return created


def expired(conn: BankConnection) -> bool:
    return conn.valid_until is not None and conn.valid_until < datetime.now(UTC)


# ---------- Carpeta vigilada ----------

PATTERNS = ("*.xls", "*.xlsx", "*.csv")
MAX_AGE_DAYS = 30  # solo archivos descargados en el último mes


def watch_dir() -> Path:
    return Path(settings.watch_dir) if settings.watch_dir else Path.home() / "Downloads"


def _target_portfolio(session: Session, user: User) -> Portfolio | None:
    """La cartera real de MyInvestor (o la primera real) recibe las operaciones."""
    real = list(
        session.scalars(
            select(Portfolio).where(
                Portfolio.user_id == user.id, Portfolio.kind == PortfolioKind.REAL
            )  # fmt: skip
        )
    )
    mine = [p for p in real if "myinvestor" in (p.broker or p.name).lower()]
    return (mine or real or [None])[0]


def scan_folder(session: Session, user: User, provider, folder: Path | None = None) -> list[dict]:
    """Importa los extractos nuevos de la carpeta: operaciones de inversión o movimientos del
    banco. Cada archivo se procesa una sola vez (por su contenido)."""
    folder = folder or watch_dir()
    if not folder.exists():
        return []
    cutoff = datetime.now().timestamp() - MAX_AGE_DAYS * 86400
    files = sorted(
        (f for pat in PATTERNS for f in folder.glob(pat) if f.stat().st_mtime >= cutoff),
        key=lambda f: f.stat().st_mtime,
    )
    done = set(
        session.scalars(select(ImportedFile.fingerprint).where(ImportedFile.user_id == user.id))
    )
    results = []
    for f in files:
        data = f.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest in done:
            continue
        kind, created, message = "desconocido", 0, None
        try:
            table = read_table(data, f.name)
            invest = parse_table(table)
            # Es de inversiones solo si tiene operaciones reconocibles (compras, ventas...).
            if not invest.missing and any(not r.skip for r in invest.rows):
                kind = "inversiones"
                portfolio = _target_portfolio(session, user)
                if portfolio is None:
                    message = "No hay ninguna cartera real donde importarlo"
                else:
                    created = importer.auto_import(session, portfolio, invest.rows, provider)
                    message = f"{created} operaciones nuevas en «{portfolio.name}»"
            else:
                bank = parse_bank(table)
                if not bank.missing and bank.rows:
                    kind = "banco"
                    created = expenses.import_movements(session, user.id, bank.rows, None).created
                    message = f"{created} movimientos nuevos en Gastos"
                else:
                    message = "No parece un extracto de inversiones ni del banco"
        except Exception as e:  # un archivo raro no debe parar los demás
            session.rollback()
            message = f"No se ha podido leer: {e}"[:300]
        session.add(ImportedFile(user_id=user.id, fingerprint=digest, name=f.name[:300],
                                 kind=kind, created=created, message=message))  # fmt: skip
        session.commit()
        results.append({"file": f.name, "kind": kind, "created": created, "message": message})
    return results
