"""Centralized server-side policy enforcement for membership, consent & derived-data invalidation.

Every data read, forecast, simulation, import, export, assistant tool, and partner handoff
must pass through this module.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Iterable

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import (
    ConsentEvent,
    EffectiveConsent,
    ForecastRecord,
    JobRun,
    Merchant,
    MerchantMembership,
    ScenarioRecord,
    User,
)
from app.services.audit import record_audit_event

VALID_SCOPES: tuple[str, ...] = (
    "sales_forecast",
    "expense_analysis",
    "inventory_analysis",
    "debt_simulation",
    "partner_share",
)

SCOPE_PURPOSES: dict[str, str] = {
    "sales_forecast": "Generate demand and daily sales forecasts from aggregated sales history",
    "expense_analysis": "Analyze fixed/variable operating expenses and cash bridge",
    "inventory_analysis": "Evaluate SKU stock levels, sell-through, and reorder lead times",
    "debt_simulation": "Simulate loan schedules, Monte Carlo cash risk, and funding plans",
    "partner_share": "Prepare a one-time synthetic handoff preview/receipt for one named lender",
}


def require_merchant_membership(db: Session, user: User, merchant_id: str, resource: str) -> Merchant:
    """Verify merchant exists, is not deleted, and user holds membership."""
    merchant = db.scalar(
        select(Merchant).where(Merchant.id == merchant_id, Merchant.is_deleted == 0)
    )
    if merchant is None:
        record_audit_event(
            db,
            actor_user_id=user.id,
            merchant_id=merchant_id,
            event_type="merchant_not_found_or_deleted",
            outcome="denied",
            resource=resource,
            commit=True,
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Merchant not found.")

    membership = db.scalar(
        select(MerchantMembership).where(
            MerchantMembership.user_id == user.id,
            MerchantMembership.merchant_id == merchant_id,
        )
    )
    if membership is None:
        record_audit_event(
            db,
            actor_user_id=user.id,
            merchant_id=merchant_id,
            event_type="merchant_access_denied",
            outcome="denied",
            resource=resource,
            details={"reason": "not_a_member"},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: you do not have membership access to this merchant.",
        )
    return merchant


def get_effective_consent_map(db: Session, user_id: str, merchant_id: str) -> dict[str, EffectiveConsent]:
    """Return all EffectiveConsent rows for (user_id, merchant_id) keyed by scope."""
    rows = db.scalars(
        select(EffectiveConsent).where(
            EffectiveConsent.user_id == user_id,
            EffectiveConsent.merchant_id == merchant_id,
        )
    ).all()
    return {row.scope: row for row in rows}


def is_scope_granted(consent: EffectiveConsent | None, now: datetime | None = None) -> bool:
    """Check whether an EffectiveConsent row is currently active and unexpired."""
    if consent is None or consent.granted != 1:
        return False
    if consent.expires_at:
        check_now = now or datetime.now(timezone.utc)
        exp = datetime.fromisoformat(consent.expires_at)
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if check_now >= exp:
            return False
    return True


def check_access(
    db: Session,
    *,
    user: User,
    merchant_id: str,
    required_scopes: Iterable[str],
    purpose: str,
    resource: str,
) -> Merchant:
    """Single policy gate verifying membership + active consent scopes + purpose."""
    merchant = require_merchant_membership(db, user, merchant_id, resource)
    scopes = list(required_scopes)
    for sc in scopes:
        if sc not in VALID_SCOPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown consent scope: {sc}",
            )

    consent_map = get_effective_consent_map(db, user.id, merchant_id)
    now = datetime.now(timezone.utc)
    missing = [sc for sc in scopes if not is_scope_granted(consent_map.get(sc), now)]
    if missing:
        record_audit_event(
            db,
            actor_user_id=user.id,
            merchant_id=merchant_id,
            event_type="consent_scope_denied",
            outcome="denied",
            resource=resource,
            details={"missing_scopes": missing, "purpose": purpose},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "CONSENT_REQUIRED",
                "message": "Consent required for requested operation.",
                "missing_scopes": missing,
                "purpose": purpose,
            },
        )
    return merchant


def grant_consent(
    db: Session,
    *,
    user: User,
    merchant_id: str,
    scope: str,
    notice_version: str,
    purpose: str | None = None,
    recipient: str | None = None,
    expires_hours: int | None = None,
) -> tuple[ConsentEvent, EffectiveConsent]:
    """Grant a specific unbundled consent scope and append immutable consent event."""
    if scope not in VALID_SCOPES:
        raise HTTPException(status_code=400, detail=f"Invalid consent scope: {scope}")
    merchant = require_merchant_membership(db, user, merchant_id, "consent:grant")
    if scope == "partner_share" and not recipient:
        raise HTTPException(
            status_code=400,
            detail="partner_share consent requires an explicit named simulated recipient.",
        )

    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(hours=expires_hours)).isoformat() if expires_hours else None
    resolved_purpose = purpose or SCOPE_PURPOSES[scope]

    event = ConsentEvent(
        id=str(uuid.uuid4()),
        user_id=user.id,
        merchant_id=merchant_id,
        scope=scope,
        purpose=resolved_purpose,
        notice_version=notice_version,
        action="grant",
        recipient=recipient,
        expires_at=expires_at,
        created_at=now.isoformat(),
    )
    db.add(event)

    eff = db.scalar(
        select(EffectiveConsent).where(
            EffectiveConsent.user_id == user.id,
            EffectiveConsent.merchant_id == merchant_id,
            EffectiveConsent.scope == scope,
        )
    )
    if eff is None:
        eff = EffectiveConsent(
            id=str(uuid.uuid4()),
            user_id=user.id,
            merchant_id=merchant_id,
            scope=scope,
            purpose=resolved_purpose,
            notice_version=notice_version,
            granted=1,
            recipient=recipient,
            expires_at=expires_at,
            consent_version=merchant.consent_version,
            updated_at=now.isoformat(),
        )
        db.add(eff)
    else:
        eff.purpose = resolved_purpose
        eff.notice_version = notice_version
        eff.granted = 1
        eff.recipient = recipient
        eff.expires_at = expires_at
        eff.consent_version = merchant.consent_version
        eff.updated_at = now.isoformat()

    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="consent_granted",
        outcome="allowed",
        resource=f"consent:{scope}",
        details={"scope": scope, "notice_version": notice_version, "recipient": recipient},
    )
    db.commit()
    db.refresh(eff)
    return event, eff


def revoke_consent(
    db: Session,
    *,
    user: User,
    merchant_id: str,
    scope: str,
    notice_version: str = "1.0",
) -> tuple[ConsentEvent, int]:
    """Revoke consent immediately, bump merchant consent_version, invalidate derived caches & jobs."""
    if scope not in VALID_SCOPES:
        raise HTTPException(status_code=400, detail=f"Invalid consent scope: {scope}")
    merchant = require_merchant_membership(db, user, merchant_id, "consent:revoke")

    now_iso = datetime.now(timezone.utc).isoformat()
    merchant.consent_version += 1
    merchant.updated_at = now_iso
    new_version = merchant.consent_version

    event = ConsentEvent(
        id=str(uuid.uuid4()),
        user_id=user.id,
        merchant_id=merchant_id,
        scope=scope,
        purpose=SCOPE_PURPOSES[scope],
        notice_version=notice_version,
        action="revoke",
        recipient=None,
        expires_at=None,
        created_at=now_iso,
    )
    db.add(event)

    eff = db.scalar(
        select(EffectiveConsent).where(
            EffectiveConsent.user_id == user.id,
            EffectiveConsent.merchant_id == merchant_id,
            EffectiveConsent.scope == scope,
        )
    )
    if eff is None:
        eff = EffectiveConsent(
            id=str(uuid.uuid4()),
            user_id=user.id,
            merchant_id=merchant_id,
            scope=scope,
            purpose=SCOPE_PURPOSES[scope],
            notice_version=notice_version,
            granted=0,
            recipient=None,
            expires_at=None,
            consent_version=new_version,
            updated_at=now_iso,
        )
        db.add(eff)
    else:
        eff.granted = 0
        eff.recipient = None
        eff.expires_at = None
        eff.consent_version = new_version
        eff.updated_at = now_iso

    invalidated_count = invalidate_derived_data_for_scope(
        db, merchant_id=merchant_id, revoked_scope=scope, now_iso=now_iso
    )

    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="consent_revoked",
        outcome="allowed",
        resource=f"consent:{scope}",
        details={
            "scope": scope,
            "new_consent_version": new_version,
            "invalidated_derived_records": invalidated_count,
        },
    )
    db.commit()
    return event, invalidated_count


def invalidate_derived_data_for_scope(
    db: Session, *, merchant_id: str, revoked_scope: str, now_iso: str
) -> int:
    """Invalidate cached forecasts, scenarios, and in-flight jobs referencing revoked_scope."""
    count = 0
    forecasts = db.scalars(
        select(ForecastRecord).where(
            ForecastRecord.merchant_id == merchant_id,
            ForecastRecord.invalidated_at.is_(None),
        )
    ).all()
    for f in forecasts:
        scopes = json.loads(f.input_scopes_json)
        if revoked_scope in scopes:
            f.invalidated_at = now_iso
            count += 1

    scenarios = db.scalars(
        select(ScenarioRecord).where(
            ScenarioRecord.merchant_id == merchant_id,
            ScenarioRecord.invalidated_at.is_(None),
        )
    ).all()
    for s in scenarios:
        scopes = json.loads(s.input_scopes_json)
        if revoked_scope in scopes:
            s.invalidated_at = now_iso
            count += 1

    jobs = db.scalars(
        select(JobRun).where(
            JobRun.merchant_id == merchant_id,
            JobRun.status == "running",
        )
    ).all()
    for j in jobs:
        scopes = json.loads(j.required_scopes_json)
        if revoked_scope in scopes:
            j.status = "cancelled_consent_revoked"
            j.updated_at = now_iso
            count += 1

    return count


def invalidate_merchant_forecasts(db: Session, merchant_id: str, now_iso: str | None = None) -> None:
    """Invalidate forecasts when underlying ledger data changes (e.g., manual entry or CSV import)."""
    ts = now_iso or datetime.now(timezone.utc).isoformat()
    db.execute(
        update(ForecastRecord)
        .where(
            ForecastRecord.merchant_id == merchant_id,
            ForecastRecord.invalidated_at.is_(None),
        )
        .values(invalidated_at=ts)
    )


def start_job(
    db: Session,
    *,
    user: User,
    merchant_id: str,
    job_type: str,
    required_scopes: list[str],
    purpose: str,
) -> JobRun:
    """Create a tracked job run after checking access."""
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=required_scopes,
        purpose=purpose,
        resource=f"job:{job_type}",
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    job = JobRun(
        id=str(uuid.uuid4()),
        merchant_id=merchant_id,
        owner_user_id=user.id,
        job_type=job_type,
        required_scopes_json=json.dumps(required_scopes),
        consent_version=merchant.consent_version,
        status="running",
        result_ref=None,
        created_at=now_iso,
        updated_at=now_iso,
    )
    db.add(job)
    db.commit()
    return job


def verify_and_complete_job(
    db: Session,
    *,
    job_id: str,
    user: User,
    result_ref: str | None = None,
) -> JobRun:
    """Recheck consent & job cancellation status before publishing a job's output."""
    job = db.scalar(select(JobRun).where(JobRun.id == job_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status == "cancelled_consent_revoked":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Job aborted: consent was revoked before result publication.",
        )
    required_scopes = json.loads(job.required_scopes_json)
    merchant = check_access(
        db,
        user=user,
        merchant_id=job.merchant_id,
        required_scopes=required_scopes,
        purpose=f"publish:{job.job_type}",
        resource=f"job:{job.job_type}:publish",
    )
    if merchant.consent_version != job.consent_version:
        job.status = "cancelled_consent_revoked"
        job.updated_at = datetime.now(timezone.utc).isoformat()
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Job aborted: consent state changed while job was running.",
        )
    job.status = "completed"
    job.result_ref = result_ref
    job.updated_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    return job
