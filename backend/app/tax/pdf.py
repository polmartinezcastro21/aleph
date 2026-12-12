"""Informe fiscal de un año en PDF, para tener a mano al hacer la declaración en Renta Web.

Se genera en memoria y se descarga directamente: no se guarda en el disco.
"""

import io
from datetime import datetime

from app.tax.service import TaxReport, is_spanish, monthly_breakdown

CATEGORY = {
    "stock": "Acciones cotizadas",
    "etf": "ETF (instituciones de inversión colectiva cotizadas)",
    "fund": "Fondos de inversión (reembolsos de IIC)",
}
BUCKET = {"gp": "ventas", "rcm": "dividendos"}


def eur(v: float | None) -> str:
    """Importe en formato español: 1.234,56 €"""
    if v is None:
        return "—"
    if abs(v) < 0.005:
        v = 0.0  # sin "-0,00 €"
    return f"{v:,.2f} €".replace(",", "#").replace(".", ",").replace("#", ".")


def num(v: float, decimals: int = 4) -> str:
    text = f"{v:,.{decimals}f}".replace(",", "#").replace(".", ",").replace("#", ".")
    return text.rstrip("0").rstrip(",") if "," in text else text


MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre"]  # fmt: skip


def render(report: TaxReport, year: int, owner: str, month: int | None = None) -> bytes:
    """Informe del año o, con `month`, de ese mes (con lo acumulado del año hasta entonces)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Table, TableStyle

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=19, spaceAfter=4)
    h2 = ParagraphStyle(
        "h2", parent=styles["Heading2"], fontSize=12.5, spaceBefore=14,
        textColor=colors.HexColor("#1e3a8a"),
    )  # fmt: skip
    h3 = ParagraphStyle("h3", parent=styles["Heading3"], fontSize=10, spaceBefore=8)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("small", parent=body, fontSize=7.5, textColor=colors.HexColor("#6a7180"))

    def table(rows, widths, right_from=1, bold_last=False):
        t = Table(rows, colWidths=widths, repeatRows=1)
        style = [
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#6a7180")),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#d5d9e0")),
            ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#eef0f3")),
            ("ALIGN", (right_from, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]
        if bold_last:
            style.append(("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"))
        t.setStyle(TableStyle(style))
        return t

    y = next((r for r in report.years if r.year == year), None)
    inst = report.instruments

    def in_period(d) -> bool:
        return d.year == year and (month is None or d.month == month)

    disposals = [d for d in report.disposals if in_period(d.date)]
    dividends = [d for d in report.dividends if in_period(d.date)]
    transfers = [t for t in report.transfers if in_period(t.date)]
    period = f"{MONTHS[month - 1]} de {year}" if month else str(year)

    story = [
        Paragraph(f"Informe fiscal: {period}", h1),
        Paragraph(
            f"Inversiones de {owner} para la declaración del IRPF (base del ahorro). "
            f"Generado el {datetime.now():%d/%m/%Y a las %H:%M} por Aleph.",
            small,
        ),
    ]

    if month:
        mt = next(
            (m for m in monthly_breakdown(report) if m.month == f"{year:04d}-{month:02d}"), None
        )
        story.append(Paragraph(f"Este mes ({MONTHS[month - 1]})", h2))
        rows = [
            ["Concepto", "Importe"],
            ["Resultado declarable de las ventas del mes", eur(mt.gains if mt else 0)],
            ["Dividendos del mes (neto de gastos)", eur(mt.dividends if mt else 0)],
            ["Retenciones del mes", eur(mt.withholding if mt else 0)],
            ["Impuesto estimado del año hasta este mes", eur(mt.ytd_tax if mt else 0)],
        ]
        story.append(table(rows, [12.5 * cm, 4 * cm]))
        story.append(Paragraph(f"Resumen del año {year} completo (hasta hoy)", h2))
    else:
        story.append(Paragraph("Resumen", h2))
    if y is None:
        story.append(Paragraph(f"En {year} no hubo ventas ni dividendos.", body))
    else:
        rows = [
            ["Concepto", "Importe"],
            ["Ganancias y pérdidas patrimoniales (ventas)", eur(y.gains)],
            ["Rendimientos del capital mobiliario (dividendos, neto de gastos)", eur(y.dividends)],
            ["Compensación entre ventas y dividendos (máx. 25 %)", eur(y.cross_compensation)],
            ["Base imponible del ahorro (tras compensar)", eur(y.base)],
            ["Cuota estimada (escala del ahorro)", eur(y.tax)],
            ["Deducción por doble imposición internacional", eur(-y.double_taxation)],
            ["Retenciones ya pagadas", eur(-y.withholding_es)],
            ["Resultado estimado de esta parte (+ a pagar, − a devolver)", eur(y.to_pay)],
        ]
        story.append(table(rows, [12.5 * cm, 4 * cm], bold_last=True))
        notes = []
        for c in y.carry_used:
            notes.append(f"Se usan {eur(c.amount)} de pérdidas de {BUCKET[c.bucket]} de {c.year}.")
        for c in y.carry_out:
            notes.append(
                f"Quedan {eur(c.amount)} de pérdidas de {BUCKET[c.bucket]} de {c.year} para "
                f"compensar hasta {c.year + 4}."
            )
        for c in y.carry_expired:
            notes.append(f"Caducan {eur(c.amount)} de pérdidas de {c.year} (más de 4 años).")
        for n in notes:
            story.append(Paragraph(n, body))

    story.append(Paragraph("Ventas (transmisiones)", h2))
    story.append(
        Paragraph(
            "Una fila por venta y, debajo, las compras que se vendieron (FIFO). Valor de "
            "transmisión = lo cobrado menos comisiones; valor de adquisición = lo pagado más "
            "comisiones. Todo en euros al cambio del día.",
            small,
        )
    )
    if not disposals:
        story.append(Paragraph("Sin ventas este año.", body))
    for kind, label in CATEGORY.items():
        group = [d for d in disposals if inst[d.instrument_id].type.value == kind]
        if not group:
            continue
        rows = [["Valor / ISIN", "Fecha", "Particip.", "Transmisión", "Adquisición", "Resultado",
                 "Declarable"]]  # fmt: skip
        for d in group:
            i = inst[d.instrument_id]
            rows.append([
                Paragraph(f"{i.name}<br/><font size=6.5>{i.isin or i.ticker}</font>", small),
                f"{d.date:%d/%m/%Y}", num(d.quantity), eur(d.proceeds), eur(d.cost),
                eur(d.gain), eur(d.taxable),
            ])  # fmt: skip
            for lot in d.lots:
                rows.append([
                    Paragraph(f"&nbsp;&nbsp;comprado el {lot.acquired:%d/%m/%Y}", small),
                    "", num(lot.quantity), "", eur(lot.cost), "", "",
                ])  # fmt: skip
            if d.blocked_loss < -0.005:
                rows.append([
                    Paragraph(
                        f"&nbsp;&nbsp;{eur(-d.blocked_loss)} de pérdida aplazados por la regla de "
                        "los dos meses (recompra de valores iguales)", small,
                    ), "", "", "", "", "", "",
                ])  # fmt: skip
        total = sum(d.taxable for d in group)
        rows.append(["Total " + label.split(" (")[0].lower(), "", "", "", "", "", eur(total)])
        story.append(Paragraph(label, h3))
        story.append(
            table(
                rows,
                [5.2 * cm, 1.8 * cm, 1.6 * cm, 2.2 * cm, 2.2 * cm, 2 * cm, 2 * cm],
                right_from=2,
                bold_last=True,
            )  # fmt: skip
        )

    story.append(Paragraph("Dividendos", h2))
    if not dividends:
        story.append(Paragraph("Sin dividendos este año.", body))
    else:
        rows = [["Valor", "Fecha", "Bruto", "Gastos", "Retención", "Origen"]]
        for d in dividends:
            i = inst[d.instrument_id]
            rows.append([
                Paragraph(i.name, small), f"{d.date:%d/%m/%Y}", eur(d.gross), eur(d.fees),
                eur(d.withholding), "España" if is_spanish(i) else "Extranjero",
            ])  # fmt: skip
        rows.append(["Total", "", eur(sum(d.gross for d in dividends)),
                     eur(sum(d.fees for d in dividends)),
                     eur(sum(d.withholding for d in dividends)), ""])  # fmt: skip
        story.append(
            table(rows, [6 * cm, 2 * cm, 2.3 * cm, 2 * cm, 2.3 * cm, 2.2 * cm], bold_last=True)
        )
        story.append(
            Paragraph(
                "La retención española se resta entera. Lo retenido en otro país se recupera "
                "como deducción por doble imposición, como mucho lo que pagarías aquí.",
                small,
            )
        )

    if transfers:
        story.append(Paragraph("Traspasos entre fondos (no tributan)", h2))
        rows = [["De", "A", "Fecha", "Valor", "Coste heredado"]]
        for t in transfers:
            rows.append([
                Paragraph(inst[t.from_instrument_id].name, small),
                Paragraph(inst[t.to_instrument_id].name, small),
                f"{t.date:%d/%m/%Y}", eur(t.value), eur(t.cost),
            ])  # fmt: skip
        story.append(table(rows, [5 * cm, 5 * cm, 2 * cm, 2.5 * cm, 2.5 * cm], right_from=2))

    story.append(
        KeepTogether(
            [
                Paragraph("Importante", h2),
                Paragraph(
                    "Es una estimación hecha con tus operaciones registradas en Aleph, no un "
                    "asesoramiento fiscal. Contrástala con los datos fiscales de la Agencia "
                    "Tributaria y los certificados de tu bróker. Solo incluye la base del ahorro "
                    "(el sueldo tributa aparte) y no tiene en cuenta pérdidas de años anteriores "
                    "a la app ni las retenciones de la gestora al reembolsar fondos españoles.",
                    body,
                ),
            ]
        )
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm, title=f"Informe fiscal {period}",
    )  # fmt: skip
    doc.build(story)
    return buf.getvalue()
