from types import SimpleNamespace

from app import notify


def alerta(sev, title="Algo pasa"):
    return SimpleNamespace(severity=sev, title=title, detail="detalle")


def test_canal_secreto():
    a, b = notify.new_topic(), notify.new_topic()
    assert a != b and a.startswith("aleph-") and len(a) == 30


def test_envia_las_mas_graves_primero_y_resume_el_resto():
    sent = []
    alerts = [alerta("info", f"i{i}") for i in range(6)] + [alerta("grave", "g")]
    assert notify.push_alerts("t", "info", alerts, sent.append) == 6
    assert sent[0]["title"] == "g" and sent[0]["priority"] == 5
    assert sent[-1]["title"] == "Y 2 alertas más en Aleph"


def test_respeta_la_gravedad_minima():
    sent = []
    notify.push_alerts("t", "aviso", [alerta("info"), alerta("aviso", "a")], sent.append)
    assert [s["title"] for s in sent] == ["a"]
    assert sent[0]["topic"] == "t" and sent[0]["tags"] == ["warning"]
