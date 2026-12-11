from datetime import UTC, datetime

from app import live
from app.models import Instrument, InstrumentType, UniverseMember
from app.news.sources import RawNews


class SinPrecios:
    name = "fake"

    def __init__(self):
        self.pedidos = []

    def history(self, ticker, start):
        self.pedidos.append(ticker)
        return []


def test_una_noticia_nueva_pone_al_dia_a_esa_empresa(session):
    stock = InstrumentType.STOCK
    con = Instrument(type=stock, ticker="NEWS.MC", name="Con Noticias", data_source="t")
    sin = Instrument(type=stock, ticker="CALM.MC", name="Sin Noticias", data_source="t")
    session.add_all([con, sin])
    session.flush()
    session.add_all([UniverseMember(universe="es", instrument_id=i.id) for i in (con, sin)])
    session.flush()

    def noticias(query, days):
        if "Con Noticias" not in query and "NEWS" not in query:
            return []
        return [RawNews("https://ejemplo.com/n1", "Con Noticias gana un contrato", "Diario",
                        datetime.now(UTC))]  # fmt: skip

    precios = SinPrecios()
    r = live.run_once(session, news_source=noticias, prices=precios)
    assert r.new_news == 1 and r.refreshed == ["NEWS.MC"]
    assert precios.pedidos == ["NEWS.MC"]  # solo se actualiza la que salió en las noticias
    # La misma noticia no cuenta dos veces.
    again = live.run_once(session, news_source=noticias, prices=precios)
    assert again.new_news == 0 and again.refreshed == []
