"""Cliente de Enable Banking: lectura de cuentas bancarias por la vía oficial (PSD2).

Solo lectura. Aleph nunca ve tu contraseña del banco: tú autorizas el acceso en la web de tu
banco y Enable Banking devuelve una "sesión" con permiso para leer movimientos y saldos
durante un tiempo (unos 180 días; luego se renueva con un clic).

Cada petición va firmada con la clave privada de tu aplicación de Enable Banking (un
archivo .pem que solo está en tu ordenador).
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import jwt

API = "https://api.enablebanking.com"


class BankError(Exception):
    pass


@dataclass(frozen=True)
class BankTransaction:
    date: date
    description: str
    amount: float  # negativo = gasto
    reference: str | None


class EnableBanking:
    def __init__(self, app_id: str, key_path: str | Path, timeout: int = 30):
        self.app_id = app_id
        self.key_path = Path(key_path)
        self.timeout = timeout

    def _token(self) -> str:
        now = int(time.time())
        payload = {"iss": "enablebanking.com", "aud": "api.enablebanking.com", "iat": now,
                   "exp": now + 3600}  # fmt: skip
        key = self.key_path.read_text()
        return jwt.encode(payload, key, algorithm="RS256", headers={"kid": self.app_id})

    def _call(self, method: str, path: str, body: dict | None = None, query: dict | None = None):
        url = API + path + (f"?{urllib.parse.urlencode(query)}" if query else "")
        req = urllib.request.Request(
            url,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Authorization": f"Bearer {self._token()}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            raise BankError(f"Enable Banking respondió {e.code}: {detail}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            raise BankError(f"No se puede conectar con Enable Banking: {e}") from e

    def banks(self, country: str = "ES") -> list[str]:
        data = self._call("GET", "/aspsps", query={"country": country})
        return sorted(a["name"] for a in data.get("aspsps", []))

    def start(self, bank: str, country: str, redirect_url: str, state: str, days: int = 180) -> str:
        """Devuelve la dirección de tu banco donde autorizas el acceso."""
        valid = (datetime.now(UTC) + timedelta(days=days)).isoformat()
        data = self._call(
            "POST",
            "/auth",
            {
                "access": {"valid_until": valid},
                "aspsp": {"name": bank, "country": country},
                "state": state,
                "redirect_url": redirect_url,
                "psu_type": "personal",
            },
        )
        return data["url"]

    def create_session(self, code: str) -> dict:
        """Tras autorizar en el banco: sesión con las cuentas a las que hay acceso."""
        return self._call("POST", "/sessions", {"code": code})

    def transactions(self, account_uid: str, since: date) -> list[BankTransaction]:
        out, key = [], None
        while True:
            query = {"date_from": since.isoformat()}
            if key:
                query["continuation_key"] = key
            data = self._call("GET", f"/accounts/{account_uid}/transactions", query=query)
            out.extend(parse_transaction(t) for t in data.get("transactions", []))
            key = data.get("continuation_key")
            if not key:
                return [t for t in out if t is not None]


def parse_transaction(t: dict) -> BankTransaction | None:
    """Convierte un movimiento del formato del banco (Berlin Group) al nuestro."""
    raw_date = t.get("booking_date") or t.get("value_date") or t.get("transaction_date")
    amount = (t.get("transaction_amount") or {}).get("amount")
    if not raw_date or amount is None:
        return None
    value = abs(float(amount))
    if t.get("credit_debit_indicator") == "DBIT":
        value = -value
    remittance = t.get("remittance_information") or []
    if isinstance(remittance, str):
        remittance = [remittance]
    counterpart = (
        (t.get("creditor") or {}).get("name") if value < 0 else (t.get("debtor") or {}).get("name")
    )
    text = " ".join(x for x in [counterpart, *remittance] if x) or "Movimiento"
    return BankTransaction(
        date=date.fromisoformat(raw_date[:10]),
        description=" ".join(text.split())[:500],
        amount=round(value, 2),
        reference=t.get("entry_reference") or t.get("transaction_id"),
    )
