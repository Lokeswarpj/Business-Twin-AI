"""Forecasting, model metrics, AI-off ablation, and model retrain routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.ml.forecast import clear_model_cache, generate_merchant_forecast, load_evaluation_metrics
from app.ml.train import train_and_evaluate
from app.models import User, UserSession
from app.services.audit import record_audit_event
from app.services.auth import enforce_rate_limit, get_current_session_and_user, require_csrf
from app.services.policy import check_access, start_job, verify_and_complete_job

router = APIRouter(tags=["forecast"])


@router.get("/api/merchants/{merchant_id}/forecast")
def get_forecast(
    merchant_id: str,
    horizon: int = Query(default=30),
    ai_enabled: bool = Query(default=True),
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Generate or fetch consent-valid multi-step forecast (7, 30, 60, or 90 days)."""
    if horizon not in (7, 30, 60, 90):
        raise HTTPException(status_code=400, detail="horizon must be one of 7, 30, 60, 90.")
    _, user = session_and_user
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["sales_forecast"],
        purpose="Generate conditional sales and expense forecast",
        resource=f"forecast:h{horizon}",
    )
    job = start_job(
        db,
        user=user,
        merchant_id=merchant_id,
        job_type="forecast",
        required_scopes=["sales_forecast"],
        purpose="Generate conditional sales and expense forecast",
    )
    result = generate_merchant_forecast(
        db,
        merchant=merchant,
        owner_user_id=user.id,
        horizon_days=horizon,
        ai_enabled=ai_enabled,
        use_cache=True,
    )
    verify_and_complete_job(db, job_id=job.id, user=user, result_ref=f"h{horizon}")
    return result


@router.get("/api/model/metrics")
def get_model_metrics(
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
) -> dict[str, object]:
    """Return real chronological holdout evaluation metrics and baseline comparisons."""
    metrics = load_evaluation_metrics()
    if metrics is None:
        return {
            "ready": False,
            "message": "Trained ML model metrics not found. Run python -m app.ml.train.",
        }
    return {"ready": True, **metrics}


@router.post("/api/model/retrain")
def retrain_models(
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Retrain ML models on synthetic dataset and clear in-memory artifact cache."""
    _, user = session_and_user
    enforce_rate_limit("model_retrain", user.id, limit=3, window_seconds=120)
    metrics = train_and_evaluate()
    clear_model_cache()
    record_audit_event(
        db,
        actor_user_id=user.id,
        event_type="ml_model_retrained",
        outcome="allowed",
        resource="model:retrain",
        details={"model_version": metrics.get("model_version")},
        commit=True,
    )
    return {
        "ok": True,
        "model_version": metrics.get("model_version"),
        "training_runtime_sec": metrics.get("training_runtime_sec"),
        "one_step_holdout": metrics.get("one_step_holdout"),
    }
