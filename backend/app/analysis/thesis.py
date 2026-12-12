# ruff: noqa: E501 - frases largas en español, más claras en una línea
"""Prueba de la tesis: ¿los números respaldan lo que se dice de una empresa?

Nace de analizar Amper y Nextil (dic-2026), dos empresas de las que «se dice que son buenas»:
mucha historia (defensa, adquisiciones) y cotización al alza, pero números que no la respaldan
todavía. De ahí salen diez preguntas que se pueden hacer a cualquier empresa:

1. ¿Genera dinero de verdad? (caja libre positiva)
2. ¿El beneficio se convierte en caja?
3. ¿Quién paga el crecimiento? (nuevas acciones: tu trozo se diluye)
4. ¿La deuda está bajo control?
5. ¿Puede pagar lo que debe este año? (liquidez)
6. ¿Hay riesgo de quiebra? (Altman Z)
7. ¿Hay señales de maquillaje contable? (Beneish M)
8. ¿El precio ya descuenta un futuro perfecto? (PER frente a su sector)
9. ¿Los ratios son fiables? (con un patrimonio casi nulo, el ROE y el P/VC no significan nada)
10. ¿Hay quien la vigile? (cobertura de analistas)

Y una conclusión: si la cotización va mucho mejor que los números, es una «empresa de historia»:
puede salir bien, pero lo que se compra es una promesa, no un negocio probado.
"""

from dataclasses import dataclass

from app.analysis.insights import FINANCIAL_SECTORS

OK, WARN, BAD, NA = "ok", "warn", "bad", "na"


@dataclass
class Question:
    key: str
    question: str
    status: str  # ok / warn / bad / na
    answer: str
    why: str  # por qué importa (la lección)


def _pct(v: float) -> str:
    return f"{v * 100:.0f} %".replace(".", ",")


def _fmt(v: float, d: int = 1) -> str:
    return f"{v:.{d}f}".replace(".", ",")


def bank_questions(m: dict) -> list[Question]:
    """En bancos, las preguntas de la caja se cambian por las propias de un banco."""
    out = []
    rote, eff, cap = m.get("rote"), m.get("cost_to_income"), m.get("tangible_equity_ratio")
    if rote is not None:
        status = OK if rote >= 0.12 else WARN if rote >= 0.08 else BAD
        out.append(
            Question(
                "bank_rote",
                "¿Es un banco rentable?",
                status,
                f"ROTE del {_pct(rote)}: gana {_fmt(rote * 100, 0)} € por cada 100 € de patrimonio tangible.",
                "Un banco que no supera el 8-10 % de ROTE no cubre lo que le cuesta su capital: "
                "crece, pero sin crear valor para el accionista.",
            )
        )
    if eff is not None:
        status = OK if eff <= 0.5 else WARN if eff <= 0.6 else BAD
        out.append(
            Question(
                "bank_efficiency",
                "¿Es eficiente?",
                status,
                f"De cada euro que ingresa, {_fmt(eff * 100, 0)} céntimos se van en gastos.",
                "Un banco caro de llevar gana menos en los años buenos y sufre más en los malos.",
            )
        )
    if cap is not None:
        status = OK if cap >= 0.05 else WARN if cap >= 0.035 else BAD
        out.append(
            Question(
                "bank_capital",
                "¿Tiene colchón de capital?",
                status,
                f"Su patrimonio tangible es el {_fmt(cap * 100)} % de sus activos.",
                "Es lo que pueden perder sus préstamos antes de comerse el capital. Es una "
                "aproximación: el dato oficial (CET1) no está en la fuente gratuita.",
            )
        )
    return out


