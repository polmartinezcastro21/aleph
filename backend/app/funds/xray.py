# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Rayos X de una cartera: qué tienes de verdad sumando lo que hay dentro de cada fondo.

- Empresas: las 10 mayores de cada fondo (es lo que publica la fuente gratuita) por lo que
  tienes en él, más las acciones que tengas directamente.
- Sectores y tipo de activo (acciones, bonos, liquidez): los que publica cada fondo.
- Zonas del mundo: aproximadas según el índice que copia cada fondo (el MSCI World es ~72 %
  EE. UU., etc.), porque la fuente no da los países.
- Solapamiento entre fondos: cuánto de lo que tiene uno lo tiene también el otro, por zonas.
  Dos fondos del MSCI World son casi lo mismo: tenerlos juntos no diversifica.
"""

from dataclasses import dataclass

# Reparto aproximado por zonas del índice que copia cada categoría de fondo (finales de 2026).
REGIONS_BY_CATEGORY: dict[str, dict[str, float]] = {
    "global": {"EE. UU.": 0.72, "Europa": 0.15, "Japón": 0.05, "Otros desarrollados": 0.08},
    "global_all": {
        "EE. UU.": 0.63,
        "Europa": 0.13,
        "Japón": 0.05,
        "Emergentes": 0.11,
        "Otros desarrollados": 0.08,
    },
    "sp500": {"EE. UU.": 1.0},
    "emerging": {"Emergentes": 1.0},
    "europe": {"Europa": 1.0},
    "eurozone": {"Europa": 1.0},
    "japan": {"Japón": 1.0},
    "small_cap": {"EE. UU.": 0.60, "Europa": 0.15, "Japón": 0.11, "Otros desarrollados": 0.14},
    "global_bonds": {
        "EE. UU.": 0.40,
        "Europa": 0.27,
        "Japón": 0.10,
        "Otros desarrollados": 0.15,
        "Emergentes": 0.08,
    },
    "euro_gov_bonds": {"Europa": 1.0},
}

EUROPE = {
    "Spain", "France", "Germany", "Italy", "Netherlands", "Portugal", "Belgium", "Ireland",
    "United Kingdom", "Switzerland", "Sweden", "Denmark", "Norway", "Finland", "Austria",
    "Luxembourg", "Greece", "Poland",
}  # fmt: skip
EMERGING = {
    "China",
    "India",
    "Brazil",
    "Mexico",
    "Taiwan",
    "South Korea",
    "South Africa",
    "Indonesia",
    "Chile",
}

# Sectores de los fondos (claves de la fuente) con los mismos nombres que los de las empresas.
FUND_SECTORS = {
    "technology": "Technology",
    "financial_services": "Financial Services",
    "healthcare": "Healthcare",
    "industrials": "Industrials",
    "consumer_cyclical": "Consumer Cyclical",
    "consumer_defensive": "Consumer Defensive",
    "communication_services": "Communication Services",
    "energy": "Energy",
    "utilities": "Utilities",
    "realestate": "Real Estate",
    "basic_materials": "Basic Materials",
}

ASSETS = {
    "stockPosition": "Acciones",
    "bondPosition": "Bonos",
    "cashPosition": "Liquidez",
    "otherPosition": "Otros",
    "preferredPosition": "Otros",
    "convertiblePosition": "Otros",
}


@dataclass
class Holding:
    """Una inversión de la cartera, con su valor en euros y lo que se sabe de su contenido."""

    id: int
    name: str
    ticker: str
    kind: str  # fund, etf, stock
    value: float  # en euros
    category: str | None = None  # de los fondos
    top_holdings: list[dict] | None = None
    sectors: dict[str, float] | None = None
    asset_classes: dict[str, float] | None = None
    sector: str | None = None  # de las acciones
    country: str | None = None


def region_of_country(country: str | None) -> str:
    if country in ("United States", "USA"):
        return "EE. UU."
    if country in EUROPE:
        return "Europa"
    if country == "Japan":
        return "Japón"
    if country in EMERGING:
        return "Emergentes"
    return "Otros desarrollados" if country else "Sin datos"


def regions(h: Holding) -> dict[str, float]:
    if h.kind == "stock":
        return {region_of_country(h.country): 1.0}
    return REGIONS_BY_CATEGORY.get(h.category or "", {"Sin datos": 1.0})


def _add(acc: dict[str, float], key: str, amount: float) -> None:
    acc[key] = acc.get(key, 0.0) + amount


def _shares(acc: dict[str, float], total: float) -> list[dict]:
    return [
        {"name": k, "value": round(v, 2), "weight": v / total}
        for k, v in sorted(acc.items(), key=lambda kv: -kv[1])
        if v > 0.005 * total
    ]


def overlap(a: Holding, b: Holding) -> float:
    """Parte común de dos fondos (0 a 1), por zonas y tipo de activo."""
    ra, rb = regions(a), regions(b)
    by_region = sum(min(ra.get(k, 0), rb.get(k, 0)) for k in set(ra) | set(rb))
    bonds_a = (a.asset_classes or {}).get("bondPosition", 0) > 0.5
    bonds_b = (b.asset_classes or {}).get("bondPosition", 0) > 0.5
    if bonds_a != bonds_b:  # uno de bonos y otro de acciones no se pisan
        return 0.0
    # Pequeñas empresas frente a grandes: mismas zonas, distintas empresas.
    if (a.category == "small_cap") != (b.category == "small_cap"):
        by_region *= 0.1
    return by_region


def xray(holdings: list[Holding]) -> dict:
    holdings = [h for h in holdings if h.value > 0]
    total = sum(h.value for h in holdings)
    if total <= 0:
        return {"total": 0, "holdings": 0}

    assets: dict[str, float] = {}
    sectors: dict[str, float] = {}
    zones: dict[str, float] = {}
    companies: dict[str, dict] = {}
    funds_value = covered = 0.0

    for h in holdings:
        for zone, w in regions(h).items():
            _add(zones, zone, h.value * w)
        if h.kind == "stock":
            _add(assets, "Acciones", h.value)
            _add(sectors, h.sector or "Sin datos", h.value)
            key = h.ticker.split(".")[0].upper()
            c = companies.setdefault(key, {"name": h.name, "value": 0.0, "via": []})
            c["value"] += h.value
            c["via"].append("directa")
            continue
        funds_value += h.value
        ac = h.asset_classes or {"stockPosition": 1.0}
        for k, w in ac.items():
            if w and w > 0:
                _add(assets, ASSETS.get(k, "Otros"), h.value * w)
        stock_part = ac.get("stockPosition", 0) or 0
        sec = h.sectors or {}
        if sec and stock_part > 0:
            known = sum(v for v in sec.values() if v)
            for k, w in sec.items():
                if w:
                    _add(sectors, FUND_SECTORS.get(k, k), h.value * stock_part * w / known)
        for th in h.top_holdings or []:
            w = th.get("weight") or 0
            if w <= 0:
                continue
            key = str(th.get("symbol") or th.get("name")).split(".")[0].upper()
            c = companies.setdefault(key, {"name": th.get("name") or key, "value": 0.0, "via": []})
            c["value"] += h.value * w
            c["via"].append(h.name)
            covered += h.value * w

    top = sorted(companies.values(), key=lambda c: -c["value"])[:15]
    funds = [h for h in holdings if h.kind != "stock"]
    pairs = []
    for i, a in enumerate(funds):
        for b in funds[i + 1 :]:
            pairs.append({"a": a.name, "b": b.name, "overlap": overlap(a, b)})
    pairs.sort(key=lambda p: -p["overlap"])

    zone_list = _shares(zones, total)
    company_list = [
        {
            "name": c["name"],
            "value": round(c["value"], 2),
            "weight": c["value"] / total,
            "via": sorted(set(c["via"])),
        }
        for c in top
    ]
    return {
        "total": round(total, 2),
        "holdings": len(holdings),
        "assets": _shares(assets, total),
        "zones": zone_list,
        "sectors": _shares(sectors, total),
        "companies": company_list,
        "overlaps": pairs,
        # Qué parte de lo que tienes en fondos se ve en sus 10 mayores empresas.
        "top_coverage": covered / funds_value if funds_value else None,
        "notes": notes(zone_list, company_list, pairs, total),
    }


def notes(zones: list[dict], companies: list[dict], pairs: list[dict], total: float) -> list[dict]:
    """Lo más importante en frases. tone: good, warn o neutral."""
    out = []
    us = next((z["weight"] for z in zones if z["name"] == "EE. UU."), 0)
    if us >= 0.6:
        out.append(
            {
                "tone": "warn",
                "text": f"El {us:.0%} de tu dinero está en EE. UU. Es lo normal en un fondo mundial (es la mayor bolsa), pero dependes mucho de un solo país y del dólar.",
            }
        )
    elif zones and zones[0]["weight"] >= 0.8:
        out.append(
            {
                "tone": "warn",
                "text": f"El {zones[0]['weight']:.0%} está en una sola zona ({zones[0]['name']}): poco repartido por el mundo.",
            }
        )
    else:
        out.append({"tone": "good", "text": "Tu dinero está bien repartido por zonas del mundo."})
    if companies:
        c = companies[0]
        tone = "warn" if c["weight"] > 0.1 else "neutral"
        out.append(
            {
                "tone": tone,
                "text": f"Tu mayor empresa, sumando todos tus fondos, es {c['name']}: {c['weight']:.1%} de tu cartera ({c['value']:,.0f} €).".replace(
                    ",", "."
                ),
            }
        )
    twins = [p for p in pairs if p["overlap"] >= 0.7]
    for p in twins[:2]:
        out.append(
            {
                "tone": "warn",
                "text": f"«{p['a']}» y «{p['b']}» se parecen en un {p['overlap']:.0%}: tenerlos juntos apenas reparte el riesgo (y si cobran comisiones distintas, quizá te sobre uno).",
            }
        )
    if pairs and not twins:
        out.append(
            {
                "tone": "good",
                "text": "Tus fondos se complementan: ninguna pareja se parece demasiado.",
            }
        )
    return out
