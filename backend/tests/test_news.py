from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.models import Instrument, InstrumentType, NewsAnalysis, NewsItem
from app.news.ingestion import analyze_pending, fetch_news
from app.news.llm import Analysis, validate
from app.news.sources import RawNews, parse_rss, search_name

RSS = b"""<?xml version="1.0"?><rss><channel>
<item><title>Amper gana un contrato de defensa - Expansi\xc3\xb3n</title>
<link>https://news.example/1</link><pubDate>Thu, 03 Dec 2026 10:00:00 GMT</pubDate>
<source url="https://expansion.com">Expansi\xc3\xb3n</source></item>
<item><title>Sin enlace</title><pubDate>Thu, 03 Dec 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""


def test_leer_rss_de_google_news():
    items = parse_rss(RSS)
    assert len(items) == 1  # el que no tiene enlace se descarta
    assert items[0].title == "Amper gana un contrato de defensa"  # sin " - Medio"
    assert items[0].source_name == "Expansión"


def test_comprobar_que_la_respuesta_es_de_ese_titular():
    from app.news.llm import _same_start

    titular = "ACS, caballo ganador para UBS en 2027"
    assert _same_start("ACS, caballo", titular)  # la IA a veces copia solo 2 palabras
    assert _same_start("acs caballo ganador para", titular)
    assert not _same_start("ACS", titular)  # una sola palabra no basta
    assert not _same_start("Gestamp comunica", titular)


def test_busqueda_con_contexto_para_nombres_ambiguos():
    from app.news.sources import search_query

    assert search_query("AMP.MC", "Amper, S.A.") == '"Amper"'
    assert "trenes" in search_query("CAF.MC", "Construcciones y Auxiliar de Ferrocarriles, S.A.")


def test_nombre_de_busqueda():
    assert search_name("ITX.MC", "Industria de Diseño Textil, S.A.") == "Inditex"
    assert search_name("AMP.MC", "Amper, S.A.") == "Amper"
    assert search_name("XXX.MC", "Grupo Ejemplo Socimi, S.A.") == "Grupo Ejemplo"


def test_validar_respuesta_de_la_ia():
    titulares = [
        "ACS gana un contrato en Australia",
        "Gestamp comunica un contrato de liquidez",
        "Amper presenta resultados",
        "Inditex abre tienda",
    ]

    def r(i, start, tone="neutra", topic="negocio", **extra):
        return {
            "i": i,
            "start": start,
            "relevant": True,
            "summary": "s",
            "tone": tone,
            "topic": topic,
            **extra,
        }

    data = {
        "items": [
            r(0, "ACS gana un contrato", tone="muy_positiva"),
            r(0, "ACS gana un contrato", tone="negativa"),  # repetido: se ignora
            r(7, "Fuera de rango"),
            r(1, "Gestamp comunica un", topic="inventado"),
            r(2, "Inditex abre tienda"),  # ¡cruzado! es el titular 3, no el 2
            {"i": 3, "start": "Inditex abre tienda", "relevant": True},  # incompleto
        ]
    }
    out = validate(data, titulares)
    assert [a.index for a in out] == [0, 1]
    assert out[0].sentiment == 1.0  # "muy_positiva"
    assert out[1].sentiment == 0.0 and out[1].topic == "otros"  # tema desconocido


class FakeLLM:
    model = "falso"

    def __init__(self):
        self.calls = []

    def analyze_headlines(self, company, headlines, sources=None):
        self.calls.append((company, headlines))
        return [
            Analysis(i, "contrato" in h, 0.5 if "contrato" in h else 0.0, "negocio", h[:20])
            for i, h in enumerate(headlines)
        ]


def test_recoger_y_analizar(session):
    inst = Instrument(
        type=InstrumentType.STOCK, ticker="AMP.MC", name="Amper, S.A.", data_source="t"
    )
    session.add(inst)
    session.flush()
    now = datetime.now(UTC)
    raw = [
        RawNews(f"https://n/{i}", f"Amper firma un contrato {i}", "Medio", now - timedelta(days=i))
        for i in range(3)
    ] + [RawNews("https://n/x", "Cotización de Amper hoy", "Web", now)]
    queries = []

    def source(query, days):
        queries.append(query)
        return raw

    assert fetch_news(session, inst, source=source) == 4
    assert fetch_news(session, inst, source=source) == 0  # no se duplican
    assert queries == ['"Amper"', '"Amper"']

    llm = FakeLLM()
    assert analyze_pending(session, llm, progress=lambda *_: None) == 4
    assert analyze_pending(session, llm, progress=lambda *_: None) == 0  # ya analizados
    assert len(llm.calls) == 1 and llm.calls[0][0] == "Amper (Amper, S.A.)"
    relevant = session.scalar(
        select(func.count())
        .select_from(NewsAnalysis)
        .join(NewsItem)
        .where(NewsItem.instrument_id == inst.id, NewsAnalysis.relevant)
    )
    assert relevant == 3


def test_google_news_reintenta_si_corta_por_exceso(monkeypatch):
    import io
    import urllib.error

    from app.news import sources

    calls = []

    def fake_open(req, timeout):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
        return io.BytesIO(b"<rss><channel></channel></rss>")

    monkeypatch.setattr(sources.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    assert sources.google_news('"Amper"') == [] and len(calls) == 3
