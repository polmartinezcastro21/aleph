# ruff: noqa: E501 - explicaciones largas en español, más claras en una línea
"""Panel macro: el «tiempo que hace» en la economía y los mercados.

Todo de fuentes oficiales y gratuitas, sin claves:
- BCE (data-api.ecb.europa.eu): tipo de depósito y bono a 10 años de la zona euro (diario).
- Eurostat: inflación y paro de España y de la zona euro (mensual).
- Reserva Federal de St. Louis (FRED): tipo de la Fed, bono de EE. UU. a 10 años, inflación y paro.
- Yahoo: índices, euro/dólar, petróleo, oro y el «índice del miedo» (VIX).

Cada dato se guarda en `macro_observations` (serie, fecha, valor). Se actualiza cada día.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Series:
    key: str
    label: str
    group: str  # tipos, inflacion, empleo, mercados
    unit: str  # "%" (tipos e inflación, ya en %), "pts", "$", "€"…
    source: str  # ecb, eurostat, fred, yahoo
    code: str  # identificador en la fuente
    meaning: str  # qué significa para un inversor, en una frase
    higher: str | None = None  # "good", "bad" o None (depende)


SERIES = [
    # ---------- Tipos de interés ----------
    Series(
        "ecb_rate",
        "Tipo del BCE (depósito)",
        "tipos",
        "%",
        "ecb",
        "FM/B.U2.EUR.4F.KR.DFR.LEV",
        "Lo que el BCE paga a los bancos por su dinero. Marca lo que te dan los depósitos y lo que cuestan las hipotecas variables. Si baja, la renta fija y la bolsa suelen agradecerlo.",
    ),
    Series(
        "ea_10y",
        "Bono a 10 años de la zona euro",
        "tipos",
        "%",
        "ecb",
        "YC/B.U2.EUR.4F.G_N_C.SV_C_YM.SR_10Y",
        "Lo que cobran los países del euro por prestar a 10 años. Es la rentabilidad «sin riesgo» con la que se compara la bolsa: si sube, las acciones necesitan rentar más para compensar.",
    ),
    Series(
        "es_10y",
        "Bono español a 10 años",
        "tipos",
        "%",
        "ecb",
        "IRS/M.ES.L.L40.CI.0000.EUR.N.Z",
        "Lo que paga España por su deuda a 10 años (dato mensual). La diferencia con la media del euro es la «prima de riesgo».",
    ),
    Series(
        "fed_rate",
        "Tipo de la Fed (EE. UU.)",
        "tipos",
        "%",
        "fred",
        "DFEDTARU",
        "El tipo oficial de EE. UU. (techo de su horquilla). Mueve el dólar y las bolsas de todo el mundo.",
    ),
    Series(
        "us_10y",
        "Bono de EE. UU. a 10 años",
        "tipos",
        "%",
        "fred",
        "DGS10",
        "La referencia mundial de tipos a largo plazo. Si está por debajo del tipo de la Fed («curva invertida»), históricamente ha avisado de recesiones.",
    ),
    # ---------- Inflación ----------
    Series(
        "es_cpi",
        "Inflación en España",
        "inflacion",
        "%",
        "eurostat",
        "prc_hicp_minr:ES",
        "Cuánto suben los precios en un año (IPC armonizado). Si tu dinero rinde menos que esto, pierdes poder de compra.",
        "bad",
    ),
    Series(
        "ea_cpi",
        "Inflación en la zona euro",
        "inflacion",
        "%",
        "eurostat",
        "prc_hicp_minr:EA",
        "La que vigila el BCE: su objetivo es el 2 %. Por encima, tiende a subir tipos; por debajo, a bajarlos.",
        "bad",
    ),
    Series(
        "us_cpi",
        "Inflación en EE. UU.",
        "inflacion",
        "%",
        "fred",
        "CPIAUCSL",
        "Lo que vigila la Fed (objetivo, 2 %). Influye en el dólar y en las bolsas americanas.",
        "bad",
    ),
    # ---------- Empleo ----------
    Series(
        "es_unemployment",
        "Paro en España",
        "empleo",
        "%",
        "eurostat",
        "une_rt_m:ES",
        "Porcentaje de personas que buscan trabajo y no lo encuentran. Si baja, hay más consumo y beneficios empresariales.",
        "bad",
    ),
    Series(
        "us_unemployment",
        "Paro en EE. UU.",
        "empleo",
        "%",
        "fred",
        "UNRATE",
        "Cuando sube deprisa desde mínimos, suele anunciar una recesión.",
        "bad",
    ),
    # ---------- Mercados ----------
    Series(
        "ibex",
        "IBEX 35",
        "mercados",
        "pts",
        "yahoo",
        "^IBEX",
        "Las 35 mayores empresas de la bolsa española.",
        "good",
    ),
    Series(
        "stoxx50",
        "Euro Stoxx 50",
        "mercados",
        "pts",
        "yahoo",
        "^STOXX50E",
        "Las 50 mayores empresas de la zona euro.",
        "good",
    ),
    Series(
        "sp500",
        "S&P 500",
        "mercados",
        "pts",
        "yahoo",
        "^GSPC",
        "Las 500 mayores de EE. UU.: el índice más seguido del mundo.",
        "good",
    ),
    Series(
        "msci_world",
        "MSCI World (ETF)",
        "mercados",
        "$",
        "yahoo",
        "URTH",
        "Acciones de todos los países desarrollados: lo que tienen la mayoría de fondos indexados.",
        "good",
    ),
    Series(
        "vix",
        "VIX («índice del miedo»)",
        "mercados",
        "pts",
        "yahoo",
        "^VIX",
        "Cuánto esperan que se mueva la bolsa americana. Por encima de 30 hay pánico; por debajo de 15, calma (a veces demasiada).",
        "bad",
    ),
    Series(
        "eurusd",
        "Euro / dólar",
        "mercados",
        "$",
        "yahoo",
        "EURUSD=X",
        "Dólares por cada euro. Si sube, tus inversiones en dólares valen menos euros (y al revés).",
    ),
    Series(
        "brent",
        "Petróleo Brent",
        "mercados",
        "$",
        "yahoo",
        "BZ=F",
        "Precio del barril. Si se dispara, sube la inflación y les cuesta más a las empresas y a ti.",
    ),
    Series(
        "gold",
        "Oro",
        "mercados",
        "$",
        "yahoo",
        "GC=F",
        "Refugio clásico: suele subir con miedo, inflación o bajadas de tipos.",
    ),
]

BY_KEY = {s.key: s for s in SERIES}

GROUPS = {
    "tipos": "Tipos de interés",
    "inflacion": "Inflación",
    "empleo": "Empleo",
    "mercados": "Mercados",
}
