from datetime import date

from sqlalchemy import func, select

from app.analysis.financials import ESEF_CONCEPTS, Financials
from app.analysis.reliability import cross_source_checks
from app.fundamentals.esef import Filing, match_entities, normalize_name, parse_facts
from app.fundamentals.esef_ingestion import link_leis, update_esef
from app.models import (
    EsefFiling,
    FinancialItem,
    Instrument,
    InstrumentType,
    UniverseMember,
)


def fact(concept, period, value, unit="iso4217:EUR", **extra_dims):
    return {
        "value": str(value),
        "dimensions": {
            "concept": concept,
            "entity": "lei:X",
            "period": period,
            "unit": unit,
            **extra_dims,
        },
    }


YEAR_2025 = "2025-01-01T00:00:00/2026-01-01T00:00:00"
END_2025 = "2026-01-01T00:00:00"


def test_leer_un_informe_xbrl_json():
    doc = {
        "facts": {
            "f1": fact("ifrs-full:Revenue", YEAR_2025, 1000),
            "f2": fact("ifrs-full:Assets", END_2025, 5000),
            # Desglose por segmento: no es la cifra total, se ignora.
            "f3": fact("ifrs-full:Revenue", YEAR_2025, 300, **{"ifrs-full:SegmentsAxis": "x"}),
            # Semestre (no es un ejercicio completo): se ignora.
            "f4": fact("ifrs-full:Revenue", "2025-01-01T00:00:00/2025-07-01T00:00:00", 480),
            # Concepto que no nos interesa: se ignora.
            "f5": fact("ifrs-full:NumberOfEmployees", YEAR_2025, 80, unit="pure"),
        }
    }
    items = {(i.item, i.period_end): i.value for i in parse_facts(doc)}
    assert items == {
        ("ifrs-full:Revenue", date(2025, 12, 31)): 1000,
        ("ifrs-full:Assets", date(2025, 12, 31)): 5000,
    }


def test_urls_con_espacios_y_acentos(monkeypatch):
    from app.fundamentals import esef

    requested = []

    class FakeResponse:
        headers = {}

        def read(self):
            return b"{}"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout):
        requested.append(req.full_url)
        return FakeResponse()

    monkeypatch.setattr(esef.urllib.request, "urlopen", fake_urlopen)
    esef._get_json("/LEI/2024-12-31/ESEF/ES/0/GESJ CONS-CCAA 2024 Realía.json")
    assert requested == [
        "https://filings.xbrl.org/LEI/2024-12-31/ESEF/ES/0/GESJ%20CONS-CCAA%202024%20Real%C3%ADa.json"
    ]


def test_no_se_pregunta_si_el_siguiente_informe_aun_no_puede_existir():
    from app.fundamentals.esef_ingestion import report_may_be_due

    # Tenemos el de 2025: el de 2026 no sale hasta 2027 → no hace falta preguntar.
    assert not report_may_be_due(date(2025, 12, 31), date(2026, 12, 8))
    assert report_may_be_due(date(2025, 12, 31), date(2027, 2, 15))
    assert report_may_be_due(date(2024, 12, 31), date(2026, 12, 8))  # falta el de 2025


