"""Privacy Centre, DPDP Consent, Export, Correction, Deletion, Audit, and Grievance routes."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    AssistantMessage,
    AuditEvent,
    ConsentEvent,
    ConsentNotice,
    DailyCashSnapshot,
    DailySale,
    EffectiveConsent,
    Expense,
    ForecastRecord,
    ImportBatch,
    InventoryLot,
    JobRun,
    Loan,
    LoanRepayment,
    MerchantMembership,
    MockHandoff,
    Product,
    Purchase,
    RightsRequest,
    ScenarioRecord,
    User,
    UserSession,
)
from app.schemas import (
    ConsentActionRequest,
    DeleteMerchantDataRequest,
    MerchantUpdateRequest,
    RightsRequestCreate,
)
from app.services.audit import record_audit_event
from app.services.auth import enforce_rate_limit, get_current_session_and_user, require_csrf
from app.services.crypto import decrypt_payload, encrypt_payload
from app.services.policy import (
    SCOPE_PURPOSES,
    VALID_SCOPES,
    get_effective_consent_map,
    grant_consent,
    is_scope_granted,
    require_merchant_membership,
    revoke_consent,
)

router = APIRouter(tags=["privacy"])


@router.get("/api/privacy/notices")
def list_privacy_notices(
    language: str | None = Query(default=None, pattern="^(en|hi|kn)$"),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return versioned DPDP privacy notices in English, Hindi, and Kannada."""
    stmt = select(ConsentNotice)
    if language:
        stmt = stmt.where(ConsentNotice.language == language)
    notices = db.scalars(stmt.order_by(ConsentNotice.language)).all()
    return {
        "notices": [
            {
                "id": n.id,
                "version": n.version,
                "language": n.language,
                "title": n.title,
                "body_markdown": n.body_markdown,
                "categories": json.loads(n.categories_json),
                "purposes": json.loads(n.purposes_json),
                "retention_summary": n.retention_summary,
                "grievance_contact": n.grievance_contact,
                "published_at": n.published_at,
            }
            for n in notices
        ],
        "scopes": [
            {"scope": sc, "purpose": SCOPE_PURPOSES[sc]} for sc in VALID_SCOPES
        ],
    }


