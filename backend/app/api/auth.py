"""Authentication routes: login, logout, session inspection, and CSRF refresh."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import User, UserSession
from app.schemas import LoginRequest, SessionResponse, UserSummary
from app.services.audit import record_audit_event
from app.services.auth import (
    create_session,
    enforce_rate_limit,
    get_current_session_and_user,
    invalidate_session,
    require_csrf,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=SessionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> SessionResponse:
    """Authenticate local user with Argon2id, create hashed session token & CSRF token."""
    settings = get_settings()
    client_host = request.client.host if request.client else "unknown"
    enforce_rate_limit("login", client_host, limit=40, window_seconds=60)

    user = db.scalar(
        select(User).where(User.username == payload.username.strip(), User.is_active == 1)
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        record_audit_event(
            db,
            event_type="auth_login_failed",
            outcome="denied",
            resource="/api/auth/login",
            details={"username": payload.username.strip()[:32]},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    _, csrf_token = create_session(db, user, response)
    record_audit_event(
        db,
        actor_user_id=user.id,
        event_type="auth_login_succeeded",
        outcome="allowed",
        resource="/api/auth/login",
        details={"demo_mode": settings.allow_demo_mode},
        commit=True,
    )
    return SessionResponse(
        authenticated=True,
        user=UserSummary(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            role=user.role,
        ),
        csrf_token=csrf_token,
        demo_mode=settings.allow_demo_mode,
    )


@router.get("/session", response_model=SessionResponse)
def get_session(
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
) -> SessionResponse:
    """Return current authenticated user and CSRF token."""
    sess, user = session_and_user
    settings = get_settings()
    return SessionResponse(
        authenticated=True,
        user=UserSummary(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            role=user.role,
        ),
        csrf_token=sess.csrf_token,
        demo_mode=settings.allow_demo_mode,
    )


@router.post("/logout")
def logout(
    response: Response,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Invalidate current session in DB and clear HttpOnly cookie."""
    sess, user = session_and_user
    invalidate_session(db, sess, response)
    record_audit_event(
        db,
        actor_user_id=user.id,
        event_type="auth_logout",
        outcome="allowed",
        resource="/api/auth/logout",
        commit=True,
    )
    return {"ok": True, "logged_out": True}
