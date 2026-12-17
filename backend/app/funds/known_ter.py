"""Comisiones (TER, en %) de fondos y ETFs que Yahoo no da, según la información pública de cada
gestora a diciembre de 2026. Se usan solo si Yahoo no la da y no se ha puesto a mano desde la
ficha. Las gestoras cambian sus comisiones: conviene revisarlas en el folleto (KID).
"""

SOURCE = "Gestora, dato público (dic-2026; revisar en el KID)"

KNOWN_TER: dict[str, float] = {
    # Vanguard (ETFs)
    "IE00B3XXRP09": 0.07,  # S&P 500 (distribución)
    "IE00BFMXXD54": 0.07,  # S&P 500 (acumulación)
    "IE00B3RBWM25": 0.19,  # FTSE All-World (distribución)
    "IE00BKX55T58": 0.12,  # FTSE Developed World (distribución)
    "IE00BK5BQV03": 0.12,  # FTSE Developed World (acumulación)
    "IE00B945VV12": 0.10,  # FTSE Developed Europe (distribución)
    "IE00B95PGT31": 0.15,  # FTSE Japan
    "IE00B9F5YL18": 0.15,  # FTSE Developed Asia Pacific ex Japan
    "IE00B810Q511": 0.09,  # FTSE 100
    "IE00BZ163G84": 0.09,  # EUR Corporate Bond
    "IE00BH04GL39": 0.07,  # EUR Eurozone Government Bond
    "IE00BG47KH54": 0.10,  # Global Aggregate Bond (cubierto a euros)
    "IE00BMVB5P51": 0.25,  # LifeStrategy 60 % Equity
    "IE00BNG8L278": 0.24,  # ESG Global All Cap
    # Vanguard (fondos indexados)
    "IE00B03HD209": 0.18,  # Global Stock Index (clase en dólares)
    "IE00B1G3DH73": 0.10,  # U.S. 500 Stock Index (cubierto a euros)
    "IE00B04FFJ44": 0.12,  # Euro Investment Grade Bond Index
    "IE0007201266": 0.16,  # Pacific ex-Japan Stock Index
    # Fidelity
    "IE00BYX5M476": 0.20,  # MSCI Emerging Markets Index
    # iShares
    "IE0008471009": 0.10,  # Core EURO STOXX 50
    "IE00BJ5JPG56": 0.28,  # MSCI China
    "IE00B4ND3602": 0.12,  # Physical Gold ETC
    # Invesco, WisdomTree, VanEck, Deutsche Börse
    "IE00B3YCGJ38": 0.05,  # Invesco S&P 500
    "IE00B579F325": 0.12,  # Invesco Physical Gold
    "JE00B1VS3770": 0.39,  # WisdomTree Physical Gold
    "IE00BMC38736": 0.35,  # VanEck Semiconductor
    "DE000A0S9GB0": 0.00,  # Xetra-Gold (sin comisión de gestión; cobra custodia en el bróker)
}
