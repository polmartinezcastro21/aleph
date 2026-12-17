# ruff: noqa: E501 - catálogo más legible con una línea por fondo
"""Catálogo de fondos indexados y ETFs para un inversor en España.

Los ISIN se comprueban al cargarlos: si Yahoo devuelve un nombre que no contiene ninguna de las
palabras esperadas, el fondo se descarta (mejor no tenerlo que tener uno equivocado).
Se pueden añadir más desde la app con su ISIN (Fondos → «Añadir un fondo por su ISIN»).

Fondos indexados (los de MyInvestor, Indexa…) frente a ETFs: en España los fondos se pueden
traspasar de uno a otro sin pagar impuestos; los ETFs, no (se tributa al vender).
"""

from dataclasses import dataclass

# fmt: off

# Categoría -> (nombre para mostrar, ISIN del ETF que sirve de referencia)
CATEGORIES: dict[str, tuple[str, str]] = {
    # Acciones de todo el mundo
    "global": ("Renta variable global (países desarrollados)", "IE00B4L5Y983"),  # MSCI World
    "global_all": ("Renta variable global (con emergentes)", "IE00B4L5Y983"),
    "global_esg": ("Global sostenible (ESG)", "IE00B4L5Y983"),
    "global_value": ("Global: empresas baratas (valor)", "IE00B4L5Y983"),
    "global_quality": ("Global: empresas de calidad", "IE00B4L5Y983"),
    "global_minvol": ("Global: mínima volatilidad", "IE00B4L5Y983"),
    "global_momentum": ("Global: momento", "IE00B4L5Y983"),
    "global_dividend": ("Global: dividendos altos", "IE00B4L5Y983"),
    "small_cap": ("Pequeñas empresas globales", "IE00BF4RFH31"),
    "global_ex_us": ("Mundo sin EE. UU.", "IE0006WW1TQ4"),
    # Por zonas y países
    "sp500": ("Estados Unidos (S&P 500)", "IE00B5BMR087"),
    "nasdaq": ("Estados Unidos: tecnológicas (Nasdaq 100)", "IE00B53SZB19"),
    "europe": ("Europa", "IE00BK5BQX27"),
    "eurozone": ("Zona euro", "IE00BK5BQX27"),
    "spain": ("España (IBEX 35)", "FR0010251744"),
    "germany": ("Alemania (DAX)", "LU0274211480"),
    "us_small": ("Estados Unidos: pequeñas empresas", "IE00BJ38QD84"),
    "europe_small": ("Europa: pequeñas empresas", "IE00BKWQ0M75"),
    "uk": ("Reino Unido", "IE00B53HP851"),
    "japan": ("Japón", "IE00B4L5YX21"),
    "pacific": ("Asia-Pacífico desarrollada (sin Japón)", "IE00B52MJY50"),
    "emerging": ("Países emergentes", "IE00BKM4GZ66"),
    "china": ("China", "IE00BJ5JPG56"),
    "india": ("India", "IE00BZCQB185"),
    # Sectores y temáticas (más concentrados y con más riesgo que un índice amplio)
    "tech": ("Tecnología", "IE00BM67HT60"),
    "semis": ("Semiconductores", "IE00BMC38736"),
    "healthcare": ("Salud", "IE00BM67HK77"),
    "financials": ("Bancos y seguros", "IE00BM67HL84"),
    "staples": ("Consumo básico", "IE00BM67HN09"),
    "energy": ("Energía (petróleo y gas)", "IE00BM67HM91"),
    "clean_energy": ("Energía limpia", "IE00B1XNHC34"),
    "defense": ("Defensa", "IE000YYE6WK5"),
    "robotics": ("Robótica e inteligencia artificial", "IE00BYZK4552"),
    "water": ("Agua", "IE00B1TXK627"),
    # Otros activos
    "reits": ("Inmobiliario cotizado (SOCIMIs/REITs)", "IE00B1FZS350"),
    "gold": ("Oro", "IE00B4ND3602"),
    "balanced": ("Carteras mixtas (acciones y bonos)", "IE00BMVB5P51"),
    # Renta fija y liquidez
    "global_bonds": ("Renta fija global (cubierta a euros)", "IE00BDBRDM35"),
    "euro_gov_bonds": ("Bonos de gobiernos de la zona euro", "IE00B4WXJJ64"),
    "euro_short_bonds": ("Bonos del euro a corto plazo (1-3 años)", "IE00B14X4Q57"),
    "euro_corp_bonds": ("Bonos de empresas en euros", "IE00B3F81R35"),
    "inflation_bonds": ("Bonos ligados a la inflación", "IE00B0M62X26"),
    "money_market": ("Monetarios (liquidez remunerada)", "LU0290358497"),
}

