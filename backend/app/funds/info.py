# ruff: noqa: E501 - textos largos en español, más claros en una línea
"""Lo que hay que saber de cada categoría de fondo: en qué invierte, para quién encaja y cómo
se mide si está barata o cara.

- `focus`: en qué invierte, en una o dos frases.
- `fits`: para qué suele usarse (no es una recomendación).
- `proxy`: un ETF estadounidense que copia el mismo índice. Yahoo da bien su PER y su
  rentabilidad por dividendo (los de los fondos europeos vienen mal), y la valoración de un
  índice es la misma para todos los fondos que lo copian.
- `ref_pe`: PER «normal» aproximado de ese mercado (mediana de los últimos ~20-25 años, redondeada).
  Es una referencia orientativa, no un dato oficial.
- `kind`: "equity" (acciones: se valora con el PER), "bond" (bonos: lo que rinden), "cash", "gold".
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CategoryInfo:
    focus: str
    fits: str
    kind: str = "equity"
    proxy: str | None = None
    ref_pe: float | None = None


INFO: dict[str, CategoryInfo] = {
    "global": CategoryInfo(
        "Unas 1.400 grandes y medianas empresas de 23 países desarrollados. ~70 % EE. UU., ~15 % Europa, ~6 % Japón. Las mayores: Apple, NVIDIA, Microsoft.",
        "La base de muchas carteras indexadas: con un solo fondo tienes medio mundo.",
        proxy="URTH",
        ref_pe=18,
    ),
    "global_all": CategoryInfo(
        "El mundo entero, desarrollados y emergentes: unas 2.500-9.000 empresas según el índice. ~63 % EE. UU., ~11 % emergentes.",
        "Un único fondo para todo: la opción más diversificada en acciones.",
        proxy="ACWI",
        ref_pe=17,
    ),
    "global_ex_us": CategoryInfo(
        "Países desarrollados sin EE. UU.: Europa, Japón, Canadá, Australia…",
        "Para bajar el peso de EE. UU. que tienen los fondos mundiales.",
        proxy="EFA",
        ref_pe=15,
    ),
    "global_esg": CategoryInfo(
        "Un índice mundial que excluye armas, tabaco, carbón y empresas con controversias graves.",
        "Para quien quiere invertir en el mundo con criterios sostenibles.",
        proxy="ESGU",
        ref_pe=18,
    ),
    "global_value": CategoryInfo(
        "Empresas del mundo que cotizan baratas frente a sus beneficios y su patrimonio (bancos, energía, industria).",
        "Una apuesta por el estilo «valor»: puede ir años por detrás del mercado.",
        proxy="EFV",
        ref_pe=13,
    ),
    "global_quality": CategoryInfo(
        "Empresas muy rentables, con poca deuda y beneficios estables.",
        "Una apuesta por la calidad: suele caer algo menos en las crisis.",
        proxy="QUAL",
        ref_pe=21,
    ),
    "global_minvol": CategoryInfo(
        "Las empresas cuya cotización se mueve menos (eléctricas, consumo, salud).",
        "Para quien quiere acciones con menos sustos, a cambio de subir algo menos.",
        proxy="ACWV",
        ref_pe=19,
    ),
    "global_momentum": CategoryInfo(
        "Las empresas que más han subido en los últimos 6-12 meses; se renueva cada seis meses.",
        "Una apuesta por el «momento»: funciona por rachas y da sustos cuando cambia el mercado.",
        proxy="MTUM",
        ref_pe=22,
    ),
    "global_dividend": CategoryInfo(
        "Empresas de todo el mundo que reparten dividendos altos.",
        "Para quien busca cobrar rentas. Ojo: en España cada dividendo tributa.",
        proxy="VYMI",
        ref_pe=13,
    ),
    "small_cap": CategoryInfo(
        "Unas 4.000 empresas pequeñas de países desarrollados.",
        "Para añadir empresas pequeñas, que históricamente rinden algo más con más altibajos.",
        proxy="VSS",
        ref_pe=16,
    ),
    "sp500": CategoryInfo(
        "Las 500 mayores empresas de EE. UU. Muy concentrado en tecnológicas: las 10 mayores pesan más de un tercio.",
        "La bolsa más grande del mundo en un fondo; históricamente, de las que más han rendido.",
        proxy="SPY",
        ref_pe=20,
    ),
    "nasdaq": CategoryInfo(
        "Las 100 mayores empresas no financieras del Nasdaq: sobre todo tecnología (Apple, Microsoft, NVIDIA, Amazon, Meta).",
        "Una apuesta por la tecnología de EE. UU.: más rentable y más volátil que el S&P 500.",
        proxy="QQQ",
        ref_pe=27,
    ),
    "us_small": CategoryInfo(
        "Las 2.000 empresas pequeñas de EE. UU. (índice Russell 2000).",
        "Para añadir empresas pequeñas americanas. Muchas tienen pérdidas: su PER engaña.",
        proxy="IWM",
        ref_pe=None,  # muchas tienen pérdidas: el PER de la fuente no sirve para juzgar
    ),
    "europe": CategoryInfo(
        "Unas 400-600 empresas de Europa desarrollada, Reino Unido y Suiza incluidos (Nestlé, ASML, Novo Nordisk, LVMH…).",
        "Para tener Europa, que cotiza más barata que EE. UU.",
        proxy="VGK",
        ref_pe=15,
    ),
    "eurozone": CategoryInfo(
        "Empresas de los países del euro: Francia, Alemania, Países Bajos, España, Italia…",
        "Europa sin riesgo de divisa para quien ahorra en euros.",
        proxy="EZU",
        ref_pe=15,
    ),
    "europe_small": CategoryInfo(
        "Unas 900 empresas pequeñas europeas.",
        "Para añadir empresas pequeñas de Europa.",
        proxy="IEUS",
        ref_pe=16,
    ),
    "spain": CategoryInfo(
        "La bolsa española: Inditex, Iberdrola, Santander, BBVA… Mucho peso de bancos y eléctricas.",
        "Para invertir en España. Poco diversificado: 35 empresas de un solo país.",
        proxy="EWP",
        ref_pe=13,
    ),
    "germany": CategoryInfo(
        "Las 40 mayores empresas alemanas (SAP, Siemens, Allianz…).",
        "Para invertir en Alemania. Poco diversificado: un solo país.",
        proxy="EWG",
        ref_pe=14,
    ),
    "uk": CategoryInfo(
        "Las 100 mayores del Reino Unido: muchas petroleras, bancos, farmacéuticas y mineras.",
        "Para tener Reino Unido, que cotiza barato y reparte mucho dividendo.",
        proxy="EWU",
        ref_pe=14,
    ),
    "japan": CategoryInfo(
        "Empresas japonesas grandes y medianas (Toyota, Sony, Mitsubishi…).",
        "Para tener Japón, la mayor bolsa de Asia.",
        proxy="EWJ",
        ref_pe=16,
    ),
    "pacific": CategoryInfo(
        "Australia, Hong Kong, Singapur y Nueva Zelanda.",
        "Para completar Asia-Pacífico desarrollada.",
        proxy="EPP",
        ref_pe=15,
    ),
    "emerging": CategoryInfo(
        "Unas 1.200-3.000 empresas de países emergentes: China, India, Taiwán (TSMC), Corea, Brasil…",
        "Para añadir los países que más crecen, con más riesgo. En una cartera mundial suelen pesar un 10 %.",
        proxy="EEM",
        ref_pe=13,
    ),
    "china": CategoryInfo(
        "Empresas chinas (Tencent, Alibaba…).",
        "Una apuesta por China: mucho riesgo político y regulatorio.",
        proxy="MCHI",
        ref_pe=12,
    ),
    "india": CategoryInfo(
        "Empresas indias (Reliance, HDFC, Infosys…).",
        "Una apuesta por la India, que crece mucho pero cotiza cara.",
        proxy="INDA",
        ref_pe=21,
    ),
    "tech": CategoryInfo(
        "Solo empresas tecnológicas (software, hardware, chips).",
        "Una apuesta sectorial: mucho más concentrada y volátil que un índice amplio.",
        proxy="XLK",
        ref_pe=24,
    ),
    "semis": CategoryInfo(
        "Los 25 mayores fabricantes de chips (NVIDIA, TSMC, Broadcom, ASML…).",
        "Una apuesta muy concentrada: puede subir o bajar un 50 % en un año.",
        proxy="SOXX",
        ref_pe=24,
    ),
    "healthcare": CategoryInfo(
        "Farmacéuticas, biotecnológicas y empresas de salud.",
        "Un sector defensivo: la gente necesita medicinas en cualquier ciclo.",
        proxy="XLV",
        ref_pe=21,
    ),
    "financials": CategoryInfo(
        "Bancos, aseguradoras y gestoras.",
        "Un sector que suele ir bien con tipos de interés altos.",
        proxy="XLF",
        ref_pe=14,
    ),
    "staples": CategoryInfo(
        "Alimentación, bebidas, productos del hogar (Procter & Gamble, Nestlé, Coca-Cola).",
        "Un sector defensivo: se consume igual en las crisis.",
        proxy="XLP",
        ref_pe=20,
    ),
    "energy": CategoryInfo(
        "Petroleras y gasistas (Exxon, Shell, TotalEnergies…).",
        "Un sector que depende del precio del petróleo: muy cíclico.",
        proxy="XLE",
        ref_pe=14,
    ),
    "clean_energy": CategoryInfo(
        "Empresas de energía solar, eólica e hidrógeno.",
        "Una apuesta temática: muy volátil (cayó más de un 50 % entre 2021 y 2023).",
        proxy="ICLN",
        ref_pe=20,
    ),
    "defense": CategoryInfo(
        "Fabricantes de defensa y aeroespacial (Rheinmetall, Lockheed Martin, Thales…).",
        "Una apuesta temática ligada al gasto militar.",
        proxy="ITA",
        ref_pe=20,
    ),
    "robotics": CategoryInfo(
        "Empresas de automatización, robótica e inteligencia artificial.",
        "Una apuesta temática de crecimiento, volátil.",
        proxy="BOTZ",
        ref_pe=25,
    ),
    "water": CategoryInfo(
        "Empresas de agua: suministro, tuberías, depuración.",
        "Una apuesta temática defensiva.",
        proxy="PHO",
        ref_pe=22,
    ),
    "reits": CategoryInfo(
        "Inmobiliarias cotizadas (SOCIMIs/REITs): oficinas, centros comerciales, logística, viviendas.",
        "Para tener inmuebles sin comprar pisos; reparten mucho dividendo.",
        proxy="REET",
        ref_pe=19,
    ),
    "gold": CategoryInfo(
        "Oro físico guardado en cámaras acorazadas; el precio sigue al del oro.",
        "Un refugio: suele subir con miedo, inflación o bajadas de tipos. No da rentas.",
        kind="gold",
    ),
    "balanced": CategoryInfo(
        "Acciones del mundo y bonos en un solo fondo, rebalanceado automáticamente (p. ej. 60 % acciones y 40 % bonos).",
        "Para quien quiere una cartera completa en un único fondo.",
        proxy="AOR",
        ref_pe=17,
    ),
    "global_bonds": CategoryInfo(
        "Bonos de gobiernos y empresas de todo el mundo, con la divisa cubierta a euros.",
        "Para bajar el riesgo de la cartera: suelen caer mucho menos que las acciones.",
        kind="bond",
        proxy="BNDW",
    ),
    "euro_gov_bonds": CategoryInfo(
        "Bonos de los gobiernos de la zona euro (Alemania, Francia, Italia, España…), de todos los plazos.",
        "Renta fija «segura» en euros, para la parte prudente de la cartera.",
        kind="bond",
    ),
    "euro_short_bonds": CategoryInfo(
        "Bonos del euro a corto plazo (1-3 años o menos): se mueven muy poco.",
        "Para dinero que vas a necesitar en pocos años.",
        kind="bond",
    ),
    "euro_corp_bonds": CategoryInfo(
        "Bonos de grandes empresas europeas con buena nota de crédito.",
        "Algo más de rentabilidad que los de gobierno, con algo más de riesgo.",
        kind="bond",
    ),
    "inflation_bonds": CategoryInfo(
        "Bonos de gobiernos del euro que suben con la inflación.",
        "Para protegerse de la inflación.",
        kind="bond",
    ),
    "money_market": CategoryInfo(
        "Depósitos a un día entre bancos: rinde casi el tipo del BCE, sin apenas altibajos.",
        "Para el dinero que tendrías en la cuenta: liquidez remunerada.",
        kind="cash",
    ),
}

# Las categorías cuyo PER se calcula también con las empresas que analiza Aleph.
OWN_UNIVERSE = {"sp500": "us", "spain": "es"}  # (eu son solo las 50 del Euro Stoxx: mejor el ETF)


def verdict(pe: float | None, ref: float | None) -> tuple[str | None, str | None]:
    """«barato», «normal», «caro» o «muy caro», y una frase."""
    if not pe or not ref:
        return None, None
    r = pe / ref
    if r < 0.85:
        return (
            "barato",
            f"Su PER ({pe:.1f}) está un {1 - r:.0%} por debajo de lo normal en este mercado (~{ref:.0f}).",
        )
    if r <= 1.15:
        return "normal", f"Su PER ({pe:.1f}) está cerca de lo normal en este mercado (~{ref:.0f})."
    if r <= 1.35:
        return (
            "caro",
            f"Su PER ({pe:.1f}) está un {r - 1:.0%} por encima de lo normal en este mercado (~{ref:.0f}).",
        )
    return (
        "muy caro",
        f"Su PER ({pe:.1f}) está un {r - 1:.0%} por encima de lo normal en este mercado (~{ref:.0f}).",
    )