def questions(a, sector_medians: dict[str, float]) -> list[Question]:
    m = a.metrics
    f = a.financials
    out: list[Question] = []
    # En bancos y aseguradoras la «caja libre» la mueven depósitos y préstamos: no dice nada
    # (lección de Santander, dic-2026). Esas dos preguntas no cuentan.
    sector = a.profile.sector if getattr(a, "profile", None) else None
    financial = sector in FINANCIAL_SECTORS

    # 1. Caja libre
    fcf = [v for _, v in f.series("free_cash_flow")[-3:]]
    if financial:
        out.append(
            Question(
                "cash",
                "¿Genera dinero de verdad?",
                NA,
                "En bancos y aseguradoras la caja libre no sirve para medirlo.",
                "Sus flujos de caja los mueven los depósitos y los préstamos, no el negocio.",
            )
        )
        out.append(
            Question(
                "conversion",
                "¿El beneficio se convierte en caja?",
                NA,
                "No aplica a bancos ni aseguradoras.",
                "",
            )
        )
        out += bank_questions(m)
    elif len(fcf) >= 2:
        neg = sum(v < 0 for v in fcf)
        status = OK if neg == 0 else WARN if neg < len(fcf) else BAD
        answer = (
            "Sí: le sobra dinero todos los años."
            if neg == 0
            else f"Solo a veces: caja libre negativa {neg} de los últimos {len(fcf)} años."
            if status == WARN
            else f"No: ha gastado más dinero del que genera los últimos {len(fcf)} años."
        )
    else:
        status, answer = NA, "No hay años suficientes de cuentas."
    if not financial:
        out.append(Question("cash", "¿Genera dinero de verdad?", status, answer,
                            "Una empresa que quema caja necesita pedir dinero (deuda o acciones nuevas) "
                            "para seguir; eso lo acaba pagando el accionista."))  # fmt: skip

    # 2. Beneficio que se convierte en caja
    conv = m.get("fcf_to_net_income")
    ni = f.latest("net_income")
    if financial:
        pass
    elif conv is None or not ni or ni <= 0:
        out.append(Question("conversion", "¿El beneficio se convierte en caja?", NA,
                            "No tiene beneficio positivo con el que comparar.",
                            "El beneficio contable se puede «maquillar»; la caja, mucho menos."))  # fmt: skip
    else:
        status = OK if conv >= 0.8 else WARN if conv >= 0.3 else BAD
        out.append(Question("conversion", "¿El beneficio se convierte en caja?", status,
                            f"Por cada euro de beneficio entran {_fmt(conv, 2)} € de caja libre.",
                            "Si el beneficio no llega en dinero, hay que preguntarse por qué "
                            "(inversiones, clientes que no pagan, adquisiciones…)."))  # fmt: skip

    # 3. Dilución
    shares = [v for _, v in f.series("shares")[-4:] if v]
    if len(shares) >= 2 and shares[0] > 0:
        growth = shares[-1] / shares[0] - 1
        status = OK if growth <= 0.03 else WARN if growth <= 0.15 else BAD
        out.append(Question("dilution", "¿Quién paga el crecimiento?", status,
                            "Casi no ha emitido acciones nuevas." if status == OK
                            else f"Hay un {_pct(growth)} más de acciones que hace {len(shares) - 1} años.",
                            "Cada acción nueva reparte la empresa entre más dueños: aunque la empresa "
                            "crezca, tu parte puede valer lo mismo."))  # fmt: skip
    else:
        out.append(Question("dilution", "¿Quién paga el crecimiento?", NA,
                            "No hay datos de acciones de varios años.", ""))  # fmt: skip

    # 4. Deuda
    nd = m.get("net_debt_to_ebitda")
    cov = m.get("interest_coverage")
    if nd is None and cov is None:
        status, answer = NA, "Sin datos de deuda."
    else:
        bad = (nd is not None and nd > 4) or (cov is not None and cov < 1.5)
        warn = (nd is not None and nd > 2.5) or (cov is not None and cov < 4)
        status = BAD if bad else WARN if warn else OK
        parts = []
        if nd is not None:
            parts.append(
                "más caja que deuda" if nd < 0 else f"deuda neta de {_fmt(nd)} años de EBITDA"
            )
        if cov is not None:
            parts.append(f"cubre {_fmt(cov)} veces sus intereses")
        answer = "Tiene " + " y ".join(parts) + "."
    out.append(Question("debt", "¿La deuda está bajo control?", status, answer,
                        "Con mucha deuda, un mal año puede obligar a vender activos o pedir "
                        "más dinero en el peor momento."))  # fmt: skip

    # 5. Liquidez
    cr = m.get("current_ratio")
    if cr is None:
        out.append(Question("liquidity", "¿Puede pagar lo que debe este año?", NA, "Sin dato.", ""))
    else:
        status = OK if cr >= 1.2 else WARN if cr >= 0.8 else BAD
        out.append(Question("liquidity", "¿Puede pagar lo que debe este año?", status,
                            f"Tiene {_fmt(cr, 2)} € a corto plazo por cada euro que debe a corto plazo.",
                            "Por debajo de 1 depende de que le renueven la financiación."))  # fmt: skip

    # 6. Altman Z
    z = a.altman.score if a.altman else None
    zone = a.altman.zone if a.altman else None
    if z is None:
        out.append(Question("altman", "¿Hay riesgo de quiebra?", NA,
                            "No se puede calcular (o no aplica, como en bancos).", ""))  # fmt: skip
    else:
        zone = zone or ""
        status = BAD if zone.startswith("riesgo") else WARN if zone.startswith("gris") else OK
        out.append(Question("altman", "¿Hay riesgo de quiebra?", status,
                            f"Altman Z = {_fmt(z, 2)} (zona {zone}).",
                            "Por debajo de 1,8 las empresas con esos números han quebrado con "
                            "mucha más frecuencia en los siguientes dos años."))  # fmt: skip

    # 7. Beneish M
    b = a.beneish
    if b is None or b.score is None:
        out.append(
            Question(
                "beneish", "¿Hay señales de maquillaje contable?", NA, "No se puede calcular.", ""
            )
        )
    else:
        status = BAD if b.zone == "posible manipulación" else OK
        # La fórmula de Beneish confunde crecer muy deprisa con maquillar (lección de Nvidia):
        # con las ventas creciendo más del 50 % en un año, la señal solo pide revisar.
        fast = (m.get("revenue_growth") or 0) > 0.5
        if status == BAD and fast:
            status = WARN
        out.append(Question("beneish", "¿Hay señales de maquillaje contable?", status,
                            f"Beneish M = {_fmt(b.score, 2)}: "
                            + ("hay señales, pero sus ventas crecen tan rápido que la fórmula puede confundirlo."
                               if status == WARN else
                               "hay señales que conviene revisar." if status == BAD else "sin señales."),
                            "No es una prueba, pero obliga a mirar con lupa las cuentas antes de fiarse."))  # fmt: skip

    # 8. Valoración frente al sector
    pe, sector_pe = m.get("pe"), sector_medians.get("pe")
    if pe is None or pe <= 0:
        out.append(Question("price", "¿El precio ya descuenta un futuro perfecto?", WARN if pe is not None else NA,
                            "No tiene beneficios: no se puede medir con el PER." if pe is not None else "Sin dato.",
                            "Sin beneficios, todo el precio depende de lo que pase en el futuro."))  # fmt: skip
    else:
        ratio = pe / sector_pe if sector_pe else None
        status = OK if ratio is None or ratio <= 1.5 else WARN if ratio <= 3 else BAD
        answer = f"PER {_fmt(pe)}" + (
            f", {_fmt(ratio)} veces el de su sector ({_fmt(sector_pe)})." if ratio else "."
        )
        out.append(Question("price", "¿El precio ya descuenta un futuro perfecto?", status, answer,
                            "Un PER muy alto solo se justifica si los beneficios se multiplican; si no "
                            "llegan, el precio puede caer aunque la empresa vaya bien."))  # fmt: skip

    # 9. Patrimonio casi nulo: ratios engañosos
    equity = f.latest("equity")
    revenue = f.latest("revenue")
    if equity is None:
        out.append(
            Question("equity", "¿Los ratios son fiables?", NA, "Sin dato de patrimonio.", "")
        )
    else:
        tiny = equity <= 0 or (revenue and equity < 0.1 * revenue)
        past_negative = any(v <= 0 for _, v in f.series("equity"))
        status = BAD if equity <= 0 else WARN if tiny or past_negative else OK
        answer = (
            "El patrimonio es negativo: debe más de lo que tiene."
            if equity <= 0
            else "El patrimonio es muy pequeño (o fue negativo hace poco): el ROE y el precio/valor "
            "contable salen disparatados y no sirven."
            if status == WARN
            else "Sí: el patrimonio es suficiente para que los ratios signifiquen algo."
        )
        out.append(Question("equity", "¿Los ratios son fiables?", status, answer,
                            "Dividir entre casi cero da números enormes: un ROIC o ROE espectacular "
                            "puede ser solo un efecto matemático."))  # fmt: skip

    # 10. Vigilancia (sin dato de analistas, p. ej. en el Laboratorio, no se cuenta)
    if a.analysts.get("analyst_count", 0) is None:
        return out
    n = a.analysts.get("analyst_count") or 0
    status = OK if n >= 5 else WARN if n >= 3 else BAD
    out.append(Question("coverage", "¿Hay quien la vigile?", status,
                        f"La siguen {int(n)} analistas." if n else "No la sigue ningún analista.",
                        "Con pocos analistas hay menos información y los precios se mueven más por "
                        "rumores y noticias."))  # fmt: skip
    return out


