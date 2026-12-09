"""Informe mensual: datos (build_data) y PDF (render_pdf), por separado."""

import calendar
import io
import statistics
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts.engine import watched_ids
from app.config import ROOT_DIR
from app.lab.experiments import Prices
from app.models import (
    Alert,
    Instrument,
    NewsAnalysis,
    NewsItem,
    Portfolio,
    Price,
    UniverseMember,
    User,
)
from app.portfolio import service as portfolio_service

REPORTS_DIR = ROOT_DIR / "informes"
MONTHS = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


def month_bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def previous_month(today: date) -> tuple[int, int]:
    first = today.replace(day=1) - timedelta(days=1)
    return first.year, first.month


def report_path(year: int, month: int) -> Path:
    return REPORTS_DIR / f"informe-{year}-{month:02d}.pdf"


def _returns(session: Session, inst_id: int, start: date, end: date) -> dict:
    rows = session.execute(
        select(Price.date, Price.adj_close, Price.close)
        .where(
            Price.instrument_id == inst_id,
            Price.date <= end,
            Price.date >= date(start.year - 1, 12, 1),
        )
        .order_by(Price.date)
    ).all()
    p = Prices([(d, float(a if a is not None else c)) for d, a, c in rows])
    last = p.on_or_before(end)
    before_month = p.on_or_before(start - timedelta(days=1))
    year_start = p.on_or_before(date(start.year - 1, 12, 31))
    return {
        "last": last[1] if last else None,
        "last_date": last[0] if last else None,
        "month": last[1] / before_month[1] - 1 if last and before_month else None,
        "ytd": last[1] / year_start[1] - 1 if last and year_start else None,
    }


def build_data(session: Session, user: User, year: int, month: int) -> dict:
    start, end = month_bounds(year, month)
    data: dict = {
        "title": f"Informe de {MONTHS[month - 1]} de {year}",
        "period": (start, end),
        "generated": datetime.now(),
        "portfolios": [],
        "watched": [],
        "market": [],
        "alerts": [],
        "news_positive": [],
        "news_negative": [],
        "top_companies": [],
    }

    # Carteras: valor a fin de mes, rentabilidad del mes y desde el inicio.
    for p in session.scalars(select(Portfolio).where(Portfolio.user_id == user.id)):
        hist = [h for h in portfolio_service.history(session, p, None, today=end) if h.date <= end]
        if not hist:
            continue
        prev = [h for h in hist if h.date < start]
        twr_start = prev[-1].twr if prev else 0.0
        s = portfolio_service.summary(session, p, today=end)
        data["portfolios"].append(
            {
                "name": p.name,
                "kind": p.kind,
                "value": s.value,
                "invested": s.invested,
                "total_pnl": s.total_pnl,
                "month": (1 + hist[-1].twr) / (1 + twr_start) - 1 if prev else None,
                "twr": s.twr,
                "xirr": s.xirr,
                "positions": [
                    (v.instrument.name, v.market_value, v.weight, v.unrealized_pct)
                    for v in s.positions
                    if v.quantity > 0
                ],
                "history": [
                    (h.date, h.value, h.invested)
                    for h in hist
                    if h.date >= end - timedelta(days=365)
                ],
            }
        )

    # Lo que tiene o sigue el usuario.
    ids = watched_ids(session, user)
    for inst in session.scalars(
        select(Instrument).where(Instrument.id.in_(ids)).order_by(Instrument.name)
    ):
        data["watched"].append(
            {"name": inst.name, "type": inst.type, **_returns(session, inst.id, start, end)}
        )

    # Mercado: los índices del laboratorio.
    for inst in session.scalars(
        select(Instrument)
        .join(UniverseMember)
        .where(UniverseMember.universe == "lab")
        .order_by(Instrument.name)
    ):
        data["market"].append(
            {"name": inst.name, "currency": inst.currency, **_returns(session, inst.id, start, end)}
        )

    # Alertas del mes.
    t0 = datetime.combine(start, time.min, tzinfo=UTC)
    t1 = datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC)
    data["alerts"] = [
        {"date": a.created_at.date(), "severity": a.severity, "title": a.title}
        for a in session.scalars(
            select(Alert)
            .where(Alert.user_id == user.id, Alert.created_at >= t0, Alert.created_at < t1)
            .order_by(Alert.created_at)
        )
    ]

    # Noticias destacadas de lo que tiene o sigue.
    news = session.execute(
        select(NewsItem, NewsAnalysis, Instrument.name)
        .join(NewsAnalysis, NewsAnalysis.news_id == NewsItem.id)
        .join(Instrument, Instrument.id == NewsItem.instrument_id)
        .where(
            NewsItem.instrument_id.in_(ids),
            NewsAnalysis.relevant,
            NewsItem.published_at >= t0,
            NewsItem.published_at < t1,
        )
    ).all()
    rows = [
        {
            "company": name,
            "title": n.title,
            "source": n.source_name,
            "date": n.published_at.date(),
            "sentiment": float(a.sentiment),
        }
        for n, a, name in news
    ]
    data["news_positive"] = sorted(
        [r for r in rows if r["sentiment"] > 0], key=lambda r: -r["sentiment"]
    )[:6]
    data["news_negative"] = sorted(
        [r for r in rows if r["sentiment"] < 0], key=lambda r: r["sentiment"]
    )[:6]

    # Centro de análisis: mejores puntuaciones (con datos de hoy, no de fin de mes).
    from app.analysis.service import analyze_universe

    scored = []
    for a in analyze_universe(session, "es").values():
        vals = [fs.score for fs in a.factors.values() if fs.score is not None]
        if len(vals) >= 4 and a.data_quality["level"] != "baja":
            scored.append((statistics.fmean(vals), a.instrument.name, len(a.alerts)))
    data["top_companies"] = sorted(scored, reverse=True)[:10]
    return data


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def _pct(v: float | None) -> str:
    return "—" if v is None else f"{v:+.1%}".replace(".", ",")


