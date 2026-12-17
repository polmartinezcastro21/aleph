# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Reglas de alerta, como funciones puras: reciben datos y devuelven avisos.

Cada aviso lleva una clave (`key`): si ya existe una alerta con esa clave, no se repite.
Así una caída desde máximos se avisa una vez, no todos los días que dure.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from app.models import InstrumentType


@dataclass(frozen=True)
class Draft:
    kind: str
    severity: str  # "info", "aviso" o "grave"
    title: str
    detail: str
    key: str
    instrument_id: int | None = None


def daily_drop(
    inst_id: int, name: str, kind: InstrumentType, prices: list[tuple[date, float]]
) -> list[Draft]:
    """Caída fuerte en un solo día (en fondos y ETFs el umbral es menor: se mueven menos)."""
    if len(prices) < 2:
        return []
    (d0, p0), (d1, p1) = prices[-2], prices[-1]
    change = p1 / p0 - 1
    threshold = -0.03 if kind in (InstrumentType.FUND, InstrumentType.ETF) else -0.05
    if change > threshold:
        return []
    severity = "grave" if change <= 2 * threshold else "aviso"
    return [
        Draft(
            "caida_dia",
            severity,
            f"{name} cae un {-change:.1%} en un día",
            f"Del {d0:%d/%m} al {d1:%d/%m}: de {p0:,.2f} a {p1:,.2f}.",
            f"caida_dia:{inst_id}:{d1}",
            inst_id,
        )
    ]


def drawdown_from_high(
    inst_id: int, name: str, prices: list[tuple[date, float]], threshold: float = -0.2
) -> list[Draft]:
    """Caída de un X % o más desde el máximo del último año. Se avisa una vez por máximo."""
    if len(prices) < 20:
        return []
    last_day, last = prices[-1]
    window = [(d, p) for d, p in prices if (last_day - d).days <= 365]
    peak_day, peak = max(window, key=lambda x: x[1])
    dd = last / peak - 1
    if dd > threshold:
        return []
    return [
        Draft(
            "caida_maximo",
            "grave" if dd <= 2 * threshold else "aviso",
            f"{name} está un {-dd:.0%} por debajo de su máximo del último año",
            f"Máximo de {peak:,.2f} el {peak_day:%d/%m/%Y}; ahora {last:,.2f}.",
            f"caida_maximo:{inst_id}:{peak_day}",
            inst_id,
        )
    ]


@dataclass
class AnalystSnap:
    date: date
    target_mean: float | None
    analyst_count: int | None
    recommendation_mean: float | None


def analyst_change(inst_id: int, name: str, snaps: list[AnalystSnap]) -> list[Draft]:
    """Cambio del precio objetivo medio (≥ 10 %) o de la recomendación frente a hace ≥ 7 días."""
    if len(snaps) < 2:
        return []
    snaps = sorted(snaps, key=lambda s: s.date)
    now = snaps[-1]
    before = next((s for s in reversed(snaps) if (now.date - s.date).days >= 7), None)
    if before is None:
        return []
    out = []
    if now.target_mean and before.target_mean:
        change = now.target_mean / before.target_mean - 1
        if abs(change) >= 0.10:
            verb = "suben" if change > 0 else "bajan"
            count = now.analyst_count or "?"
            out.append(
                Draft(
                    "analistas",
                    "info" if change > 0 else "aviso",
                    f"Los analistas {verb} el precio objetivo de {name} un {abs(change):.0%}",
                    f"De {before.target_mean:,.2f} a {now.target_mean:,.2f} "
                    f"({before.date:%d/%m} → {now.date:%d/%m}, {count} analistas).",
                    f"analistas:objetivo:{inst_id}:{now.date}",
                    inst_id,
                )
            )
    if now.recommendation_mean and before.recommendation_mean:
        delta = now.recommendation_mean - before.recommendation_mean  # 1 = compra fuerte
        if abs(delta) >= 0.5:
            better = delta < 0
            verb = "mejoran" if better else "empeoran"
            out.append(
                Draft(
                    "analistas",
                    "info" if better else "aviso",
                    f"Los analistas {verb} su recomendación de {name}",
                    f"Recomendación media de {before.recommendation_mean:.1f} a "
                    f"{now.recommendation_mean:.1f} (1 = compra fuerte, 5 = venta fuerte).",
                    f"analistas:recomendacion:{inst_id}:{now.date}",
                    inst_id,
                )
            )
    return out


