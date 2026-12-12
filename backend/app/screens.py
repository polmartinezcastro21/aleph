"""Filtros guardados del buscador de empresas.

Un filtro es una lista de reglas que deben cumplirse todas, sobre las mismas filas que ve el
buscador (app/api/analysis.screener). La app aplica las mismas reglas en el navegador
(frontend/src/screens.ts): si se cambia una, hay que cambiar la otra.

Si el filtro tiene el aviso activado, cada vez que se revisan las alertas se mira qué empresas lo
cumplen y se avisa de las que entran (las que lo cumplían la vez anterior no avisan).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SavedScreen, User

OPS = {"gte", "lte", "eq", "ne"}
TEXT_FIELDS = {"sector", "thesis", "moat"}
NUMBER_FIELDS = {"health", "stars", "piotroski", "altman", "fair_upside"}
PREFIXES = ("metrics.", "factors.")


def valid_field(field: str) -> bool:
    return field in TEXT_FIELDS | NUMBER_FIELDS or (
        field.startswith(PREFIXES) and field.split(".", 1)[1].isidentifier()
    )


def value_of(row: dict, field: str):
    if "." in field:
        group, key = field.split(".", 1)
        return (row.get(group) or {}).get(key)
    return row.get(field)


def passes(row: dict, rule: dict) -> bool:
    v, op, ref = value_of(row, rule["field"]), rule["op"], rule["value"]
    if op == "ne":
        return v != ref
    if v is None:
        return False
    if op == "eq":
        return v == ref
    if not isinstance(v, int | float) or not isinstance(ref, int | float):
        return False
    return v >= ref if op == "gte" else v <= ref


def matching(rows: list[dict], rules: list[dict]) -> list[dict]:
    return [r for r in rows if all(passes(r, rule) for rule in rules)]


def entries(session: Session, user: User, rows_for=None) -> list[tuple[SavedScreen, list[dict]]]:
    """Por cada filtro con aviso, las empresas que acaban de entrar. Actualiza `matches`."""
    if rows_for is None:
        from app.api.analysis import screener

        def rows_for(universe):
            return screener(session, universe)

    out = []
    screens = session.scalars(
        select(SavedScreen).where(SavedScreen.user_id == user.id, SavedScreen.alert)
    ).all()
    cache: dict[str, list[dict]] = {}
    for s in screens:
        if s.universe not in cache:
            # Como el buscador por defecto: sin las empresas con pocos datos.
            cache[s.universe] = [
                r for r in rows_for(s.universe)
                if (r.get("data_quality") or {}).get("level") != "baja"
            ]  # fmt: skip
        now = matching(cache[s.universe], s.rules)
        if s.matches is not None:
            before = set(s.matches)
            new = [r for r in now if r["id"] not in before]
            if new:
                out.append((s, new))
        s.matches = [r["id"] for r in now]
    session.commit()
    return out