def _eur(v: float | None) -> str:
    return "—" if v is None else f"{v:,.0f} €".replace(",", ".")


def _num(v: float | None) -> str:
    """Número con formato español: 1.234,56"""
    if v is None:
        return "—"
    return f"{v:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")


def _chart_portfolio(history: list[tuple[date, float, float]]) -> io.BytesIO:
    import matplotlib

    matplotlib.use("Agg")  # sin ventana: solo para generar la imagen
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 2.6), dpi=150)
    ax.plot([h[0] for h in history], [h[1] for h in history], color="#2563eb", label="Valor")
    ax.plot(
        [h[0] for h in history],
        [h[2] for h in history],
        color="#9aa1ad",
        linestyle="--",
        label="Dinero aportado",
    )
    ax.legend(frameon=False, fontsize=8)
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def render_pdf(data: dict, path: Path) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Image,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=20, spaceAfter=4)
    h2 = ParagraphStyle(
        "h2",
        parent=styles["Heading2"],
        fontSize=13,
        spaceBefore=14,
        textColor=colors.HexColor("#1e3a8a"),
    )
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.HexColor("#6a7180"))

    def table(rows, widths, align_right_from=1):
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#6a7180")),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#e3e6eb")),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#eef0f3")),
                    ("ALIGN", (align_right_from, 0), (-1, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        return t

    start, end = data["period"]
    story = [
        Paragraph(data["title"], h1),
        Paragraph(
            f"Del {start:%d/%m/%Y} al {end:%d/%m/%Y} · generado el "
            f"{data['generated']:%d/%m/%Y a las %H:%M}",
            small,
        ),
    ]

    story.append(Paragraph("Tus carteras", h2))
    if not data["portfolios"]:
        story.append(Paragraph("Aún no tienes operaciones en ninguna cartera.", body))
    for p in data["portfolios"]:
        kind = " (práctica)" if p["kind"] == "practice" else ""
        story.append(
            Paragraph(
                f"<b>{p['name']}</b>{kind}: valor {_eur(p['value'])} · "
                f"aportado {_eur(p['invested'])} · "
                f"ganancia {_eur(p['total_pnl'])} · este mes {_pct(p['month'])} · "
                f"desde el inicio {_pct(p['twr'])} (TIR anual {_pct(p['xirr'])})",
                body,
            )
        )
        if len(p["history"]) > 2:
            story.append(Image(_chart_portfolio(p["history"]), width=17 * cm, height=6.3 * cm))
        if p["positions"]:
            rows = [["Posición", "Valor", "Peso", "Ganancia"]] + [
                [Paragraph(n, body), _eur(v), f"{w:.0%}", _pct(g)] for n, v, w, g in p["positions"]
            ]
            story.append(table(rows, [9 * cm, 3 * cm, 2 * cm, 3 * cm]))

    if data["watched"]:
        story.append(Paragraph("Lo que tienes o sigues", h2))
        rows = [["Nombre", "Último precio", "Este mes", "En el año"]] + [
            [
                Paragraph(w["name"], body),
                _num(w["last"]),
                _pct(w["month"]),
                _pct(w["ytd"]),
            ]
            for w in data["watched"]
        ]
        story.append(table(rows, [9 * cm, 3 * cm, 2.5 * cm, 2.5 * cm]))

    if data["market"]:
        story.append(Paragraph("El mercado", h2))
        rows = [["Índice", "Moneda", "Este mes", "En el año"]] + [
            [m["name"], m["currency"], _pct(m["month"]), _pct(m["ytd"])] for m in data["market"]
        ]
        story.append(table(rows, [9 * cm, 2 * cm, 3 * cm, 3 * cm], align_right_from=2))

    story.append(Paragraph(f"Alertas del mes ({len(data['alerts'])})", h2))
    if data["alerts"]:
        rows = [["Fecha", "Tipo", "Alerta"]] + [
            [f"{a['date']:%d/%m}", a["severity"], Paragraph(a["title"], body)]
            for a in data["alerts"][:40]
        ]
        story.append(table(rows, [2 * cm, 2 * cm, 13 * cm], align_right_from=99))
    else:
        story.append(Paragraph("Ninguna alerta este mes.", body))

    if data["news_negative"] or data["news_positive"]:
        story.append(Paragraph("Noticias destacadas de lo que tienes o sigues", h2))
        story.append(Paragraph("Tono según la IA local, a partir del titular.", small))
        for label, items in (
            ("Más negativas", data["news_negative"]),
            ("Más positivas", data["news_positive"]),
        ):
            if items:
                story.append(Paragraph(f"<b>{label}</b>", body))
                for n in items:
                    story.append(
                        Paragraph(
                            f"{n['date']:%d/%m} · {n['company']}: {n['title']} "
                            f"<font color='#6a7180'>({n['source'] or '—'})</font>",
                            body,
                        )
                    )

    if data["top_companies"]:
        story.append(Paragraph("Centro de análisis: mejores puntuaciones hoy", h2))
        story.append(
            Paragraph(
                "Puntuación total con pesos iguales (0-100, percentil frente a la bolsa "
                "española). No es una recomendación: el Laboratorio muestra que funciona sobre "
                "todo para evitar empresas pequeñas en mal estado.",
                small,
            )
        )
        rows = [["Empresa", "Puntuación", "Alertas"]] + [
            [name, f"{score:.0f}", str(alerts)] for score, name, alerts in data["top_companies"]
        ]
        story.append(table(rows, [11 * cm, 3 * cm, 3 * cm]))

    story += [
        Spacer(1, 18),
        Paragraph(
            "Informe generado automáticamente por Cartera con datos gratuitos (Yahoo Finance, "
            "Google News, informes oficiales ESEF, BCE). Puede contener errores de las fuentes. "
            "No es asesoramiento financiero.",
            small,
        ),
    ]

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=data["title"],
        author="Cartera",
    )
    doc.build(story)
    return path


def generate(session: Session, user: User, year: int, month: int) -> Path:
    return render_pdf(build_data(session, user, year, month), report_path(year, month))
