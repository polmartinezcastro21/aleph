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


def test_sin_ejercicio_comun_no_se_compara():
    yahoo = Financials({date(2025, 12, 31): {"Total Revenue": 1.0}})
    official = Financials({date(2022, 12, 31): {"ifrs-full:Revenue": 1.0}}, ESEF_CONCEPTS)
    assert cross_source_checks(yahoo, official) == ([], None)
