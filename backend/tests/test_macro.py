# ruff: noqa: E501 - datos de prueba más legibles en una línea
import json
from datetime import date

from app.macro import BY_KEY, service, sources


def test_lee_el_csv_del_bce_y_de_la_fed():
    ecb = b"KEY,FREQ,TIME_PERIOD,OBS_VALUE\nFM.B,B,2026-06-11,2.0\nFM.B,B,2026-09-16,2.5\n"
    assert sources.parse_ecb(ecb) == [(date(2026, 6, 11), 2.0), (date(2026, 9, 16), 2.5)]
    fred = b"observation_date,DGS10\n2026-12-09,4.92\n2026-12-10,.\n2026-12-11,4.93\n"
    assert sources.parse_fred(fred) == [(date(2026, 12, 9), 4.92), (date(2026, 12, 11), 4.93)]


def test_lee_el_json_de_eurostat():
    raw = json.dumps(
        {
            "value": {"0": 3.2, "2": 3.0},
            "dimension": {
                "time": {"category": {"index": {"2026-09": 0, "2026-10": 1, "2026-11": 2}}}
            },
        }
    ).encode()
    assert sources.parse_eurostat(raw) == [(date(2026, 9, 1), 3.2), (date(2026, 11, 1), 3.0)]


def test_inflacion_de_eeuu_a_partir_del_indice():
    pts = [(date(2025, 11, 1), 300.0), (date(2026, 10, 1), 306.0), (date(2026, 11, 1), 309.0)]
    assert sources.year_over_year(pts) == [(date(2026, 11, 1), 3.0)]


def test_resumen_cambios_en_puntos_o_en_porcentaje():
    tipos = service.summarize(
        BY_KEY["ecb_rate"], [(date(2025, 12, 1), 2.0), (date(2026, 12, 1), 2.5)], date(2026, 12, 12)
    )
    assert tipos["value"] == 2.5 and tipos["change_1y"] == 0.5 and tipos["change_is_points"]
    ibex = service.summarize(
        BY_KEY["ibex"],
        [(date(2025, 12, 1), 10000.0), (date(2026, 12, 1), 12000.0)],
        date(2026, 12, 12),
    )
    assert abs(ibex["change_1y"] - 0.2) < 1e-9


def test_lecturas():
    r = {
        x["title"]: x
        for x in service.readings(
            {
                "ecb_rate": 2.0,
                "es_cpi": 3.0,
                "ea_cpi": 2.1,
                "fed_rate": 4.5,
                "us_10y": 4.0,
                "vix": 35,
                "es_10y": 3.5,
                "ea_10y": 3.0,
            }
        )
    }
    assert r["Tu dinero parado"]["tone"] == "bad"  # el depósito no cubre la inflación
    assert r["Inflación frente al objetivo del BCE"]["tone"] == "good"
    assert r["Curva de tipos de EE. UU."]["tone"] == "bad"  # invertida
    assert r["Ánimo del mercado"]["tone"] == "bad" and "Pánico" in r["Ánimo del mercado"]["text"]
    assert "50 centésimas" in r["Prima de riesgo de España"]["text"]


def test_actualiza_y_sigue_si_una_fuente_falla(session):
    def fetch(s, since):
        if s.source == "fred":
            raise TimeoutError("lenta")
        return [(date(2026, 12, 1), 1.0), (date(2026, 12, 2), 2.0)]

    out = service.update(session, fetch, progress=lambda _: None)
    assert out["ecb_rate"] == 2 and out["us_10y"].startswith("error")
    panel = service.panel(session, date(2026, 12, 12))
    ibex = next(s for s in panel["series"] if s["key"] == "ibex")
    assert ibex["value"] == 2.0 and len(ibex["history"]) == 2
    assert next(s for s in panel["series"] if s["key"] == "us_10y")["value"] is None
    assert panel["updated"] == date(2026, 12, 2)


def test_panel_con_coma_decimal_y_tipo_del_bce_vigente_hoy(session):
    service.update(
        session,
        lambda s, since: [(date(2026, 9, 16), 2.5)] if s.key in ("ecb_rate", "es_cpi") else [],
        progress=lambda _: None,
    )
    panel = service.panel(session, date(2026, 12, 12))
    ecb = next(s for s in panel["series"] if s["key"] == "ecb_rate")
    assert ecb["date"] == date(2026, 12, 12) and ecb["change_1m"] == 0
    assert "2,50 %" in panel["readings"][0]["text"] and panel["updated"] == date(2026, 9, 16)