@dataclass
class Verdict:
    label: str  # «Números sólidos», «Mixta», «Empresa de historia», «Señales de peligro»
    tone: str  # good / warn / bad
    text: str
    ok: int
    warn: int
    bad: int


def verdict(qs: list[Question], return_12m: float | None) -> Verdict:
    ok = sum(q.status == OK for q in qs)
    warn = sum(q.status == WARN for q in qs)
    bad = sum(q.status == BAD for q in qs)
    hot = return_12m is not None and return_12m > 0.2
    alarm = any(q.key in ("altman", "beneish") and q.status == BAD for q in qs)
    if bad >= 6 or (alarm and bad >= 3):
        return Verdict("Señales de peligro", "bad",
                       "Varios números importantes fallan a la vez. Antes de creer cualquier historia, "
                       "habría que entender por qué.", ok, warn, bad)  # fmt: skip
    if bad >= 2 and hot:
        return Verdict("Empresa de historia", "warn",
                       "La cotización ha subido mucho más de lo que justifican sus números: el mercado "
                       "está pagando por lo que espera que pase. Puede salir bien, pero se compra una "
                       "promesa, no un negocio probado.", ok, warn, bad)  # fmt: skip
    if bad == 0 and warn <= 2:
        return Verdict("Números sólidos", "good",
                       "Los números respaldan la empresa. Eso no dice si está cara o barata: míralo en "
                       "el valor justo.", ok, warn, bad)  # fmt: skip
    return Verdict("Mixta", "warn",
                   "Tiene puntos buenos y otros que conviene vigilar.", ok, warn, bad)  # fmt: skip
