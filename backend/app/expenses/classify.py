"""Clasifica los movimientos del banco en categorías, sin internet y sin IA.

Orden: primero las reglas que ha aprendido de ti (cuando corriges una categoría), después
una lista de comercios conocidos en España. Lo que no encaja se queda sin categoría (y se
puede pasar por la IA local).
"""

import re
from dataclasses import dataclass

from app.importers.parse import norm
from app.models import CategoryKind

E, IN, T = CategoryKind.EXPENSE, CategoryKind.INCOME, CategoryKind.TRANSFER

# Categorías iniciales: (nombre, tipo, palabras clave sin tildes).
DEFAULT_CATEGORIES: list[tuple[str, CategoryKind, list[str]]] = [  # fmt: skip
    (
        "Supermercado",
        E,
        [
            "mercadona",
            "carrefour",
            "lidl",
            "aldi",
            "dia",
            "eroski",
            "alcampo",
            "consum",
            "caprabo",
            "bonpreu",
            "bon preu",
            "condis",
            "hipercor",
            "supercor",
            "ahorramas",
            "spar",
            "froiz",
            "gadis",
            "coviran",
            "supermercado",
            "super",
            "carniceria",
            "fruteria",
            "panaderia",
        ],
    ),
    (
        "Restaurantes",
        E,
        [
            "restaurante",
            "rest",
            "bar",
            "cafeteria",
            "cafe",
            "glovo",
            "just eat",
            "uber eats",
            "deliveroo",
            "mcdonalds",
            "mcdonald s",
            "burger king",
            "telepizza",
            "dominos",
            "kfc",
            "starbucks",
            "tgb",
            "100 montaditos",
            "vips",
            "foster",
            "taberna",
            "pizzeria",
        ],
    ),
    (
        "Transporte",
        E,
        [
            "renfe",
            "metro",
            "tmb",
            "emt",
            "fgc",
            "cabify",
            "uber",
            "bolt",
            "blablacar",
            "repsol",
            "cepsa",
            "bp",
            "galp",
            "shell",
            "gasolinera",
            "parking",
            "aparcamiento",
            "autopista",
            "peaje",
            "alsa",
            "iryo",
            "ouigo",
            "bicing",
            "taxi",
            "moeve",
        ],
    ),
    ("Vivienda", E, ["alquiler", "hipoteca", "comunidad de propietarios", "ibi"]),
    (
        "Suministros",
        E,
        [
            "endesa",
            "iberdrola",
            "naturgy",
            "holaluz",
            "totalenergies",
            "aigues",
            "canal de isabel",
            "agua",
            "movistar",
            "vodafone",
            "orange",
            "digi",
            "pepephone",
            "simyo",
            "lowi",
            "jazztel",
            "masmovil",
            "yoigo",
            "finetwork",
            "o2",
            "butano",
        ],
    ),
    (
        "Suscripciones",
        E,
        [
            "netflix",
            "spotify",
            "hbo",
            "disney",
            "prime video",
            "amazon prime",
            "apple com",
            "icloud",
            "google one",
            "youtube",
            "dazn",
            "filmin",
            "chatgpt",
            "openai",
            "anthropic",
            "claude ai",
            "github",
            "microsoft 365",
            "adobe",
        ],
    ),
    (
        "Compras",
        E,
        [
            "amazon",
            "amzn",
            "zara",
            "primark",
            "mango",
            "decathlon",
            "el corte ingles",
            "ikea",
            "mediamarkt",
            "media markt",
            "aliexpress",
            "shein",
            "fnac",
            "pccomponentes",
            "h m",
            "pull bear",
            "bershka",
            "leroy merlin",
            "temu",
            "wallapop",
        ],
    ),
    (
        "Salud",
        E,
        [
            "farmacia",
            "dentista",
            "dental",
            "clinica",
            "hospital",
            "optica",
            "sanitas",
            "adeslas",
            "dkv",
            "fisioterap",
            "psicolog",
        ],
    ),
    (
        "Ocio",
        E,
        [
            "cine",
            "cinesa",
            "yelmo",
            "teatro",
            "ticketmaster",
            "entradas",
            "gimnasio",
            "gym",
            "basic fit",
            "dir",
            "steam",
            "playstation",
            "nintendo",
            "concierto",
            "museo",
        ],
    ),
    (
        "Educación",
        E,
        [
            "universitat",
            "universidad",
            "matricula",
            "udemy",
            "coursera",
            "libreria",
            "academia",
            "autoescuela",
        ],
    ),
    (
        "Viajes",
        E,
        [
            "booking",
            "airbnb",
            "ryanair",
            "vueling",
            "iberia",
            "easyjet",
            "hotel",
            "expedia",
            "edreams",
            "hostel",
        ],
    ),
    (
        "Comisiones y seguros",
        E,
        [
            "comision",
            "seguro",
            "mapfre",
            "mutua",
            "linea directa",
            "allianz",
            "axa",
            "reale",
        ],
    ),
    ("Otros gastos", E, []),
    ("Nómina", IN, ["nomina", "salario", "haberes", "beca"]),
    ("Otros ingresos", IN, ["devolucion", "reembolso", "intereses", "abono"]),
    (
        "Ahorro e inversión",
        T,
        [
            "myinvestor",
            "inversis",
            "indexa",
            "trade republic",
            "degiro",
            "interactive brokers",
            "traspaso",
            "aportacion plan",
            "plan de pensiones",
            "fondo de inversion",
        ],
    ),
]

