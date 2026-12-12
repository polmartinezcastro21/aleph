# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Guardar los datos macro y prepararlos para el panel (con su lectura en frases)."""

import re
from collections.abc import Callable
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.macro import GROUPS, SERIES, Series, sources
from app.models import MacroObservation

HISTORY_YEARS = 10


def update(
    session: Session, fetch: Callable = sources.fetch, progress=print
) -> dict[str, int | str]:
    """Descarga lo nuevo de cada serie. Si una fuente falla, se sigue con las demás."""
    last = dict(
        session.execute(
            select(MacroObservation.series, func.max(MacroObservation.date)).group_by(
                MacroObservation.series
            )
        ).all()
    )
    out: dict[str, int | str] = {}
    for s in SERIES:
        # Se vuelve a pedir el último mes y pico: los datos mensuales se revisan.
        since = (
            last[s.key] - timedelta(days=45)
            if s.key in last
            else date.today().replace(year=date.today().year - HISTORY_YEARS)
        )
        try:
            points = fetch(s, since)
        except Exception as e:  # noqa: BLE001 - una fuente caída no para las demás
            out[s.key] = f"error: {e}"
            progress(f"  {s.label}: no disponible ({e})")
            continue
        if points:
            rows = [{"series": s.key, "date": d, "value": v} for d, v in points]
            stmt = insert(MacroObservation).values(rows)
            session.execute(
                stmt.on_conflict_do_update(
                    index_elements=["series", "date"], set_={"value": stmt.excluded.value}
                )
            )
            session.commit()
        out[s.key] = len(points)
        progress(f"  {s.label}: {len(points)} datos")
    return out


def _thin(points: list[tuple[date, float]], today: date) -> list[tuple[date, float]]:
    """El último año, día a día; antes, un dato por semana (el gráfico no necesita más)."""
    recent = today - timedelta(days=366)
    out, seen = [], set()
    for d, v in reversed(points):
        week = d.isocalendar()[:2]
        if d >= recent or week not in seen:
            out.append((d, v))
            seen.add(week)
    return out[::-1]


def _ago(points: list[tuple[date, float]], days: int) -> float | None:
    target = points[-1][0] - timedelta(days=days)
    before = [v for d, v in points if d <= target]
    return before[-1] if before else None


# Series que solo tienen un dato cuando cambian (el BCE publica el día que mueve los tipos):
# el último valor sigue vigente hoy.
STEP = {"ecb_rate"}


def summarize(s: Series, points: list[tuple[date, float]], today: date) -> dict:
    if s.key in STEP and points and points[-1][0] < today:
        points = [*points, (today, points[-1][1])]
    latest = points[-1] if points else None

    def change(days: int):
        if not latest:
            return None
        old = _ago(points, days)
        if old is None:
            return None
        # Tipos e inflación: diferencia en puntos. Precios: variación en %.
        return latest[1] - old if s.unit == "%" else (latest[1] / old - 1 if old else None)

    return {
        "key": s.key,
        "label": s.label,
        "group": s.group,
        "unit": s.unit,
        "meaning": s.meaning,
        "higher": s.higher,
        "change_is_points": s.unit == "%",
        "value": latest[1] if latest else None,
        "date": latest[0] if latest else None,
        "change_1m": change(31),
        "change_1y": change(365),
        "history": [{"time": d.isoformat(), "value": round(v, 4)} for d, v in _thin(points, today)],
    }


