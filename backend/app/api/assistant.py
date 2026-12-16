"""Deterministic localized Assistant API route."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.assistant.engine import handle_assistant_query
from app.db import get_db
from app.models import User, UserSession
from app.schemas import AssistantRequest
from app.services.auth import enforce_rate_limit, require_csrf

router = APIRouter(tags=["assistant"])


@router.post("/api/merchants/{merchant_id}/assistant")
def query_assistant(
    merchant_id: str,
    payload: AssistantRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Process typed assistant query in EN/HI/KN via validated internal tools only."""
    _, user = session_and_user
    enforce_rate_limit("assistant", user.id, limit=40, window_seconds=60)
    return handle_assistant_query(
        db,
        user=user,
        merchant_id=merchant_id,
        message=payload.message,
        language=payload.language,
    )
