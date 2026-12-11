"""Nombre, formato y explicación de cada métrica, para mostrarlas en la app.

format: "pct" (porcentaje), "x" (veces), "num" (número), "eur" (euros)
better: "high" (más es mejor), "low" (menos es mejor), None (depende)
"""

METRICS: dict[str, dict] = {
    "revenue_growth": {
        "label": "Crecimiento de ventas (1 año)",
        "format": "pct",
        "better": "high",
        "help": "Cuánto han crecido las ventas respecto al año anterior.",
    },
    "revenue_cagr": {
        "label": "Crecimiento anual de ventas (varios años)",
        "format": "pct",
        "better": "high",
        "help": "Crecimiento medio anual compuesto de las ventas en todos los años disponibles. Más fiable que un solo año.",
    },
    "net_income_growth": {
        "label": "Crecimiento del beneficio",
        "format": "pct",
        "better": "high",
        "help": "Variación del beneficio neto respecto al año anterior. Muy volátil: un año malo lo distorsiona.",
    },
    "gross_margin": {
        "label": "Margen bruto",
        "format": "pct",
        "better": "high",
        "help": "De cada euro vendido, lo que queda tras pagar lo que cuesta fabricar o comprar el producto.",
    },
    "operating_margin": {
        "label": "Margen operativo",
        "format": "pct",
        "better": "high",
        "help": "De cada euro vendido, lo que queda tras todos los gastos del negocio (antes de intereses e impuestos).",
    },
    "net_margin": {
        "label": "Margen neto",
        "format": "pct",
        "better": "high",
        "help": "De cada euro vendido, lo que acaba siendo beneficio final.",
    },
    "fcf_margin": {
        "label": "Margen de caja libre",
        "format": "pct",
        "better": "high",
        "help": "De cada euro vendido, el dinero que realmente le sobra tras invertir en el negocio.",
    },
    "roe": {
        "label": "ROE",
        "format": "pct",
        "better": "high",
        "help": "Rentabilidad sobre el dinero de los accionistas. Ojo: la deuda la infla.",
    },
    "roa": {
        "label": "ROA",
        "format": "pct",
        "better": "high",
        "help": "Rentabilidad sobre todos los activos de la empresa.",
    },
    "roic": {
        "label": "ROIC",
        "format": "pct",
        "better": "high",
        "help": "Rentabilidad sobre todo el capital invertido (de accionistas y prestamistas). Para muchos inversores, la mejor medida de calidad de un negocio.",
    },
    "debt_to_equity": {
        "label": "Deuda / patrimonio",
        "format": "x",
        "better": "low",
        "help": "Cuánta deuda tiene por cada euro de los accionistas.",
    },
    "net_debt_to_ebitda": {
        "label": "Deuda neta / EBITDA",
        "format": "x",
        "better": "low",
        "help": "Años de beneficio operativo que harían falta para pagar la deuda. Por encima de 3-4 suele considerarse alto (negativo = tiene más caja que deuda).",
    },
    "interest_coverage": {
        "label": "Cobertura de intereses",
        "format": "x",
        "better": "high",
        "help": "Cuántas veces cubre el beneficio operativo los intereses de la deuda. Por debajo de 2-3 es preocupante.",
    },
    "current_ratio": {
        "label": "Liquidez corriente",
        "format": "x",
        "better": "high",
        "help": "Activos a corto plazo / deudas a corto plazo. Por debajo de 1 puede tener problemas para pagar.",
    },
    "fcf_to_net_income": {
        "label": "Caja / beneficio",
        "format": "x",
        "better": "high",
        "help": "Cuánto del beneficio contable se convierte en dinero real. Cerca o por encima de 1 = beneficio de calidad.",
    },
    "share_dilution": {
        "label": "Variación de acciones",
        "format": "pct",
        "better": "low",
        "help": "Si sube, la empresa ha emitido acciones nuevas y cada acción vale una parte menor de la empresa.",
    },
    "pe": {
        "label": "PER",
        "format": "x",
        "better": "low",
        "help": "Precio / beneficio: cuántos años de beneficio actual pagas al comprar la empresa. Solo tiene sentido con beneficios.",
    },
    "earnings_yield": {
        "label": "Rentabilidad del beneficio",
        "format": "pct",
        "better": "high",
        "help": "Beneficio / precio (lo inverso del PER). Permite comparar también empresas con pérdidas.",
    },
    "price_to_book": {
        "label": "Precio / valor contable",
        "format": "x",
        "better": "low",
        "help": "Cuánto pagas respecto al patrimonio contable. Útil sobre todo en bancos y empresas con muchos activos.",
    },
    "price_to_sales": {
        "label": "Precio / ventas",
        "format": "x",
        "better": "low",
        "help": "Cuánto pagas por cada euro de ventas.",
    },
    "ev_to_ebitda": {
        "label": "EV / EBITDA",
        "format": "x",
        "better": "low",
        "help": "Valor de toda la empresa (incluida su deuda) respecto a su beneficio operativo. Más completo que el PER porque tiene en cuenta la deuda.",
    },
    "fcf_yield": {
        "label": "Rentabilidad por caja libre",
        "format": "pct",
        "better": "high",
        "help": "Caja libre / capitalización: el dinero que genera el negocio respecto a lo que cuesta.",
    },
    "dividend_yield": {
        "label": "Rentabilidad por dividendo",
        "format": "pct",
        "better": "high",
        "help": "Dividendo anual / precio. Es una estimación: se usa lo pagado según las cuentas o el dividendo que da la fuente (el mayor). Puede fallar con dividendos en acciones o si la empresa paga también a socios de sus filiales: compruébalo antes de fiarte.",
    },
    "return_6m": {
        "label": "Rentabilidad 6 meses",
        "format": "pct",
        "better": "high",
        "help": "Cuánto ha subido o bajado el precio en los últimos 6 meses.",
    },
    "return_12m": {
        "label": "Rentabilidad 12 meses",
        "format": "pct",
        "better": "high",
        "help": "Cuánto ha subido o bajado el precio en el último año.",
    },
    "volatility_1y": {
        "label": "Volatilidad (1 año)",
        "format": "pct",
        "better": "low",
        "help": "Cuánto se mueve el precio, anualizado. 20 % es típico de una gran empresa; más de 40 %, mucho movimiento.",
    },
    "max_drawdown_5y": {
        "label": "Peor caída (5 años)",
        "format": "pct",
        "better": "high",
        "help": "La mayor caída desde un máximo en los últimos 5 años. Te da una idea de lo que podrías llegar a ver.",
    },
    "piotroski": {
        "label": "Piotroski F-score",
        "format": "num",
        "better": "high",
        "help": "De 0 a 9: cuántas señales de mejora tiene la empresa respecto al año anterior.",
    },
    "altman_z": {
        "label": "Altman Z-score",
        "format": "num",
        "better": "high",
        "help": "Riesgo de quiebra: por encima de 3 zona segura, por debajo de 1,8 zona de riesgo. No aplica a bancos ni inmobiliarias.",
    },
    "market_cap": {
        "label": "Capitalización",
        "format": "eur",
        "better": None,
        "help": "Lo que vale la empresa en bolsa (precio × número de acciones).",
    },
    "net_debt": {
        "label": "Deuda neta",
        "format": "eur",
        "better": "low",
        "help": "Deuda menos caja.",
    },
    "free_cash_flow": {
        "label": "Caja libre",
        "format": "eur",
        "better": "high",
        "help": "Dinero que genera el negocio tras invertir en mantenerlo y hacerlo crecer.",
    },
    # ---- Bancos ----
    "rote": {
        "label": "ROTE",
        "format": "pct",
        "better": "high",
        "help": "Beneficio sobre el patrimonio tangible (sin fondos de comercio): la cifra estrella para comparar bancos. Más del 12 % es muy bueno; por debajo del 8 %, flojo.",
    },
    "bank_roa": {
        "label": "ROA bancario",
        "format": "pct",
        "better": "high",
        "help": "Beneficio sobre todo lo que tiene el banco. En banca, un 1 % ya es bueno (manejan muchísimo dinero ajeno).",
    },
    "net_interest_margin": {
        "label": "Margen de intereses",
        "format": "pct",
        "better": "high",
        "help": "Lo que gana prestando (intereses cobrados menos pagados) sobre sus activos. Sube cuando suben los tipos de interés.",
    },
    "cost_to_income": {
        "label": "Eficiencia (gastos / ingresos)",
        "format": "pct",
        "better": "low",
        "help": "De cada euro que ingresa, cuánto se va en gastos de funcionamiento. Por debajo del 45 % es muy eficiente; por encima del 60 %, caro de llevar.",
    },
    "tangible_equity_ratio": {
        "label": "Colchón de capital",
        "format": "pct",
        "better": "high",
        "help": "Patrimonio tangible sobre activos: cuánto pueden perder sus préstamos antes de comerse el capital. Aproxima la ratio de apalancamiento que piden los supervisores (mínimo 3 %).",
    },
    "loans_to_assets": {
        "label": "Préstamos / activos",
        "format": "pct",
        "better": None,
        "help": "Qué parte de su balance está prestada a clientes. Más préstamos = más negocio bancario clásico, pero también más riesgo de impagos.",
    },
    "price_to_tangible_book": {
        "label": "Precio / valor tangible",
        "format": "x",
        "better": "low",
        "help": "Lo que pagas por cada euro de patrimonio tangible. Un banco con ROTE alto merece cotizar por encima de 1.",
    },
    "shareholder_yield": {
        "label": "Retribución al accionista",
        "format": "pct",
        "better": "high",
        "help": "Dividendos más recompras de acciones del último año, sobre lo que vale el banco: lo que devuelve a sus dueños.",
    },
    "nii_growth": {
        "label": "Crecimiento del margen de intereses",
        "format": "pct",
        "better": "high",
        "help": "Cuánto ha crecido lo que gana prestando respecto al año anterior.",
    },
    "years_of_data": {
        "label": "Años de cuentas",
        "format": "num",
        "better": "high",
        "help": "Cuántos años de cuentas anuales tenemos.",
    },
}

# Partidas de las cuentas que se muestran en la ficha, en este orden.
STATEMENT_ROWS = [
    ("revenue", "Ventas"),
    ("gross_profit", "Beneficio bruto"),
    ("ebitda", "EBITDA"),
    ("operating_income", "Beneficio operativo"),
    ("net_income", "Beneficio neto"),
    ("operating_cash_flow", "Flujo de caja operativo"),
    ("capex", "Inversión (capex)"),
    ("free_cash_flow", "Caja libre"),
    ("dividends_paid", "Dividendos pagados"),
    ("total_assets", "Activos totales"),
    ("equity", "Patrimonio"),
    ("total_debt", "Deuda total"),
    ("cash", "Caja"),
    ("shares", "Número de acciones"),
]
