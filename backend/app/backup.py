"""Copia de seguridad diaria de toda la base de datos (pg_dump comprimido).

Se guarda en Documentos/Aleph/copias (o BACKUP_DIR en el .env) y se conservan las últimas
KEEP. Además se copia a OneDrive/Aleph/copias (si OneDrive está en el PC; o BACKUP_COPY_DIR, y
BACKUP_COPY_DIR=no para no hacerlo): así no se pierde aunque se estropee el disco.
Para recuperar una copia: pg_restore --clean -d cartera <archivo> (ver Notas).
"""

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from app.config import settings

KEEP = 14


def backup_dir() -> Path:
    return Path(os.environ.get("BACKUP_DIR") or Path.home() / "Documents" / "Aleph" / "copias")


def copy_dir() -> Path | None:
    """Segunda copia, en la nube personal (OneDrive)."""
    custom = os.environ.get("BACKUP_COPY_DIR")
    if custom:
        return None if custom.lower() == "no" else Path(custom)
    onedrive = os.environ.get("OneDrive") or os.environ.get("OneDriveConsumer")
    return Path(onedrive) / "Aleph" / "copias" if onedrive and Path(onedrive).is_dir() else None


def pg_dump_path() -> str:
    found = shutil.which("pg_dump")
    if found:
        return found
    local = Path.home() / "herramientas" / "postgresql" / "bin" / "pg_dump.exe"
    if local.exists():
        return str(local)
    raise FileNotFoundError("No se encuentra pg_dump")


def run(now: datetime | None = None) -> Path:
    url = make_url(settings.database_url)
    folder = backup_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"aleph-{(now or datetime.now()):%Y-%m-%d}.dump"
    env = os.environ | {"PGPASSWORD": url.password or ""}
    cmd = [
        pg_dump_path(), "-h", url.host or "localhost", "-p", str(url.port or 5432),
        "-U", url.username or "", "-Fc", "-Z", "6", "-f", str(target), url.database or "",
    ]  # fmt: skip
    subprocess.run(cmd, env=env, check=True, capture_output=True, timeout=900)
    prune(folder)
    second = copy_dir()
    if second:
        second.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, second / target.name)
        prune(second)
    return target


def prune(folder: Path, keep: int = KEEP) -> list[Path]:
    """Borra las copias antiguas (solo las de Aleph), dejando las `keep` más recientes."""
    copies = sorted(folder.glob("aleph-*.dump"))
    old = copies[:-keep] if len(copies) > keep else []
    for f in old:
        f.unlink()
    return old
