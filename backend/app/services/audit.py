"""Privacy-preserving append-only audit logger.

Strictly forbids persisting passwords, session tokens, financial amounts,
CSV contents, raw assistant prompts, or personal identifiers in audit logs.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditEvent

FORBIDDEN_AUDIT_KEYS = {
    "password",
    "password_hash",
    "token",
    "csrf_token",
    "session_token",
    "amount",
    "amount_paise",
    "revenue",
    "revenue_paise",
    "cash",
    "closing_cash_paise",
    "loan_amount",
    "prompt",
    "raw_prompt",
    "csv",
    "csv_content",
    "pan",
    "aadhaar",
    "upi",
    "phone",
    "account_number",
}

SENSITIVE_VALUE_RE = re.compile(
    r"(?:₹\s?\d[\d,]*|paise\s*[:=]\s*\d+|[A-Z]{5}\d{4}[A-Z]|\b\d{12}\b)",
    re.IGNORECASE,
)


def sanitize_audit_details(details: dict[str, Any] | None) -> str:
    """Return a JSON string containing only safe operational metadata."""
    if not details:
        return "{}"
    cleaned: dict[str, Any] = {}
    for key, value in details.items():
        low_key = str(key).lower()
        if any(bad in low_key for bad in FORBIDDEN_AUDIT_KEYS):
            cleaned[key] = "[REDACTED]"
            continue
        if isinstance(value, str):
            cleaned[key] = SENSITIVE_VALUE_RE.sub("[REDACTED]", value)[:180]
        elif isinstance(value, (int, float, bool)) or value is None:
            cleaned[key] = value
        elif isinstance(value, list):
            cleaned[key] = [str(v)[:60] for v in value[:10]]
        else:
            cleaned[key] = str(value)[:120]
    return json.dumps(cleaned, sort_keys=True)


def record_audit_event(
    db: Session,
    *,
    event_type: str,
    outcome: str,
    resource: str,
    actor_user_id: str | None = None,
    merchant_id: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditEvent:
    """Append an immutable audit event with sanitized operational metadata."""
    event = AuditEvent(
        id=str(uuid.uuid4()),
        actor_user_id=actor_user_id,
        merchant_id=merchant_id,
        event_type=event_type,
        outcome=outcome,
        resource=resource[:120],
        detail_safe=sanitize_audit_details(details),
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    db.add(event)
    if commit:
        db.commit()
    return event
