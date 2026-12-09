"""Análisis de titulares con una IA que funciona en el propio ordenador (Ollama).

No se envía nada a internet: el modelo corre en la tarjeta gráfica local.
"""

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3:8b"

TOPICS = {
    "resultados": "Resultados y cuentas",
    "deuda": "Deuda y financiación",
    "ampliacion": "Ampliación de capital o nuevas acciones",
    "dividendos": "Dividendos y recompras",
    "adquisiciones": "Compras, ventas y fusiones",
    "negocio": "Contratos, pedidos y negocio",
    "legal": "Regulación, juicios y sanciones",
    "directivos": "Directivos y gobierno",
    "analistas": "Opiniones de analistas",
    "cotizacion": "Movimientos de la cotización",
    "otros": "Otros",
}

SYSTEM_PROMPT = """Eres un analista financiero prudente. Recibes titulares de prensa numerados \
sobre una empresa cotizada española. Para CADA titular, en este orden:
- i: el número del titular.
- start: copia literal de las 4 primeras palabras de ese titular.
- relevant: true si el titular trata de verdad sobre esa empresa y su negocio; false si es \
publicidad, una ficha de cotización genérica, una lista de muchas empresas, un artículo sobre \
otra empresa o un patrocinio deportivo o cultural. Ojo con los homónimos: usa la razón social \
entre paréntesis para comprobar que se trata de ESA empresa y no de otra con un nombre parecido.
- summary: una frase corta en castellano: qué pasa y por qué importa (o no) al accionista.
- tone: el efecto razonable para un accionista de esa empresa, según el resumen:
  muy_negativa (quiebra, fraude, pérdidas o sanciones graves, desplome),
  negativa (malos resultados, rebaja de recomendación, multa, ampliación de capital que diluye),
  neutra (trámites rutinarios, nombramientos, noticias sin efecto claro, contratos de liquidez),
  positiva (contratos, buenos resultados, subida de recomendación o de precio objetivo),
  muy_positiva (resultados excepcionales, una compra o un contrato que cambia la empresa).
  La mayoría de noticias son neutras. Un precio objetivo por encima de la cotización es positivo.
- topic: uno de: {topics}.
Responde solo con el JSON pedido."""

# Categoría de tono -> valor numérico (a un modelo pequeño se le dan mejor las categorías)
TONES = {
    "muy_negativa": -1.0,
    "negativa": -0.5,
    "neutra": 0.0,
    "positiva": 0.5,
    "muy_positiva": 1.0,
}


@dataclass
class Analysis:
    index: int
    relevant: bool
    sentiment: float
    topic: str
    summary: str


class LLMUnavailable(Exception):
    pass


def _schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    # El orden importa: primero el resumen y después el tono, para que el
                    # modelo "razone" antes de juzgar.
                    "properties": {
                        "i": {"type": "integer"},
                        "start": {"type": "string"},
                        "relevant": {"type": "boolean"},
                        "summary": {"type": "string"},
                        "tone": {"type": "string", "enum": list(TONES)},
                        "topic": {"type": "string", "enum": list(TOPICS)},
                    },
                    "required": ["i", "start", "relevant", "summary", "tone", "topic"],
                },
            }
        },
        "required": ["items"],
    }


class OllamaClient:
    def __init__(self, model: str = DEFAULT_MODEL, url: str = OLLAMA_URL, timeout: int = 300):
        self.model, self.url, self.timeout = model, url, timeout

    def available(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.url}/api/tags", timeout=5) as r:
                names = [m["name"] for m in json.load(r).get("models", [])]
            return any(n == self.model or n.startswith(self.model + ":") for n in names)
        except (urllib.error.URLError, TimeoutError, ValueError):
            return False

    def chat_json(self, system: str, user: str, schema: dict) -> dict:
        body = json.dumps(
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "format": schema,  # la respuesta tiene que cumplir este esquema
                "stream": False,
                "think": False,  # sin "razonamiento" visible: más rápido
                "options": {"temperature": 0},  # siempre la misma respuesta para lo mismo
            }
        ).encode()
        req = urllib.request.Request(
            f"{self.url}/api/chat", data=body, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                content = json.load(r)["message"]["content"]
        except (urllib.error.URLError, TimeoutError) as e:
            raise LLMUnavailable(f"No se puede hablar con Ollama: {e}") from e
        return json.loads(content)

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """Una vuelta de conversación. Devuelve el mensaje del modelo (puede pedir herramientas)."""
        body = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "tools": tools or [],
                "stream": False,
                "think": False,
                "options": {"temperature": 0.2},
            }
        ).encode()
        req = urllib.request.Request(
            f"{self.url}/api/chat", data=body, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.load(r)["message"]
        except (urllib.error.URLError, TimeoutError) as e:
            raise LLMUnavailable(f"No se puede hablar con Ollama: {e}") from e

    def analyze_headlines(
        self, company: str, headlines: list[str], sources: list[str | None] | None = None
    ) -> list[Analysis]:
        system = SYSTEM_PROMPT.format(topics=", ".join(TOPICS))
        # El medio ayuda a detectar homónimos (p. ej. una noticia publicada por otra "CAF").
        sources = sources or [None] * len(headlines)
        numbered = "\n".join(
            f"{i}. {h}" + (f"  [medio: {s}]" if s else "")
            for i, (h, s) in enumerate(zip(headlines, sources, strict=True))
        )
        user = f"Empresa: {company}\nTitulares:\n{numbered}"
        data = self.chat_json(system, user, _schema())
        return validate(data, headlines)


def _words(text: str, n: int = 4) -> list[str]:
    return re.findall(r"\w+", text.lower())[:n]


def _same_start(copied: str, headline: str) -> bool:
    """¿Las palabras que copió la IA son el principio del titular? (Basta con 2.)"""
    got, real = _words(copied), _words(headline)
    k = min(len(got), len(real))
    return k >= min(2, len(real)) and got[:k] == real[:k]


def validate(data: dict, headlines: list[str]) -> list[Analysis]:
    """Comprueba la respuesta de la IA: un modelo pequeño puede equivocarse.

    - Formato: se descartan respuestas incompletas, repetidas o con un número fuera de rango.
    - Cruces: la IA copia el inicio de cada titular; si no coincide con el titular de ese
      número, ha mezclado respuestas y se descarta (ese titular se reintentará otro día).
    """
    out = {}
    for x in data.get("items", []):
        try:
            i = int(x["i"])
            if not 0 <= i < len(headlines) or i in out:
                continue
            if not _same_start(str(x["start"]), headlines[i]):
                continue  # la respuesta no corresponde a este titular
            sentiment = TONES[x["tone"]]
            topic = x["topic"] if x.get("topic") in TOPICS else "otros"
            out[i] = Analysis(
                i, bool(x["relevant"]), sentiment, topic, str(x.get("summary", ""))[:400]
            )
        except (KeyError, TypeError, ValueError):
            continue
    return [out[i] for i in sorted(out)]
