# ruff: noqa: E501 - datos de prueba más legibles en una línea
from app.models import Instrument, InstrumentType, NewsItem, UniverseMember
from app.news import cnmv

XML = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><Channel><Title>CNMV - Informaci\xc3\xb3n privilegiada.</Title>
<item><Title>INDRA SISTEMAS, S.A.</Title>
<description><![CDATA[<p>La sociedad comunica la adquisici\xc3\xb3n de una empresa de radares</p>]]></description>
<link><![CDATA[https://www.cnmv.es/webservices/verificacion?e=1]]></link>
<guid isPermaLink="false"><![CDATA[20261214090000-1]]></guid>
<pubDate>Mon, 14 Dec 2026 08:00:00 GMT</pubDate></item>
<item><Title>EMPRESA DESCONOCIDA, S.A.</Title><link><![CDATA[https://www.cnmv.es/x]]></link>
<guid><![CDATA[2]]></guid><pubDate>Mon, 14 Dec 2026 08:00:00 GMT</pubDate></item>
</Channel></rss>"""


def test_lee_el_canal_aunque_tenga_mayusculas_y_cdata():
    (f, g) = cnmv.parse_feed(XML, "CNMV · Información privilegiada")
    assert f.title.startswith("INDRA SISTEMAS, S.A. — La sociedad comunica")
    assert f.guid == "20261214090000-1" and f.published_at.year == 2026
    assert g.title == "EMPRESA DESCONOCIDA, S.A."


def test_se_guarda_como_noticia_de_su_empresa(session):
    indra = Instrument(
        type=InstrumentType.STOCK, ticker="IDR.MC", name="Indra Sistemas, S.A.", data_source="t"
    )
    session.add(indra)
    session.flush()
    session.add(UniverseMember(universe="es", instrument_id=indra.id))
    session.flush()
    filings = cnmv.parse_feed(XML, "CNMV · Información privilegiada")
    assert cnmv.store(session, filings) == 1  # la desconocida no se asigna a nadie
    item = session.query(NewsItem).filter_by(instrument_id=indra.id).one()
    assert item.source_name == "CNMV · Información privilegiada"
    assert cnmv.store(session, filings) == 0  # no se repite
