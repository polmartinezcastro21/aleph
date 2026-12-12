"""Avisos en el móvil con ntfy (https://ntfy.sh): gratis, sin cuenta y sin datos personales.

Aleph funciona en el PC y el móvil no puede conectarse a él, así que los avisos pasan por un
servidor de ntfy: Aleph publica en un «canal» con un nombre secreto y aleatorio, y el móvil (con
la app ntfy o su web) está suscrito a ese canal. Quien no conozca el nombre no puede leerlos.

Solo se envía el título y una frase de cada alerta (nunca importes de la cartera ni datos de la
cuenta).
"""

import json
import secrets
import urllib.request

from app.config import settings

SEVERITY_ORDER = {"info": 0, "aviso": 1, "grave": 2}
PRIORITY = {"info": 3, "aviso": 4, "grave": 5}
TAGS = {"info": "information_source", "aviso": "warning", "grave": "rotating_light"}
MAX_PER_ROUND = 5


def new_topic() -> str:
    """Un nombre de canal imposible de adivinar."""
    return "aleph-" + secrets.token_hex(12)


def send(topic: str, title: str, message: str, severity: str = "info", post=None) -> None:
    body = {
        "topic": topic,
        "title": title[:250],
        "message": message[:1000] or title,
        "priority": PRIORITY.get(severity, 3),
        "tags": [TAGS.get(severity, "information_source")],
    }
    if post is not None:  # para los tests
        post(body)
        return
    req = urllib.request.Request(
        settings.ntfy_server.rstrip("/"),
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        r.read()


def push_alerts(topic: str, min_severity: str, alerts: list, post=None) -> int:
    """Envía las alertas nuevas que lleguen a la gravedad mínima. Devuelve cuántos avisos salen."""
    floor = SEVERITY_ORDER.get(min_severity, 0)
    wanted = [a for a in alerts if SEVERITY_ORDER.get(a.severity, 0) >= floor]
    wanted.sort(key=lambda a: -SEVERITY_ORDER.get(a.severity, 0))
    for a in wanted[:MAX_PER_ROUND]:
        send(topic, a.title, a.detail or "", a.severity, post)
    rest = len(wanted) - MAX_PER_ROUND
    if rest > 0:
        send(topic, f"Y {rest} alertas más en Aleph", "Ábrelas en Aleph → Alertas.", "info", post)
    return min(len(wanted), MAX_PER_ROUND) + (1 if rest > 0 else 0)