def risk_signals(inst_id: int, name: str, signals: list[str]) -> list[Draft]:
    """Señales de riesgo del Centro de análisis. Cada señal distinta se avisa una sola vez."""
    return [
        Draft(
            "riesgo",
            "aviso",
            f"{name}: {s[0].lower()}{s[1:]}",
            "Señal detectada por el Centro de análisis. Revisa la ficha de la empresa.",
            f"riesgo:{inst_id}:{s[:120]}",
            inst_id,
        )
        for s in signals
    ]


def estimate_revision(
    inst_id: int, name: str, revision_30d: float | None, month: str, threshold: float = 0.05
) -> list[Draft]:
    """Los analistas cambian mucho su previsión de beneficio en un mes (se avisa una vez al mes)."""
    if revision_30d is None or abs(revision_30d) < threshold:
        return []
    up = revision_30d > 0
    pct = f"{abs(revision_30d) * 100:.0f}".replace(".", ",")
    return [
        Draft(
            "revisiones",
            "info" if up else "aviso",
            f"{name}: los analistas {'suben' if up else 'bajan'} un {pct} % "
            "su previsión de beneficio",
            "Cambio de la previsión de beneficio por acción en los últimos 30 días (este año y el "
            "siguiente). Las revisiones suelen anticipar cómo va la cotización.",
            f"revisiones:{inst_id}:{month}:{'up' if up else 'down'}",
            inst_id,
        )
    ]


def insider_buy(inst_id: int, name: str, trades: list, today) -> list[Draft]:
    """Un directivo ha comprado acciones en las últimas dos semanas (cada compra, una vez)."""
    out = []
    for tr in trades:
        if tr.kind != "compra" or (today - tr.date).days > 14:
            continue
        value = f" por {float(tr.value):,.0f}".replace(",", ".") if tr.value else ""
        out.append(Draft(
            "directivos", "info",
            f"{name}: un directivo ha comprado acciones{value}",
            f"{tr.insider}{f' ({tr.position})' if tr.position else ''} "
            f"compró el {tr.date:%d/%m/%Y}. Los directivos venden por muchos motivos, "
            "pero compran cuando creen que la acción va a subir.",
            f"directivos:{inst_id}:{tr.key}", inst_id,
        ))  # fmt: skip
    return out


def thesis_danger(
    inst_id: int, name: str, verdict: str, failed: list[str], year: int
) -> list[Draft]:
    """La empresa pasa a «Señales de peligro» en la Prueba de la tesis (se avisa una vez al año:
    con las cuentas anuales nuevas puede cambiar)."""
    if verdict != "Señales de peligro":
        return []
    return [
        Draft(
            "tesis",
            "grave",
            f"{name}: señales de peligro en la Prueba de la tesis",
            "Fallan a la vez varias preguntas importantes: "
            + "; ".join(failed[:4]).lower()
            + ". En el Laboratorio, estas empresas lo hicieron peor de media al año siguiente.",
            f"tesis:{inst_id}:{year}",
            inst_id,
        )
    ]


@dataclass
class NewsLite:
    id: int
    title: str
    source: str | None
    published: date
    sentiment: float


def negative_news(inst_id: int, name: str, news: list[NewsLite], today: date) -> list[Draft]:
    """Noticias relevantes muy negativas (tono ≤ -0,5) de los últimos 3 días."""
    return [
        Draft(
            "noticia",
            "grave" if n.sentiment <= -1 else "aviso",
            f"Noticia negativa sobre {name}",
            f"«{n.title}» ({n.source or 'medio desconocido'})",
            f"noticia:{n.id}",
            inst_id,
        )
        for n in news
        if n.sentiment <= -0.5 and today - n.published <= timedelta(days=3)
    ]


def update_errors(errors: int, total: int, today: date) -> list[Draft]:
    """Avisa si la actualización de datos ha fallado bastante (posible cambio en una fuente)."""
    if errors == 0:
        return []
    severity = "grave" if total and errors / total > 0.2 else "info"
    return [
        Draft(
            "sistema",
            severity,
            f"La actualización de datos ha tenido {errors} errores",
            f"{errors} de {total} descargas de las últimas 24 horas fallaron. Si se repite, "
            "puede que una fuente haya cambiado.",
            f"sistema:{today}",
        )
    ]