def readings(latest: dict[str, float | None]) -> list[dict]:
    """Lo que dicen los datos juntos, en frases. tone: good, warn, bad o neutral."""
    out = []
    ecb, ea_cpi, es_cpi = latest.get("ecb_rate"), latest.get("ea_cpi"), latest.get("es_cpi")
    if ecb is not None and es_cpi is not None:
        real = ecb - es_cpi
        out.append({
            "title": "Tu dinero parado",
            "tone": "good" if real > 0.5 else "warn" if real > -0.5 else "bad",
            "text": f"Un depósito al tipo del BCE ({ecb:.2f} %) frente a la inflación en España ({es_cpi:.1f} %): "
            + (f"ganas poder de compra ({real:+.1f} puntos al año)." if real > 0 else f"pierdes poder de compra ({real:+.1f} puntos al año). Tener mucho dinero sin invertir sale caro."),
        })  # fmt: skip
    if ea_cpi is not None:
        gap = ea_cpi - 2
        out.append({
            "title": "Inflación frente al objetivo del BCE",
            "tone": "good" if abs(gap) <= 0.5 else "warn" if abs(gap) <= 1.5 else "bad",
            "text": f"En la zona euro está en el {ea_cpi:.1f} % (objetivo: 2 %). "
            + ("Está en el objetivo: no hay presión para mover los tipos." if abs(gap) <= 0.5 else "Por encima: el BCE tiende a mantener o subir tipos." if gap > 0 else "Por debajo: el BCE tiende a bajar tipos, lo que suele ayudar a bonos y bolsa."),
        })  # fmt: skip
    es10, ea10 = latest.get("es_10y"), latest.get("ea_10y")
    if es10 is not None and ea10 is not None:
        spread = (es10 - ea10) * 100
        out.append({
            "title": "Prima de riesgo de España",
            "tone": "good" if spread < 80 else "warn" if spread < 200 else "bad",
            "text": f"El bono español paga {spread:.0f} centésimas más que la media del euro. "
            + ("Es poco: los inversores se fían de España." if spread < 80 else "Algo de desconfianza." if spread < 200 else "Mucha desconfianza, como en las crisis de deuda."),
        })  # fmt: skip
    fed, us10 = latest.get("fed_rate"), latest.get("us_10y")
    if fed is not None and us10 is not None:
        curve = us10 - fed
        out.append({
            "title": "Curva de tipos de EE. UU.",
            "tone": "good" if curve > 0.25 else "warn" if curve > -0.25 else "bad",
            "text": f"El bono a 10 años ({us10:.2f} %) frente al tipo de la Fed ({fed:.2f} %): "
            + ("normal, a largo plazo se paga más." if curve > 0.25 else "plana: el mercado duda." if curve > -0.25 else "invertida. Históricamente ha avisado de recesiones (con 1-2 años de margen y no siempre)."),
        })  # fmt: skip
    vix = latest.get("vix")
    if vix is not None:
        out.append({
            "title": "Ánimo del mercado",
            "tone": "warn" if vix < 13 else "good" if vix < 20 else "warn" if vix < 30 else "bad",
            "text": f"El VIX está en {vix:.0f}. "
            + ("Mucha calma: suele durar, pero nadie espera sustos." if vix < 13 else "Normal." if vix < 20 else "Nervios: la bolsa se mueve más de lo habitual." if vix < 30 else "Pánico. Históricamente, los mejores años de bolsa han empezado en momentos así: no es momento de vender por miedo."),
        })  # fmt: skip
    if ea10 is not None:
        out.append({
            "title": "Renta fija frente a bolsa",
            "tone": "neutral",
            "text": f"Un bono del euro a 10 años te da un {ea10:.1f} % al año casi sin riesgo. La bolsa ha dado históricamente un 6-8 % con muchos altibajos: cuanto más pagan los bonos, menos compensa el riesgo de la bolsa.",
        })  # fmt: skip
    return out


def panel(session: Session, today: date | None = None) -> dict:
    today = today or date.today()
    since = today.replace(year=today.year - HISTORY_YEARS)
    rows = session.execute(
        select(MacroObservation.series, MacroObservation.date, MacroObservation.value)
        .where(MacroObservation.date >= since)
        .order_by(MacroObservation.series, MacroObservation.date)
    ).all()
    by_series: dict[str, list[tuple[date, float]]] = {}
    for key, d, v in rows:
        by_series.setdefault(key, []).append((d, float(v)))
    series = [summarize(s, by_series.get(s.key, []), today) for s in SERIES]
    latest = {s["key"]: s["value"] for s in series}
    updated = max((s["date"] for s in series if s["date"] and s["key"] not in STEP), default=None)
    # Decimales con coma, como se escriben en español.
    said = [r | {"text": re.sub(r"(\d)\.(\d)", r"\1,\2", r["text"])} for r in readings(latest)]
    return {"groups": GROUPS, "series": series, "readings": said, "updated": updated}