KEYWORDS = {name: words for name, _, words in DEFAULT_CATEGORIES}

# Palabras de relleno de los conceptos bancarios que no dicen nada del comercio.
FILLER = {
    "compra", "compras", "pago", "pagos", "tarjeta", "tarj", "tj", "con", "en", "de", "del", "la",
    "el", "los", "las", "recibo", "adeudo", "cargo", "transferencia", "transf", "trf", "a", "por",
    "favor", "fecha", "operacion", "num", "n", "ref", "sepa", "domiciliacion", "domiciliado",
    "contactless", "movil", "apple", "pay", "google", "bizum", "enviado", "recibido", "es",
    "sl", "sa", "slu", "s", "l", "www", "com",
}  # fmt: skip


def merchant_key(description: str, words: int = 3) -> str:
    """El "nombre del comercio" de un concepto: sin relleno, números ni fechas.

    "COMPRA TARJ. 4B*1234 MERCADONA VALENCIA 12/03" → "mercadona valencia"
    """
    tokens = [
        t
        for t in norm(description).split()
        if t not in FILLER and not re.search(r"\d", t) and len(t) > 1
    ]
    return " ".join(tokens[:words])


def _contains(text: str, word: str) -> bool:
    # Palabras cortas ("bar", "dia") tienen que ir enteras; las largas pueden empezar palabra.
    pattern = rf"\b{re.escape(word)}\b" if len(word) <= 4 else rf"\b{re.escape(word)}"
    return re.search(pattern, text) is not None


@dataclass(frozen=True)
class CategoryInfo:
    id: int
    name: str
    kind: CategoryKind


@dataclass(frozen=True)
class Rule:
    pattern: str
    category_id: int


def _fits(kind: CategoryKind, amount: float) -> bool:
    """Un gasto no puede ir a una categoría de ingresos, ni al revés."""
    if kind == CategoryKind.EXPENSE:
        return amount < 0
    if kind == CategoryKind.INCOME:
        return amount > 0
    return True


def classify(
    description: str,
    amount: float,
    categories: list[CategoryInfo],
    rules: list[Rule],
) -> tuple[int | None, str | None]:
    """Devuelve (id de la categoría, "rule" o "keyword") o (None, None) si no se sabe."""
    text = norm(description)
    by_id = {c.id: c for c in categories}
    for rule in sorted(rules, key=lambda r: -len(r.pattern)):  # la regla más concreta gana
        cat = by_id.get(rule.category_id)
        if cat and _contains(text, rule.pattern) and _fits(cat.kind, amount):
            return cat.id, "rule"
    best: tuple[int, int] | None = None  # (longitud de la palabra, id)
    for cat in categories:
        if not _fits(cat.kind, amount):
            continue
        for word in KEYWORDS.get(cat.name, []):
            if _contains(text, word) and (best is None or len(word) > best[0]):
                best = (len(word), cat.id)
    if best:
        return best[1], "keyword"
    return None, None