def screen_entry(
    screen_id: int, screen_name: str, companies: list[dict], today: date
) -> list[Draft]:
    """Empresas que acaban de entrar en un filtro guardado."""
    return [
        Draft(
            "filtro",
            "info",
            f"{c['name']} entra en tu filtro «{screen_name}»",
            "Ahora cumple todas las reglas del filtro. Ábrela para ver si merece la pena.",
            f"filtro:{screen_id}:{c['id']}:{today.isoformat()}",
            c["id"],
        )
        for c in companies
    ]


LAB_READY_DAYS = 120  # unos 4 meses de historia


def lab_ready(estimates_days: int, strategy_months: int) -> list[Draft]:
    """Aviso (una sola vez) de que ya se puede comprobar en el Laboratorio lo que pedía tiempo."""
    out = []
    if estimates_days >= LAB_READY_DAYS:
        out.append(Draft(
            "laboratorio", "info",
            "Ya se puede comprobar el factor «Revisiones» en el Laboratorio",
            f"Hay {estimates_days} días de previsiones de analistas guardadas: suficiente "
            "para ver si las "
            "empresas a las que les suben las previsiones lo hacen mejor. Pídeselo a Claude.",
            "laboratorio:revisiones",
        ))  # fmt: skip
    if strategy_months >= 4:
        out.append(Draft(
            "laboratorio", "info",
            "Las estrategias en directo ya llevan 4 meses",
            "Mira en Pruebas → Estrategias cuáles van por delante de «Todas». "
            "Aún es poco tiempo para "
            "conclusiones firmes, pero ya se ven tendencias.",
            "laboratorio:estrategias",
        ))  # fmt: skip
    return out


# ---------- Entrenador del inversor en fondos ----------

REBALANCE_DRIFT = 0.05  # 5 puntos fuera del reparto objetivo


def rebalance_drift(
    portfolio_id: int, name: str, max_drift: float, worst: str, today: date
) -> list[Draft]:
    """Tu cartera se ha alejado de tu reparto objetivo: toca rebalancear (un aviso al mes como mucho)."""
    if max_drift < REBALANCE_DRIFT:
        return []
    return [Draft(
        "rebalanceo", "aviso",
        f"Tu cartera «{name}» se ha desviado de tu reparto",
        f"{worst} está {max_drift * 100:.0f} puntos lejos de su peso objetivo. Para volver a tu reparto, "
        "en Objetivos y plan Aleph te dice qué comprar con tu próxima aportación (sin vender, si se puede).",
        f"rebalanceo:{portfolio_id}:{today:%Y-%m}",
    )]  # fmt: skip


def monthly_contribution(portfolio_id: int, name: str, today: date) -> list[Draft]:
    """Recordatorio de la aportación del mes, los primeros días de cada mes."""
    if today.day > 5:
        return []
    return [Draft(
        "aportacion", "info",
        f"Toca aportar este mes a «{name}»",
        "Si haces tu aportación periódica, en Objetivos y plan Aleph te dice cuánto poner en cada fondo "
        "para mantener tu reparto. Aportar siempre, suba o baje la bolsa, es lo que mejor funciona.",
        f"aportacion:{portfolio_id}:{today:%Y-%m}",
    )]  # fmt: skip


MARKET_DROPS = (0.10, 0.20, 0.30)


def market_drop(drawdown: float, peak: date) -> list[Draft]:
    """La bolsa mundial ha caído mucho desde su máximo: un mensaje de calma (uno por nivel y caída)."""
    level = max((d for d in MARKET_DROPS if drawdown <= -d), default=None)
    if level is None:
        return []
    msgs = {
        0.10: "Pasa casi todos los años: desde 1980, la bolsa mundial ha caído un 10 % o más en la mitad de los años y aun así ha subido en la mayoría.",
        0.20: "Ha pasado unas 8 veces desde 1970 y la bolsa siempre se ha recuperado, normalmente en 1-3 años. Vender ahora suele ser el peor error.",
        0.30: "Es una caída grande, como en 2008 o 2020. Quien siguió aportando en esas crisis fue quien más ganó después.",
    }  # fmt: skip
    return [Draft(
        "calma", "aviso" if level >= 0.20 else "info",
        f"La bolsa mundial ha caído un {abs(drawdown) * 100:.0f} % desde su máximo",
        msgs[level] + " Si tu reparto encaja con tu plazo, no hace falta hacer nada; si sobra dinero, es buen momento para aportar.",
        f"calma:{int(level * 100)}:{peak.isoformat()}",
    )]  # fmt: skip