def test_reintenta_si_el_servidor_pide_esperar(monkeypatch):
    import urllib.error

    from app.fundamentals import esef

    calls, waits = [], []

    class Ok:
        headers = {}

        def read(self):
            return b'{"ok": true}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {"Retry-After": "5"}, None)
        return Ok()

    monkeypatch.setattr(esef.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(esef, "sleep", waits.append)
    assert esef._get_json("/x") == {"ok": True}
    assert waits == [5]  # esperó lo que pidió el servidor


def test_normalizar_y_emparejar_nombres():
    assert normalize_name("Industria de Diseño Textil, S.A.") == "industria de diseno textil"
    entities = {
        "LEI1": "INDUSTRIA DE DISEÑO TEXTIL SA",
        "LEI2": "ACCIONA ENERGIA SA",
        "LEI3": "ACCIONA SA",
        "LEI4": "PRIMARK HOLDINGS",
    }
    m = match_entities(
        {1: "Industria de Diseño Textil, S.A.", 2: "Acciona, S.A.", 3: "Prim, S.A."}, entities
    )
    assert m[1][0] == "LEI1"
    assert m[2][0] == "LEI3"  # el nombre exacto gana a "Acciona Energía"
    assert 3 not in m  # "prim" no se empareja con "primark"


def test_enlazar_y_descargar_informes(session):
    inst = Instrument(
        type=InstrumentType.STOCK,
        ticker="ITX.T",
        name="Industria de Diseño Textil, S.A.",
        data_source="t",
    )
    session.add(inst)
    session.flush()
    session.add(UniverseMember(universe="t", instrument_id=inst.id))
    session.flush()

    linked = link_leis(
        session, "t", entities={"LEI-ITX-000000000000": "INDUSTRIA DE DISENO TEXTIL SA"}
    )
    assert len(linked) == 1 and inst.lei == "LEI-ITX-000000000000"

    filings = [Filing(date(2024, 12, 31), "/a.json"), Filing(date(2025, 12, 31), "/b.json")]
    fetched = []

    def fake_fetch(url):
        fetched.append(url)
        doc = {"facts": {"f": fact("ifrs-full:Revenue", YEAR_2025, 100)}}
        return parse_facts(doc)

    update_esef(session, inst, list_filings=lambda lei: filings, fetch=fake_fetch)
    update_esef(session, inst, list_filings=lambda lei: filings, fetch=fake_fetch)
    assert fetched == ["/a.json", "/b.json"]  # la segunda vez no se descarga nada
    assert (
        session.scalar(
            select(func.count()).select_from(EsefFiling).where(EsefFiling.instrument_id == inst.id)
        )
        == 2
    )
    assert (
        session.scalar(
            select(func.count())
            .select_from(FinancialItem)
            .where(FinancialItem.instrument_id == inst.id, FinancialItem.source == "esef")
        )
        == 1
    )


def test_contraste_entre_fuentes():
    yahoo = Financials(
        {
            date(2025, 12, 31): {
                "Total Revenue": 1000.0,
                "Net Income": 100.0,
                "Total Assets": 5000.0,
            },
            date(2024, 12, 31): {"Total Revenue": 900.0},
        }
    )
    official = Financials(
        {
            date(2025, 12, 31): {
                "ifrs-full:Revenue": 1000.0,
                "ifrs-full:ProfitLoss": 140.0,
                "ifrs-full:Assets": 5050.0,
            }
        },
        ESEF_CONCEPTS,
    )
    checks, year = cross_source_checks(yahoo, official)
    by_name = {c.name: c for c in checks}
    assert year == date(2025, 12, 31)
    assert by_name["Ventas"].status == "ok" and by_name["Ventas"].detail == "idénticas"
    assert by_name["Activos totales"].status == "ok"  # 1 % de diferencia
    assert by_name["Beneficio neto"].status == "error"  # 100 frente a 140
    assert by_name["Caja"].status == "sin_dato"


def test_beneficio_operativo_con_definicion_distinta_es_aviso():
    yahoo = Financials({date(2025, 12, 31): {"Operating Income": 100.0}})
    official = Financials(
        {date(2025, 12, 31): {"ifrs-full:ProfitLossFromOperatingActivities": 60.0}}, ESEF_CONCEPTS
    )
    checks, _ = cross_source_checks(yahoo, official)
    op = next(c for c in checks if c.name == "Beneficio operativo")
    assert op.status == "aviso" and "definiciones" in op.detail


def test_beneficios_retenidos_del_informe_oficial():
    from app.analysis.reliability import with_official_retained_earnings

    yahoo = Financials({date(2025, 12, 31): {"Retained Earnings": 950.0, "Net Income": 950.0}})
    official = Financials(
        {date(2025, 12, 31): {"ifrs-full:RetainedEarnings": 8000.0}}, ESEF_CONCEPTS
    )
    best = with_official_retained_earnings(yahoo, official)
    assert best.latest("retained_earnings") == 8000
    assert best.latest("net_income") == 950  # el resto no cambia
    assert yahoo.latest("retained_earnings") == 950  # la original no se toca


def test_informe_oficial_mal_etiquetado_se_descarta():
    y24, y23 = date(2024, 12, 31), date(2023, 12, 31)
    yahoo = Financials({y24: {"Total Assets": 3500.0}, y23: {"Total Assets": 3400.0}})
    official = Financials(
        {
            # 2024: "pasivos" igual a activos y además hay patrimonio → no cuadra
            y24: {
                "ifrs-full:Assets": 2000.0,
                "ifrs-full:Liabilities": 2000.0,
                "ifrs-full:Equity": 1100.0,
            },
            y23: {
                "ifrs-full:Assets": 3400.0,
                "ifrs-full:Liabilities": 1400.0,
                "ifrs-full:Equity": 2000.0,
            },
        },
        ESEF_CONCEPTS,
    )
    checks, year = cross_source_checks(yahoo, official)
    assert year == y23  # se salta 2024 y compara con 2023
    assert next(c for c in checks if c.name == "Activos totales").status == "ok"


def test_sin_ejercicio_comun_no_se_compara():
    yahoo = Financials({date(2025, 12, 31): {"Total Revenue": 1.0}})
    official = Financials({date(2022, 12, 31): {"ifrs-full:Revenue": 1.0}}, ESEF_CONCEPTS)
    assert cross_source_checks(yahoo, official) == ([], None)
