"""API de objetivos de ahorro."""

from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.api.exports import refresh_later
from app.api.portfolios import _get_portfolio
from app.models import Portfolio, PortfolioKind, SavingsGoal
from app.planning.goals import goal_status
from app.portfolio import service as portfolio_service

router = APIRouter(prefix="/api/goals", tags=["objetivos"])


class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    target_amount: Decimal = Field(gt=0, le=100_000_000)
    target_date: date
    portfolio_id: int | None = None
    monthly_plan: Decimal | None = Field(default=None, ge=0, le=1_000_000)
    expected_return: Decimal = Field(default=Decimal("0.05"), ge=-0.05, le=0.15)


class GoalOut(BaseModel):
    id: int
    name: str
    target_amount: float
    target_date: date
    portfolio_id: int | None
    portfolio_name: str | None
    monthly_plan: float | None
    expected_return: float
    months_left: int
    current: float
    progress: float
    required_monthly: float
    pace_monthly: float
    pace_source: str  # "plan" (lo que has dicho) o "historial" (lo que vienes aportando)
    projected: float
    projected_bad: float
    projected_good: float
    on_track: bool
    reached: bool


def _portfolios(session: SessionDep, user: CurrentUser, goal: SavingsGoal) -> list[Portfolio]:
    if goal.portfolio_id:
        p = session.get(Portfolio, goal.portfolio_id)
        return [p] if p and p.user_id == user.id else []
    return list(
        session.scalars(
            select(Portfolio).where(
                Portfolio.user_id == user.id, Portfolio.kind == PortfolioKind.REAL
            )
        )
    )


def _status(session: SessionDep, user: CurrentUser, goal: SavingsGoal) -> GoalOut:
    today = date.today()
    current = contributed_6m = 0.0
    vol_weighted = value_with_vol = 0.0
    names = []
    for p in _portfolios(session, user, goal):
        s = portfolio_service.summary(session, p, today)
        current += s.value
        names.append(p.name)
        if s.risk:
            vol_weighted += s.risk.view.volatility * s.value
            value_with_vol += s.value
        since = today - timedelta(days=183)
        contributed_6m += -sum(
            t.cash_flow for t in portfolio_service.load_txs(session, p.id) if t.date >= since
        )
    if goal.monthly_plan is not None:
        pace, source = float(goal.monthly_plan), "plan"
    else:
        pace, source = max(contributed_6m / 6, 0.0), "historial"
    vol = vol_weighted / value_with_vol if value_with_vol else 0.12
    st = goal_status(
        float(goal.target_amount),
        goal.target_date,
        current,
        pace,
        today,
        annual_return=float(goal.expected_return),
        volatility=vol,
    )
    return GoalOut(
        id=goal.id,
        name=goal.name,
        target_amount=float(goal.target_amount),
        target_date=goal.target_date,
        portfolio_id=goal.portfolio_id,
        portfolio_name=names[0] if goal.portfolio_id and names else None,
        monthly_plan=float(goal.monthly_plan) if goal.monthly_plan is not None else None,
        expected_return=float(goal.expected_return),
        pace_source=source,
        **st.__dict__,
    )


def _goal(session: SessionDep, user: CurrentUser, goal_id: int) -> SavingsGoal:
    goal = session.get(SavingsGoal, goal_id)
    if goal is None or goal.user_id != user.id:
        raise HTTPException(404, "Objetivo no encontrado")
    return goal


def _check(session: SessionDep, user: CurrentUser, body: GoalIn) -> None:
    if body.target_date <= date.today():
        raise HTTPException(422, "La fecha del objetivo tiene que ser futura")
    if body.portfolio_id is not None:
        _get_portfolio(session, user, body.portfolio_id)


@router.get("")
def list_goals(session: SessionDep, user: CurrentUser) -> list[GoalOut]:
    goals = session.scalars(
        select(SavingsGoal).where(SavingsGoal.user_id == user.id).order_by(SavingsGoal.target_date)
    )
    return [_status(session, user, g) for g in goals]


@router.post("", status_code=201)
def create_goal(
    body: GoalIn, session: SessionDep, user: CurrentUser, tasks: BackgroundTasks
) -> GoalOut:
    _check(session, user, body)
    goal = SavingsGoal(user_id=user.id, **body.model_dump())
    session.add(goal)
    session.commit()
    refresh_later(tasks, user)
    return _status(session, user, goal)


@router.put("/{goal_id}")
def update_goal(
    goal_id: int, body: GoalIn, session: SessionDep, user: CurrentUser, tasks: BackgroundTasks
) -> GoalOut:
    goal = _goal(session, user, goal_id)
    _check(session, user, body)
    for k, v in body.model_dump().items():
        setattr(goal, k, v)
    session.commit()
    refresh_later(tasks, user)
    return _status(session, user, goal)


@router.delete("/{goal_id}", status_code=204)
def delete_goal(goal_id: int, session: SessionDep, user: CurrentUser) -> None:
    session.delete(_goal(session, user, goal_id))
    session.commit()
