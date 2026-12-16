"""Configurable retention cleanup command for demo records and old audit logs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditEvent, ForecastRecord, JobRun, ScenarioRecord, UserSession


def run_retention_cleanup(
    *,
    demo_days: int | None = None,
    security_days: int | None = None,
) -> dict[str, int]:
    """Delete expired sessions, invalidated derived caches older than retention, and aged logs."""
    settings = get_settings()
    d_days = demo_days if demo_days is not None else settings.retention_demo_records_days
    s_days = security_days if security_days is not None else settings.retention_security_logs_days

    now = datetime.now(timezone.utc)
    demo_cutoff = (now - timedelta(days=d_days)).isoformat()
    sec_cutoff = (now - timedelta(days=s_days)).isoformat()

    with SessionLocal() as db:
        sess_res = db.execute(delete(UserSession).where(UserSession.expires_at < now.isoformat()))
        fc_res = db.execute(
            delete(ForecastRecord).where(
                ForecastRecord.invalidated_at.is_not(None),
                ForecastRecord.created_at < demo_cutoff,
            )
        )
        sc_res = db.execute(
            delete(ScenarioRecord).where(
                ScenarioRecord.invalidated_at.is_not(None),
                ScenarioRecord.created_at < demo_cutoff,
            )
        )
        job_res = db.execute(delete(JobRun).where(JobRun.created_at < demo_cutoff))
        aud_res = db.execute(delete(AuditEvent).where(AuditEvent.created_at < sec_cutoff))
        db.commit()
        return {
            "expired_sessions_deleted": sess_res.rowcount or 0,
            "invalidated_forecasts_deleted": fc_res.rowcount or 0,
            "invalidated_scenarios_deleted": sc_res.rowcount or 0,
            "old_jobs_deleted": job_res.rowcount or 0,
            "aged_audit_events_deleted": aud_res.rowcount or 0,
        }


if __name__ == "__main__":
    summary = run_retention_cleanup()
    print(f"Retention cleanup summary: {summary}")
