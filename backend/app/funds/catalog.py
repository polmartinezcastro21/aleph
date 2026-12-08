"""Catálogo inicial de fondos indexados y ETFs habituales para un inversor en España.

Los ISIN se comprueban al cargarlos: si Yahoo devuelve un nombre que no contiene ninguna de las
palabras esperadas, el fondo se descarta (mejor no tenerlo que tener uno equivocado).
Se pueden añadir más desde la app con su ISIN.
"""

from dataclasses import dataclass

# Categoría -> (nombre para mostrar, ISIN del ETF que sirve de referencia)
CATEGORIES: dict[str, tuple[str, str]] = {
    "global": ("Renta variable global (países desarrollados)", "IE00B4L5Y983"),  # MSCI World
    "global_all": ("Renta variable global (con emergentes)", "IE00B4L5Y983"),
    "sp500": ("Estados Unidos (S&P 500)", "IE00B5BMR087"),
    "emerging": ("Países emergentes", "IE00BKM4GZ66"),
    "europe": ("Europa", "IE00BK5BQX27"),
    "eurozone": ("Zona euro", "IE00BK5BQX27"),
    "japan": ("Japón", "IE00B4L5YX21"),
    "small_cap": ("Pequeñas empresas globales", "IE00BF4RFH31"),
    "global_bonds": ("Renta fija global (cubierta a euros)", "IE00BDBRDM35"),
    "euro_gov_bonds": ("Bonos de gobiernos de la zona euro", "IE00B4WXJJ64"),
}


@dataclass(frozen=True)
class CatalogEntry:
    isin: str
    category: str
    keywords: tuple[str, ...]  # alguna debe aparecer en el nombre que da Yahoo
    index_name: str
    # Cotización a usar (en euros). Si no se indica, la que encuentre la fuente por el ISIN.
    ticker: str | None = None


CATALOG: list[CatalogEntry] = [
    # --- ETFs de referencia (también se pueden comprar) ---
    CatalogEntry("IE00B4L5Y983", "global", ("msci world",), "MSCI World"),
    CatalogEntry(
        "IE00BK5BQT80", "global_all", ("all-world", "all world"), "FTSE All-World", "VWCE.DE"
    ),
    CatalogEntry("IE00B5BMR087", "sp500", ("s&p 500",), "S&P 500", "SXR8.DE"),
    CatalogEntry("IE00BKM4GZ66", "emerging", ("emerging", "em imi"), "MSCI EM IMI", "IS3N.DE"),
    CatalogEntry("IE00BK5BQX27", "europe", ("europe",), "FTSE Developed Europe"),
    CatalogEntry("IE00B4L5YX21", "japan", ("japan",), "MSCI Japan IMI", "IJPA.AS"),
    CatalogEntry("IE00BF4RFH31", "small_cap", ("small cap",), "MSCI World Small Cap", "IUSN.DE"),
    CatalogEntry(
        "IE00BDBRDM35",
        "global_bonds",
        ("aggregate", "agg"),
        "Bloomberg Global Aggregate",
        "EUNU.DE",
    ),
    CatalogEntry(
        "IE00B4WXJJ64", "euro_gov_bonds", ("govt", "government"), "Euro Government Bond", "EUNH.DE"
    ),
    # --- Fondos indexados Vanguard ---
    CatalogEntry("IE00B03HD191", "global", ("glb stk", "global stock"), "MSCI World"),
    CatalogEntry("IE0032126645", "sp500", ("u.s. 500", "us 500"), "S&P 500"),
    CatalogEntry("IE0031786696", "emerging", ("em mkts", "emerging"), "MSCI Emerging Markets"),
    # Ojo: "eur" no vale como palabra clave, casi todos los fondos llevan "EUR" en el nombre.
    CatalogEntry("IE0007987690", "europe", ("europ", "eurp"), "MSCI Europe"),
    CatalogEntry("IE0008248803", "eurozone", ("ezn", "eurozone", "€z"), "MSCI EMU"),
    CatalogEntry("IE0007286036", "japan", ("japan", "jpn"), "MSCI Japan"),
    CatalogEntry("IE00B42W4L06", "small_cap", ("small",), "MSCI World Small Cap"),
    CatalogEntry("IE00B18GC888", "global_bonds", ("bd", "bond"), "Bloomberg Global Aggregate"),
    CatalogEntry("IE0007472115", "euro_gov_bonds", ("gov",), "Bloomberg Euro Government"),
    # --- Fondos indexados Amundi ---
    CatalogEntry("LU0996182563", "global", ("world",), "MSCI World"),
    CatalogEntry("LU0996179007", "sp500", ("s&p 500", "s&p500"), "S&P 500"),
    CatalogEntry("LU0996177134", "emerging", ("emerging", "emerg"), "MSCI Emerging Markets"),
    # --- Fondos indexados Fidelity ---
    CatalogEntry("IE00BYX5NX33", "global", ("world",), "MSCI World"),
    CatalogEntry("IE00BYX5MX67", "sp500", ("s&p 500", "s&p500"), "S&P 500"),
    # --- Fondos indexados iShares ---
    CatalogEntry("IE00BD0NCM55", "global", ("developed world", "dev wld", "world"), "MSCI World"),
    # IE00BDRK7J14 se quitó: no era el fondo de emergentes (la comprobación lo detectó).
]
