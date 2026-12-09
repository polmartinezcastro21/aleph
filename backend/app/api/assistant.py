"""API del asistente de IA."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, SessionDep
from app.assistant import service
from app.news.llm import LLMUnavailable, OllamaClient

router = APIRouter(prefix="/api/assistant", tags=["asistente"])


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatIn(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=30)


def get_client() -> OllamaClient:
    return OllamaClient(timeout=180)


ClientDep = Annotated[OllamaClient, Depends(get_client)]


@router.get("/status")
def status(client: ClientDep) -> dict:
    """¿Está la IA local en marcha? (en la demo publicada, no)."""
    return {"available": client.available()}


@router.post("/chat")
def chat(body: ChatIn, session: SessionDep, user: CurrentUser, client: ClientDep) -> dict:
    try:
        reply = service.chat(session, user, [m.model_dump() for m in body.messages], client)
    except LLMUnavailable as e:
        raise HTTPException(
            503, "El asistente usa la IA de tu ordenador (Ollama) y no está en marcha"
        ) from e
    return {"answer": reply.answer, "tools_used": reply.tools_used}
