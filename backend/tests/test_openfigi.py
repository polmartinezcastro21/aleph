# ruff: noqa: E501 - datos de prueba más legibles en una línea
from app.funds import openfigi


def test_consulta_por_lotes():
    calls = []

    def post(body):
        calls.append(len(body))
        return [{"data": [{"ticker": "SXR8", "name": "ISHARES CORE S&P 500"}]} if b["idValue"] == "A" else {"error": "No identifier found."} for b in body]

    out = openfigi.lookup(["A"] + [f"X{i}" for i in range(11)], post=post, sleep=lambda s: None)
    assert calls == [10, 2] and out == {"A": {"name": "ISHARES CORE S&P 500", "tickers": {"SXR8"}}}


def test_etf_por_su_cotizacion():
    figi = {"name": "ISHARES GLB AGG EUR-H ACC", "tickers": {"EUNA", "AGGH"}}
    assert openfigi.check("EUNA.DE", "iShares Global Aggregate", figi, "IE00BDBRDM35")[0] == "ok"
    assert openfigi.check("EUNU.DE", "iShares Global Aggregate", figi, "IE00BDBRDM35")[0] == "dudoso"
    # Yahoo usa a veces el propio ISIN como código: entonces se comparan los nombres.
    assert openfigi.check("IE00BDBRDM35.SG", "iShares Global Aggregate Bond", figi, "IE00BDBRDM35")[0] == "ok"


def test_fondo_por_su_nombre_aunque_este_abreviado():
    assert openfigi.check("0P1.F", "Vanguard Jpn Stk Idx € Acc", {"name": "VNGRD-JPAN STCK INDX F-EURAC", "tickers": set()})[0] == "ok"
    assert openfigi.check("0P1.F", "Fidelity MSCI World Index EUR P Acc", {"name": "FIDELITY-MSCI WLD IDX-PAEUR", "tickers": set()})[0] == "ok"
    assert openfigi.check("0P1.F", "Amundi MSCI World AE-C", {"name": "AMUNDI MSCI JAPAN", "tickers": set()})[0] == "dudoso"
    assert openfigi.check("0P1.F", "Vanguard Global Stock Index", {"name": "VANGUARD EURO GOVT BOND", "tickers": set()})[0] == "dudoso"
    assert openfigi.check("0P1.F", "Lo que sea", None) == (None, None)
