"""Contraseñas y sesiones.

- Contraseñas: se guarda una huella hecha con scrypt (incluido en Python), un algoritmo
  pensado para que probar contraseñas a lo bruto sea muy lento. Cada contraseña lleva su propia
  "sal" aleatoria, así dos contraseñas iguales tienen huellas distintas.
- Sesiones: al entrar se genera una clave aleatoria que va en una cookie httpOnly (el código de
  la página no puede leerla). En la base de datos solo se guarda la huella SHA-256 de la clave:
  si alguien viera la base de datos, no podría usar las sesiones.
"""

import base64
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AuthSession, User

SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
SESSION_DAYS = 30
MIN_PASSWORD = 10
COOKIE = "cartera_session"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    b64 = base64.b64encode
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${b64(salt).decode()}${b64(digest).decode()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("scrypt$"):
        return False
    try:
        _, n, r, p, salt, digest = stored.split("$")
        expected = base64.b64decode(digest)
        got = hashlib.scrypt(
            password.encode(),
            salt=base64.b64decode(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, expected)  # comparación en tiempo constante


def password_problem(password: str) -> str | None:
    """Motivo por el que una contraseña no vale (o None si vale)."""
    if len(password) < MIN_PASSWORD:
        return f"La contraseña debe tener al menos {MIN_PASSWORD} caracteres"
    if password.lower() == password or password.upper() == password:
        return "Mezcla mayúsculas y minúsculas"
    return None


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(session: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    session.add(
        AuthSession(
            token_hash=_token_hash(token),
            user_id=user.id,
            expires_at=datetime.now(UTC) + timedelta(days=SESSION_DAYS),
        )
    )
    # De paso se borran las sesiones caducadas.
    session.execute(delete(AuthSession).where(AuthSession.expires_at < datetime.now(UTC)))
    session.commit()
    return token


def user_from_token(session: Session, token: str | None) -> User | None:
    if not token:
        return None
    s = session.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == _token_hash(token), AuthSession.expires_at > datetime.now(UTC)
        )
    )
    return session.get(User, s.user_id) if s else None


def end_session(session: Session, token: str | None) -> None:
    if token:
        session.execute(delete(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
        session.commit()


class LoginThrottle:
    """Freno a los intentos: tras `limit` fallos en `window` segundos, hay que esperar."""

    def __init__(self, limit: int = 5, window: int = 600):
        self.limit, self.window = limit, window
        self.failures: dict[str, deque] = defaultdict(deque)

    def _clean(self, key: str, now: float) -> deque:
        q = self.failures[key]
        while q and now - q[0] > self.window:
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        return len(self._clean(key, time.monotonic())) >= self.limit

    def fail(self, key: str) -> None:
        self._clean(key, time.monotonic()).append(time.monotonic())

    def reset(self, key: str) -> None:
        self.failures.pop(key, None)


throttle = LoginThrottle()