@router.get("/api/merchants/{merchant_id}/consents")
def get_merchant_consents(
    merchant_id: str,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return effective consent state and immutable consent history for this merchant."""
    _, user = session_and_user
    merchant = require_merchant_membership(db, user, merchant_id, "privacy:consents:read")
    eff_map = get_effective_consent_map(db, user.id, merchant_id)
    now = datetime.now(timezone.utc)

    effective = []
    for scope in VALID_SCOPES:
        row = eff_map.get(scope)
        active = is_scope_granted(row, now)
        effective.append(
            {
                "scope": scope,
                "purpose": row.purpose if row else SCOPE_PURPOSES[scope],
                "granted": active,
                "notice_version": row.notice_version if row else "1.0",
                "recipient": row.recipient if (row and active) else None,
                "expires_at": row.expires_at if (row and active) else None,
                "consent_version": row.consent_version if row else merchant.consent_version,
                "updated_at": row.updated_at if row else None,
            }
        )

    events = db.scalars(
        select(ConsentEvent)
        .where(ConsentEvent.user_id == user.id, ConsentEvent.merchant_id == merchant_id)
        .order_by(ConsentEvent.created_at.desc())
        .limit(50)
    ).all()

    return {
        "merchant_id": merchant.id,
        "consent_version": merchant.consent_version,
        "effective_consents": effective,
        "history": [
            {
                "id": ev.id,
                "scope": ev.scope,
                "purpose": ev.purpose,
                "notice_version": ev.notice_version,
                "action": ev.action,
                "recipient": ev.recipient,
                "expires_at": ev.expires_at,
                "created_at": ev.created_at,
            }
            for ev in events
        ],
    }


@router.post("/api/merchants/{merchant_id}/consents/grant")
def grant_merchant_consent(
    merchant_id: str,
    payload: ConsentActionRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Grant one explicit unbundled consent scope."""
    _, user = session_and_user
    ev, eff = grant_consent(
        db,
        user=user,
        merchant_id=merchant_id,
        scope=payload.scope,
        notice_version=payload.notice_version,
        purpose=payload.purpose,
        recipient=payload.recipient,
        expires_hours=payload.expires_hours,
    )
    return {
        "ok": True,
        "event_id": ev.id,
        "scope": eff.scope,
        "granted": bool(eff.granted),
        "consent_version": eff.consent_version,
        "notice_version": eff.notice_version,
    }


@router.post("/api/merchants/{merchant_id}/consents/revoke")
def revoke_merchant_consent(
    merchant_id: str,
    payload: ConsentActionRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Revoke consent immediately and invalidate derived forecasts, scenarios & running jobs."""
    _, user = session_and_user
    ev, invalidated = revoke_consent(
        db,
        user=user,
        merchant_id=merchant_id,
        scope=payload.scope,
        notice_version=payload.notice_version,
    )
    return {
        "ok": True,
        "event_id": ev.id,
        "scope": payload.scope,
        "granted": False,
        "invalidated_derived_records": invalidated,
    }


@router.get("/api/merchants/{merchant_id}/audit")
def list_merchant_audit_events(
    merchant_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return scrubbed audit events scoped strictly to this merchant."""
    _, user = session_and_user
    require_merchant_membership(db, user, merchant_id, "privacy:audit:read")
    rows = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.merchant_id == merchant_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
    ).all()
    return {
        "merchant_id": merchant_id,
        "events": [
            {
                "id": r.id,
                "event_type": r.event_type,
                "outcome": r.outcome,
                "resource": r.resource,
                "detail_safe": json.loads(r.detail_safe),
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


@router.post("/api/merchants/{merchant_id}/privacy/export")
def export_own_data_and_consents(
    merchant_id: str,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Export merchant profile, consent history, rights requests, and summary counts."""
    _, user = session_and_user
    enforce_rate_limit("privacy_export", user.id, limit=15, window_seconds=60)
    merchant = require_merchant_membership(db, user, merchant_id, "privacy:export")

    consents = db.scalars(
        select(ConsentEvent)
        .where(ConsentEvent.user_id == user.id, ConsentEvent.merchant_id == merchant_id)
        .order_by(ConsentEvent.created_at.desc())
    ).all()
    eff_rows = db.scalars(
        select(EffectiveConsent).where(
            EffectiveConsent.user_id == user.id, EffectiveConsent.merchant_id == merchant_id
        )
    ).all()
    rights = db.scalars(
        select(RightsRequest).where(
            RightsRequest.user_id == user.id, RightsRequest.merchant_id == merchant_id
        )
    ).all()
    handoffs = db.scalars(
        select(MockHandoff).where(
            MockHandoff.user_id == user.id, MockHandoff.merchant_id == merchant_id
        )
    ).all()

    notes_plain = None
    if merchant.encrypted_notes:
        try:
            notes_plain = decrypt_payload(
                merchant.encrypted_notes, aad_context=f"{merchant.id}:merchants:notes"
            )
        except Exception:
            notes_plain = "[Encrypted payload unreadable]"

    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="privacy_data_exported",
        outcome="allowed",
        resource="privacy:export",
        details={"consent_event_count": len(consents)},
        commit=True,
    )

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "notice": (
            "Local prototype data export. Downloaded copies outside this app cannot be remotely "
            "revoked after export."
        ),
        "merchant": {
            "id": merchant.id,
            "name": merchant.name,
            "category": merchant.category,
            "city": merchant.city,
            "currency": merchant.currency,
            "timezone": merchant.timezone,
            "operating_reserve_inr": round(merchant.operating_reserve_paise / 100.0, 2),
            "monthly_fixed_cost_inr": round(merchant.monthly_fixed_cost_paise / 100.0, 2),
            "last_synced_date": merchant.last_synced_date,
            "notes": notes_plain,
        },
        "effective_consents": [
            {
                "scope": e.scope,
                "granted": bool(e.granted),
                "purpose": e.purpose,
                "notice_version": e.notice_version,
                "recipient": e.recipient,
                "updated_at": e.updated_at,
            }
            for e in eff_rows
        ],
        "consent_history": [
            {
                "id": c.id,
                "scope": c.scope,
                "action": c.action,
                "notice_version": c.notice_version,
                "recipient": c.recipient,
                "created_at": c.created_at,
            }
            for c in consents
        ],
        "rights_requests": [
            {
                "id": r.id,
                "request_type": r.request_type,
                "subject": r.subject,
                "status": r.status,
                "created_at": r.created_at,
            }
            for r in rights
        ],
        "mock_handoffs": [
            {
                "id": h.id,
                "lender_name": h.lender_name,
                "purpose": h.purpose,
                "status": h.status,
                "created_at": h.created_at,
            }
            for h in handoffs
        ],
    }


@router.patch("/api/merchants/{merchant_id}/profile")
def update_merchant_profile(
    merchant_id: str,
    payload: MerchantUpdateRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Correct merchant profile attributes (DPDP right to correction)."""
    _, user = session_and_user
    merchant = require_merchant_membership(db, user, merchant_id, "merchant:profile:update")
    if payload.name is not None:
        merchant.name = payload.name.strip()
    if payload.city is not None:
        merchant.city = payload.city.strip()
    if payload.operating_reserve_inr is not None:
        merchant.operating_reserve_paise = int(round(payload.operating_reserve_inr * 100))
    if payload.monthly_fixed_cost_inr is not None:
        merchant.monthly_fixed_cost_paise = int(round(payload.monthly_fixed_cost_inr * 100))
    merchant.updated_at = datetime.now(timezone.utc).isoformat()

    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="merchant_profile_corrected",
        outcome="allowed",
        resource="merchant:profile",
    )
    db.commit()
    return {
        "ok": True,
        "merchant_id": merchant.id,
        "name": merchant.name,
        "city": merchant.city,
        "operating_reserve_inr": round(merchant.operating_reserve_paise / 100.0, 2),
        "monthly_fixed_cost_inr": round(merchant.monthly_fixed_cost_paise / 100.0, 2),
    }


@router.delete("/api/merchants/{merchant_id}/data")
def delete_merchant_data(
    merchant_id: str,
    payload: DeleteMerchantDataRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Delete merchant raw and derived records with explicit confirmation phrase.

    Retains only minimal pseudonymous audit evidence documenting the erasure event.
    """
    _, user = session_and_user
    merchant = require_merchant_membership(db, user, merchant_id, "privacy:delete")
    expected = f"DELETE {merchant.slug}"
    if payload.confirmation_phrase.strip() != expected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Confirmation phrase must match '{expected}'.",
        )

    for model in (
        AssistantMessage,
        MockHandoff,
        RightsRequest,
        JobRun,
        ScenarioRecord,
        ForecastRecord,
        ImportBatch,
        DailyCashSnapshot,
        LoanRepayment,
        Loan,
        Purchase,
        Expense,
        DailySale,
        InventoryLot,
        Product,
        EffectiveConsent,
        ConsentEvent,
        MerchantMembership,
    ):
        db.execute(delete(model).where(model.merchant_id == merchant_id))

    merchant.is_deleted = 1
    merchant.name = f"[DELETED-{merchant.id[:8]}]"
    merchant.encrypted_notes = None
    merchant.updated_at = datetime.now(timezone.utc).isoformat()

    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="merchant_data_erased",
        outcome="allowed",
        resource="privacy:delete",
        details={"erasure_scope": "raw_and_derived_records", "audit_retained": True},
    )
    db.commit()
    return {
        "ok": True,
        "deleted_merchant_id": merchant_id,
        "note": (
            "Raw records, derived forecasts, scenarios, and cached outputs deleted. "
            "Minimal pseudonymous audit entry retained."
        ),
    }


@router.post("/api/merchants/{merchant_id}/rights-requests")
def submit_rights_request(
    merchant_id: str,
    payload: RightsRequestCreate,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Create a local DPDP rights or grievance ticket with encrypted description."""
    _, user = session_and_user
    require_merchant_membership(db, user, merchant_id, "privacy:rights:create")
    req_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    enc_desc = encrypt_payload(
        payload.description.strip(),
        aad_context=f"{merchant_id}:rights_requests:{req_id}",
    )
    row = RightsRequest(
        id=req_id,
        user_id=user.id,
        merchant_id=merchant_id,
        request_type=payload.request_type,
        subject=payload.subject.strip(),
        description_encrypted=enc_desc,
        status="submitted",
        resolution_note="Logged locally in prototype grievance queue.",
        created_at=now_iso,
        updated_at=now_iso,
    )
    db.add(row)
    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="rights_request_created",
        outcome="allowed",
        resource="privacy:rights_requests",
        details={"request_type": payload.request_type, "ticket_id": req_id},
    )
    db.commit()
    return {
        "ok": True,
        "ticket": {
            "id": row.id,
            "request_type": row.request_type,
            "subject": row.subject,
            "status": row.status,
            "resolution_note": row.resolution_note,
            "created_at": row.created_at,
        },
    }


@router.get("/api/merchants/{merchant_id}/rights-requests")
def list_rights_requests(
    merchant_id: str,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List local grievance & DPDP rights tickets for this merchant."""
    _, user = session_and_user
    require_merchant_membership(db, user, merchant_id, "privacy:rights:list")
    rows = db.scalars(
        select(RightsRequest)
        .where(RightsRequest.merchant_id == merchant_id, RightsRequest.user_id == user.id)
        .order_by(RightsRequest.created_at.desc())
    ).all()
    items = []
    for r in rows:
        try:
            desc = decrypt_payload(
                r.description_encrypted,
                aad_context=f"{merchant_id}:rights_requests:{r.id}",
            )
        except Exception:
            desc = "[Encrypted description]"
        items.append(
            {
                "id": r.id,
                "request_type": r.request_type,
                "subject": r.subject,
                "description": desc,
                "status": r.status,
                "resolution_note": r.resolution_note,
                "created_at": r.created_at,
            }
        )
    return {"merchant_id": merchant_id, "tickets": items}
