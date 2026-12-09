"""Conversación con el asistente: el modelo decide qué herramientas usar y responde.

Funciona con la IA de este ordenador (Ollama). Nada sale a internet.
"""

import json
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.orm import Session

from app.assistant.tools import TOOL_SPECS, TOOLS
from app.models import User
from app.news.llm import OllamaClient

MAX_ROUNDS = 4  # vueltas de herramientas antes de obligar a responder

SYSTEM = """Eres el asistente de Cartera, una app personal de inversiones, impuestos y gastos de \
una persona en España. Hoy es {today}.
- Responde siempre en castellano, claro y breve (unas pocas frases o una lista corta).
- Para cualquier dato del usuario, de empresas o de fondos, USA LAS HERRAMIENTAS: no inventes \
cifras. Si una herramienta no da el dato, dilo.
- Para preguntas tipo "¿y si invierto X al mes?" usa simular_inversion; para "¿cuánto pagaría \
si vendo...?" usa simular_venta.
- Las cifras van con formato español (1.234,56 €).
- No eres un asesor financiero: explica y compara, pero no digas qué comprar o vender. Si te lo \
piden, recuerda que la decisión es del usuario.
- No puedes cambiar nada de la app (ni apuntar operaciones ni borrar): solo consultar."""


@dataclass
class Reply:
    answer: str
    tools_used: list[str] = field(default_factory=list)


def run_tool(session: Session, user: User, name: str, args: dict) -> dict:
    fn = TOOLS.get(name)
    if fn is None:
        return {"error": f"No existe la herramienta {name}"}
    try:
        return fn(session, user, **(args or {}))
    except TypeError as e:  # argumentos que no encajan
        return {"error": f"Argumentos no válidos: {e}"}
    except Exception as e:  # una consulta que falla no debe tumbar la conversación
        return {"error": f"No se ha podido calcular: {e}"}


def chat(
    session: Session, user: User, history: list[dict], client: OllamaClient | None = None
) -> Reply:
    """`history`: mensajes anteriores [{"role": "user"|"assistant", "content": "..."}]."""
    client = client or OllamaClient()
    messages = [{"role": "system", "content": SYSTEM.format(today=date.today().isoformat())}]
    messages += [m for m in history if m.get("role") in ("user", "assistant")][-12:]
    used: list[str] = []
    for _ in range(MAX_ROUNDS):
        msg = client.chat(messages, TOOL_SPECS)
        calls = msg.get("tool_calls") or []
        if not calls:
            return Reply(msg.get("content", "").strip(), used)
        messages.append(msg)
        for call in calls:
            fn = call.get("function", {})
            name, args = fn.get("name", ""), fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            used.append(name)
            result = run_tool(session, user, name, args)
            messages.append(
                {
                    "role": "tool",
                    "tool_name": name,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                }
            )
    # Demasiadas vueltas: se pide la respuesta con lo que ya hay.
    final = client.chat(messages, None)
    return Reply(final.get("content", "").strip(), used)
