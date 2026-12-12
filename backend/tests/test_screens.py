# ruff: noqa: E501 - datos de prueba más legibles en una línea
from datetime import date

from app import screens
from app.alerts import rules
from app.models import SavedScreen, User

A = {
    "id": 1,
    "name": "Alfa",
    "sector": "Technology",
    "thesis": "Números sólidos",
    "health": 4,
    "metrics": {"pe": 12.0},
    "factors": {"quality": 80},
}
B = {
    "id": 2,
    "name": "Beta",
    "sector": "Energy",
    "thesis": "Señales de peligro",
    "health": 2,
    "metrics": {"pe": None},
    "factors": {"quality": 30},
}
C = {
    "id": 3,
    "name": "Gamma",
    "sector": "Technology",
    "thesis": "Mixta",
    "health": 5,
    "metrics": {"pe": 30.0},
    "factors": {"quality": 90},
}


def test_reglas():
    barato = [{"field": "metrics.pe", "op": "lte", "value": 15}]
    assert screens.matching([A, B, C], barato) == [A]  # sin dato no cumple
    sin_peligro = [
        {"field": "thesis", "op": "ne", "value": "Señales de peligro"},
        {"field": "factors.quality", "op": "gte", "value": 70},
    ]
    assert screens.matching([A, B, C], sin_peligro) == [A, C]
    assert screens.matching(
        [A, B, C], [{"field": "sector", "op": "eq", "value": "Technology"}]
    ) == [A, C]


def test_campos_validos():
    assert screens.valid_field("metrics.pe") and screens.valid_field("health")
    assert not screens.valid_field("password") and not screens.valid_field("metrics.__class__.x")


def test_avisa_solo_de_las_que_entran(session):
    user = User(name="Ana", email="ana@example.com")
    session.add(user)
    session.flush()
    s = SavedScreen(
        user_id=user.id,
        name="Calidad",
        universe="es",
        rules=[{"field": "health", "op": "gte", "value": 4}],
        alert=True,
    )
    session.add(s)
    session.flush()
    assert screens.entries(session, user, lambda u: [A, B]) == []  # primera vez: solo se apunta
    assert s.matches == [1]
    out = screens.entries(session, user, lambda u: [A, B, C])
    assert [(x.id, [c["id"] for c in new]) for x, new in out] == [(s.id, [3])]
    d = rules.screen_entry(s.id, s.name, out[0][1], date(2026, 12, 12))
    assert d[0].title == "Gamma entra en tu filtro «Calidad»" and d[0].instrument_id == 3
