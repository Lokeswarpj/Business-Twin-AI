"""Local authentication, opaque session tokens, Argon2id hashing, CSRF & rate limiting."""

from __future__ import annotations

import hashlib
import re
import secrets
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import User, UserSession
from app.services.audit import record_audit_event

SESSION_COOKIE_NAME = "bt_session"
_password_hasher = PasswordHasher()

# Simple per-process sliding-window rate limiter keyed by (bucket, key)
_RATE_LIMIT_LOG: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def reset_rate_limiter() -> None:
    """Clear rate limiter state (intended for automated tests)."""
    _RATE_LIMIT_LOG.clear()


def enforce_rate_limit(bucket: str, key: str, limit: int, window_seconds: int = 60) -> None:
    """Enforce sliding-window rate limit; raise 429 on breach."""
    now = time.monotonic()
    q = _RATE_LIMIT_LOG[(bucket, key)]
    cutoff = now - window_seconds
    while q and q[0] < cutoff:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded for {bucket}. Please wait briefly and retry.",
        )
    q.append(now)


def hash_password(plain_password: str) -> str:
    """Hash a password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def hash_session_token(raw_token: str) -> str:
    """Hash opaque session token before persisting in SQLite."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_session(db: Session, user: User, response: Response) -> tuple[UserSession, str]:
    """Create a DB session storing only token hash and set HttpOnly/SameSite cookie."""
    settings = get_settings()
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=settings.session_ttl_hours)

    sess = UserSession(
        id=str(uuid.uuid4()),
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        csrf_token=csrf_token,
        expires_at=expires_at.isoformat(),
        revoked_at=None,
        created_at=now.isoformat(),
    )
    db.add(sess)
    db.commit()

    is_secure = settings.cookie_secure or settings.cookie_samesite == "none"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite=settings.cookie_samesite,
        secure=is_secure,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return sess, csrf_token


def invalidate_session(db: Session, session_obj: UserSession, response: Response) -> None:
    """Revoke session in DB and expire session cookie."""
    settings = get_settings()
    session_obj.revoked_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        samesite=settings.cookie_samesite,
        secure=settings.cookie_secure or settings.cookie_samesite == "none",
    )


def _validate_origin_header(request: Request) -> None:
    """Verify Origin or Referer against allowed origins (including single-origin HTTPS host)."""
    settings = get_settings()
    allowed = set(settings.cors_origin_list)
    allowed.add(f"http://{settings.app_host}:{settings.app_port}")
    allowed.add(f"http://localhost:{settings.app_port}")

    host_hdr = request.headers.get("x-forwarded-host") or request.headers.get("host")
    proto_hdr = request.headers.get("x-forwarded-proto") or request.url.scheme
    if host_hdr:
        clean_host = host_hdr.split(",")[0].strip()
        clean_proto = proto_hdr.split(",")[0].strip()
        allowed.add(f"{clean_proto}://{clean_host}")

    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    regex = settings.cors_origin_regex.strip()
    if origin:
        clean_origin = origin.rstrip("/")
        regex_ok = bool(regex and re.fullmatch(regex, clean_origin))
        if clean_origin not in allowed and not regex_ok:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Origin check failed for state-changing request.",
            )
    elif referer:
        parsed_ref = urlsplit(referer)
        ref_origin = f"{parsed_ref.scheme}://{parsed_ref.netloc}" if parsed_ref.scheme else ""
        matched = any(referer.startswith(a + "/") or referer == a for a in allowed)
        regex_ok = bool(regex and ref_origin and re.fullmatch(regex, ref_origin))
        if not matched and not regex_ok:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Referer check failed for state-changing request.",
            )


def get_current_session_and_user(
    request: Request,
    db: Session = Depends(get_db),
    bt_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> tuple[UserSession, User]:
    """Authenticate opaque session cookie, check expiry & revocation."""
    if not bt_session:
        record_audit_event(
            db,
            event_type="auth_missing_session",
            outcome="denied",
            resource=request.url.path,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token_hash = hash_session_token(bt_session)
    sess = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
    if sess is None or sess.revoked_at is not None:
        record_audit_event(
            db,
            event_type="auth_invalid_session",
            outcome="denied",
            resource=request.url.path,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or logged-out session.",
        )

    now = datetime.now(timezone.utc)
    exp = datetime.fromisoformat(sess.expires_at)
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now >= exp:
        record_audit_event(
            db,
            actor_user_id=sess.user_id,
            event_type="auth_expired_session",
            outcome="denied",
            resource=request.url.path,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )

    user = db.scalar(select(User).where(User.id == sess.user_id, User.is_active == 1))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive.")
    return sess, user


def require_csrf(
    request: Request,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    db: Session = Depends(get_db),
) -> tuple[UserSession, User]:
    """Enforce Origin + CSRF token check on state-changing cookie-authenticated routes."""
    sess, user = session_and_user
    _validate_origin_header(request)
    if not x_csrf_token or not secrets.compare_digest(x_csrf_token, sess.csrf_token):
        record_audit_event(
            db,
            actor_user_id=user.id,
            event_type="csrf_validation_failed",
            outcome="denied",
            resource=request.url.path,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid CSRF token.",
        )
    return sess, user