# Para ordenar y agrupar en la app.
CATEGORY_GROUPS: dict[str, list[str]] = {
    "Acciones de todo el mundo": ["global", "global_all", "global_ex_us", "global_esg", "small_cap", "global_value",
                                  "global_quality", "global_minvol", "global_momentum", "global_dividend"],
    "Por zonas y países": ["sp500", "nasdaq", "us_small", "europe", "eurozone", "europe_small", "spain", "germany", "uk", "japan", "pacific",
                           "emerging", "china", "india"],
    "Sectores y temáticas": ["tech", "semis", "healthcare", "financials", "staples", "energy", "clean_energy",
                             "defense", "robotics", "water"],
    "Otros activos": ["balanced", "reits", "gold"],
    "Renta fija y liquidez": ["global_bonds", "euro_gov_bonds", "euro_short_bonds", "euro_corp_bonds",
                              "inflation_bonds", "money_market"],
}  # fmt: skip


@dataclass(frozen=True)
class CatalogEntry:
    isin: str
    category: str
    keywords: tuple[str, ...]  # alguna debe aparecer en el nombre que da Yahoo
    index_name: str
    # Cotización a usar (en euros). Si no se indica, la que encuentre la fuente por el ISIN.
    ticker: str | None = None


E = CatalogEntry
CATALOG: list[CatalogEntry] = [
    # ===================== ETFs (se compran en bolsa; no se traspasan sin impuestos) =====================
    # --- Global ---
    E("IE00B4L5Y983", "global", ("msci world",), "MSCI World"),
    E("IE00BJ0KDQ92", "global", ("msci world",), "MSCI World", "XDWD.DE"),
    E("IE00BFY0GT14", "global", ("msci world", "world"), "MSCI World", "SPPW.DE"),
    E("LU1681043599", "global", ("msci world", "world"), "MSCI World"),
    E("IE00BK5BQT80", "global_all", ("all-world", "all world"), "FTSE All-World", "VWCE.DE"),
    E("IE00B3RBWM25", "global_all", ("all-world", "all world"), "FTSE All-World", "VGWL.DE"),
    E("IE00B6R52259", "global_all", ("acwi", "all country"), "MSCI ACWI", "IUSQ.DE"),
    E("IE00BFNM3J75", "global_esg", ("esg", "screened"), "MSCI World ESG Screened"),
    E("IE00BYX2JD69", "global_esg", ("sri",), "MSCI World SRI"),
    E("IE00BP3QZB59", "global_value", ("value",), "MSCI World Enhanced Value", "IS3S.DE"),
    E(
        "IE00BP3QZ601",
        "global_quality",
        ("quality",),
        "MSCI World Sector Neutral Quality",
        "IS3Q.DE",
    ),
    E(
        "IE00B8FHGS14",
        "global_minvol",
        ("minimum vol", "min vol", "minimum volatility"),
        "MSCI World Minimum Volatility",
        "IQQ0.DE",
    ),
    E("IE00BP3QZ825", "global_momentum", ("momentum",), "MSCI World Momentum", "IS3R.DE"),
    E(
        "IE00B8GKDB10",
        "global_dividend",
        ("dividend",),
        "FTSE All-World High Dividend Yield",
        "VGWD.DE",
    ),
    E(
        "IE00B9CQXS71",
        "global_dividend",
        ("dividend", "aristocrats"),
        "S&P Global Dividend Aristocrats",
    ),
    E("IE00BF4RFH31", "small_cap", ("small cap",), "MSCI World Small Cap", "IUSN.DE"),
    E("IE00BCBJG560", "small_cap", ("small cap",), "MSCI World Small Cap", "ZPRS.DE"),
    # --- Estados Unidos ---
    E("IE00B5BMR087", "sp500", ("s&p 500",), "S&P 500", "SXR8.DE"),
    E("IE00BFMXXD54", "sp500", ("s&p 500",), "S&P 500", "VUAA.DE"),
    E("IE00B3XXRP09", "sp500", ("s&p 500",), "S&P 500", "VUSA.DE"),
    E("IE00B3YCGJ38", "sp500", ("s&p 500",), "S&P 500"),
    E("LU1681048804", "sp500", ("s&p 500", "s&p500"), "S&P 500"),
    E("IE00B53SZB19", "nasdaq", ("nasdaq",), "Nasdaq 100", "SXRV.DE"),
    E("IE00BFZXGZ54", "nasdaq", ("nasdaq",), "Nasdaq 100", "EQQB.DE"),
    E("IE0032077012", "nasdaq", ("nasdaq", "eqqq"), "Nasdaq 100", "EQQQ.DE"),
    # --- Europa ---
    E("IE00BK5BQX27", "europe", ("europe",), "FTSE Developed Europe"),
    E("IE00B945VV12", "europe", ("europe",), "FTSE Developed Europe", "VGEU.DE"),
    E("IE00B4K48X80", "europe", ("europe",), "MSCI Europe"),
    E("LU0274209237", "europe", ("europe",), "MSCI Europe", "XMEU.DE"),
    E("IE00B53L3W79", "eurozone", ("euro stoxx 50", "stoxx 50"), "Euro Stoxx 50", "SXRT.DE"),
    E("LU0380865021", "eurozone", ("euro stoxx 50", "stoxx 50"), "Euro Stoxx 50", "XESC.DE"),
    E("FR0010251744", "spain", ("ibex",), "IBEX 35"),
    E("IE00B53HP851", "uk", ("ftse 100",), "FTSE 100", "SXRW.DE"),
    E("IE00B810Q511", "uk", ("ftse 100",), "FTSE 100"),
    # --- Asia y emergentes ---
    E("IE00B4L5YX21", "japan", ("japan",), "MSCI Japan IMI", "IJPA.AS"),
    E("IE00B95PGT31", "japan", ("japan",), "FTSE Japan", "VJPN.DE"),
    E("LU0274209740", "japan", ("japan",), "MSCI Japan"),
    E("IE00B52MJY50", "pacific", ("pacific", "pac ex"), "MSCI Pacific ex Japan"),
    E("IE00B9F5YL18", "pacific", ("asia pac", "pacific"), "FTSE Developed Asia Pacific ex Japan"),
    E("IE00BKM4GZ66", "emerging", ("emerging", "em imi"), "MSCI EM IMI", "IS3N.DE"),
    E("IE00B3VVMM84", "emerging", ("emerging",), "FTSE Emerging Markets", "VFEM.DE"),
    E("IE00BK5BR733", "emerging", ("emerging",), "FTSE Emerging Markets", "VFEA.DE"),
    E("IE00BTJRMP35", "emerging", ("emerging",), "MSCI Emerging Markets", "XMME.DE"),
    E("IE00BJ5JPG56", "china", ("china",), "MSCI China"),
    E("IE00BZCQB185", "india", ("india",), "MSCI India"),
    # --- Otros activos ---
    E(
        "IE00B1FZS350",
        "reits",
        ("property", "real estate"),
        "FTSE EPRA/NAREIT Developed Dividend+",
        "IQQ6.DE",
    ),
    E("IE00B4ND3602", "gold", ("gold",), "Precio del oro", "PPFB.DE"),
    E("DE000A0S9GB0", "gold", ("gold",), "Precio del oro", "4GLD.DE"),
    E("JE00B1VS3770", "gold", ("gold",), "Precio del oro"),
    E("IE00BMVB5P51", "balanced", ("lifestrategy 60", "60%"), "Vanguard LifeStrategy 60 % acciones"),
    # --- Renta fija y liquidez ---
    E(
        "IE00BDBRDM35",
        "global_bonds",
        ("aggregate", "agg"),
        "Bloomberg Global Aggregate (cubierto)",
        "EUNA.DE",  # antes EUNU.DE, que es otra clase (lo detectó OpenFIGI)
    ),
    E(
        "IE00BG47KH54",
        "global_bonds",
        ("aggregate", "agg"),
        "Bloomberg Global Aggregate (cubierto)",
        "VAGF.DE",
    ),
    E("IE00B4WXJJ64", "euro_gov_bonds", ("govt", "government"), "Euro Government Bond", "EUNH.DE"),
    E("LU0290355717", "euro_gov_bonds", ("government", "eurozone gov", "gov"), "iBoxx Eurozone Government"),
    E(
        "IE00BH04GL39",
        "euro_gov_bonds",
        ("government", "gov"),
        "Bloomberg Euro Government",
        "VGEA.DE",
    ),
    E("IE00B14X4Q57", "euro_short_bonds", ("1-3",), "Euro Government 1-3 años", "IBGS.AS"),
    E("LU0290356871", "euro_short_bonds", ("1-3",), "iBoxx Eurozone Government 1-3", "DBXP.DE"),
    E("IE00B3F81R35", "euro_corp_bonds", ("corp",), "Bloomberg Euro Corporate", "EUN5.DE"),
    E("IE00BZ163G84", "euro_corp_bonds", ("corp",), "Bloomberg Euro Corporate", "VECP.DE"),
    E(
        "IE00B0M62X26",
        "inflation_bonds",
        ("inflation",),
        "Euro Inflation Linked Government",
        "IBCI.DE",
    ),
    E(
        "LU0290358497",
        "money_market",
        ("overnight", "eur overnight", "ester"),
        "€STR (tipo del BCE a un día)",
        "XEON.DE",
    ),
    # ===================== Fondos indexados (se pueden traspasar sin pagar impuestos) =====================
    # --- Vanguard ---
    E("IE00B03HD191", "global", ("glb stk", "global stock"), "MSCI World"),
    E("IE0032126645", "sp500", ("u.s. 500", "us 500"), "S&P 500"),
    E("IE0031786696", "emerging", ("em mkts", "emerging"), "MSCI Emerging Markets"),
    # Ojo: "eur" no vale como palabra clave, casi todos los fondos llevan "EUR" en el nombre.
    E("IE0007987690", "europe", ("europ", "eurp"), "MSCI Europe"),
    E("IE0008248803", "eurozone", ("ezn", "eurozone", "€z"), "MSCI EMU"),
    E("IE0007286036", "japan", ("japan", "jpn"), "MSCI Japan"),
    E("IE0007201266", "pacific", ("pacific", "pac"), "MSCI Pacific ex Japan"),
    E("IE00B42W4L06", "small_cap", ("small",), "MSCI World Small Cap"),
    E("IE00BNG8L278", "global_esg", ("esg",), "FTSE Developed All Cap Choice"),
    E("IE00B18GC888", "global_bonds", ("bd", "bond"), "Bloomberg Global Aggregate"),
    E("IE0007472115", "euro_gov_bonds", ("gov",), "Bloomberg Euro Government"),
    E("IE00B04FFJ44", "euro_corp_bonds", ("invm grd", "investment grade", "corp"), "Bloomberg Euro Aggregate Corporate"),
    # --- Amundi ---
    E("LU0996182563", "global", ("world",), "MSCI World"),
    E("LU0996179007", "sp500", ("s&p 500", "s&p500"), "S&P 500"),
    E("LU0996177134", "emerging", ("emerging", "emerg"), "MSCI Emerging Markets"),
    E("LU0389811885", "europe", ("europe",), "MSCI Europe"),
    E("LU0389812933", "global_bonds", ("gvt", "govt"), "JP Morgan Global Government Bond (cubierto)"),
    E("LU0996175781", "emerging", ("emerg",), "MSCI Emerging Markets"),
    E("LU0996181086", "japan", ("japan",), "MSCI Japan ESG"),
    # --- Fidelity ---
    E("IE00BYX5NX33", "global", ("world",), "MSCI World"),
    E("IE00BYX5MX67", "sp500", ("s&p 500", "s&p500"), "S&P 500"),
    E("IE00BYX5MS15", "sp500", ("s&p 500",), "S&P 500 (clase en dólares)"),
    E("IE00BYX5M476", "emerging", ("emerging",), "MSCI Emerging Markets"),
    E("IE00BYX5P602", "global", ("world",), "MSCI World (cubierto a euros)"),
    E("IE00BYX5MD61", "europe", ("europe",), "MSCI Europe"),
    # --- iShares (BlackRock) ---
    E("IE00BD0NCM55", "global", ("developed world", "dev wld", "world"), "MSCI World"),
    E("IE00BDRK7T12", "japan", ("japan",), "MSCI Japan"),
    # --- Más ETFs ---
    E("IE00BKX55T58", "global", ("developed world",), "FTSE Developed World", "VGVE.DE"),
    E("IE00BK5BQV03", "global", ("developed world",), "FTSE Developed World"),
    E("IE00B4L5YC18", "emerging", ("msci em", "emerging"), "MSCI Emerging Markets"),
    E("IE00BJ0KDR00", "sp500", ("msci usa", "usa"), "MSCI USA"),
    E("IE00BJ38QD84", "us_small", ("russell 2000", "small cap"), "Russell 2000"),
    E("IE00BKWQ0M75", "europe_small", ("small cap",), "MSCI Europe Small Cap"),
    E("IE0008471009", "eurozone", ("euro stoxx 50", "stoxx 50"), "Euro Stoxx 50"),
    E("LU0274211480", "germany", ("dax",), "DAX"),
    E("LU0994505336", "spain", ("spain",), "MSCI Spain"),
    E("LU1681043086", "india", ("india",), "MSCI India"),
    E("IE00B0M63284", "reits", ("property", "real estate"), "FTSE EPRA/NAREIT Developed Europe"),
    E("IE00B579F325", "gold", ("gold", "physical"), "Precio del oro"),
    E("LU0478205379", "euro_corp_bonds", ("corp",), "iBoxx EUR Liquid Corporates"),
    E("IE00B3F81409", "global_bonds", ("aggregate", "agg"), "Bloomberg Global Aggregate"),
    E("IE00BCRY6557", "euro_short_bonds", ("ultrashort", "ultra short"), "Bonos de empresas a muy corto plazo"),
    E("FR0010510800", "money_market", ("overnight", "smart overnight"), "€STR (tipo del BCE a un día)"),
    # --- Más fondos indexados ---
    E("IE00B03HD209", "global", ("glb stk", "global stock"), "MSCI World (clase en dólares)"),
    E("IE00B1G3DH73", "sp500", ("u.s. 500", "us 500"), "S&P 500 (cubierto a euros)"),
    E("LU0996177563", "sp500", ("s&p 500",), "S&P 500 (filtrado ESG)"),
    # --- Tanda 3: más opciones baratas ---
    E("IE00B3YLTY66", "global_all", ("investable market", "acwi imi"), "MSCI ACWI IMI"),
    E("IE0006WW1TQ4", "global_ex_us", ("ex usa", "ex-usa"), "MSCI World ex USA"),
    E("IE00B6YX5C33", "sp500", ("s&p 500",), "S&P 500"),
    E("LU0490618542", "sp500", ("s&p 500",), "S&P 500"),
    E("IE00B469F816", "emerging", ("emerging", "em imi"), "MSCI EM IMI"),
    E("LU0378818131", "global_bonds", ("govt", "government", "sovereign"), "FTSE World Government Bond (cubierto)"),
    E("IE00B3VTML14", "euro_gov_bonds", ("3-7",), "Euro Government 3-7 años"),
    # --- Sectores y temáticas ---
    E("IE00BM67HT60", "tech", ("information technology", "info tech"), "MSCI World Information Technology"),
    E("IE00B3WJKG14", "tech", ("information technology", "info tech"), "S&P 500 Information Technology"),
    E("IE00BMC38736", "semis", ("semiconductor",), "MVIS US Listed Semiconductor 25"),
    E("IE00BM67HK77", "healthcare", ("health",), "MSCI World Health Care"),
    E("IE00B43HR379", "healthcare", ("health",), "S&P 500 Health Care"),
    E("IE00BM67HL84", "financials", ("financial",), "MSCI World Financials"),
    E("IE00BM67HN09", "staples", ("consumer staples", "staples"), "MSCI World Consumer Staples"),
    E("IE00BM67HM91", "energy", ("energy",), "MSCI World Energy"),
    E("IE00B1XNHC34", "clean_energy", ("clean energy",), "S&P Global Clean Energy"),
    E("IE000YYE6WK5", "defense", ("defense", "defence"), "MarketVector Global Defense Industry"),
    E("IE00BYZK4552", "robotics", ("automation", "robotics"), "iSTOXX Automation & Robotics"),
    E("IE00B1TXK627", "water", ("water",), "S&P Global Water"),
    # IE00BDRK7J14 se quitó: no era el fondo de emergentes (la comprobación lo detectó).
]
# fmt: on
