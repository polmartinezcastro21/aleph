"""API de noticias."""

from typing import Literal

from fastapi import APIRouter, Query

from app.api.deps import SessionDep
from app.news import service
from app.news.llm import TOPICS, OllamaClient

router = APIRouter(prefix="/api/news", tags=["noticias"])


@router.get("/status")
def status() -> dict:
    client = OllamaClient()
    return {"model": client.model, "ai_available": client.available(), "topics": TOPICS}


@router.get("/latest")
def latest(
    session: SessionDep,
    days: int = Query(7, ge=1, le=90),
    mood: Literal["pos", "neg"] | None = None,
) -> list[dict]:
    return service.latest(session, days, mood)


@router.get("/summary")
def summary(session: SessionDep, days: int = Query(30, ge=1, le=365)) -> dict:
    return service.summary(session, days)


@router.get("/company/{instrument_id}")
def company(instrument_id: int, session: SessionDep, days: int = Query(90, ge=1, le=365)):
    return service.company_news(session, instrument_id, days)
