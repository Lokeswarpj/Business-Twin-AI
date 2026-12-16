"""Consent-enforced recursive forecasting, uncertainty intervals, drift monitoring & AI-off ablation."""

from __future__ import annotations

import json
import os
import uuid

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ml.features import FEATURE_COLUMNS, build_single_step_row
from app.models import DailyCashSnapshot, DailySale, Expense, ForecastRecord, Merchant


@lru_cache(maxsize=2)
def load_trusted_model_bundle(artifact_path_str: str) -> dict | None:
    """Load locally trained joblib model bundle from trusted workspace path only."""
    settings = get_settings()
    resolved = Path(artifact_path_str).resolve()
    trusted_root = Path(settings.model_artifact_path).resolve().parent
    if not resolved.is_file() or resolved.parent != trusted_root:
        return None
    return joblib.load(resolved)


def clear_model_cache() -> None:
    load_trusted_model_bundle.cache_clear()


def load_evaluation_metrics() -> dict | None:
    settings = get_settings()
    p = Path(settings.model_metrics_path)
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def generate_merchant_forecast(
    db: Session,
    *,
    merchant: Merchant,
    owner_user_id: str,
    horizon_days: int = 30,
    ai_enabled: bool = True,
    use_cache: bool = True,
) -> dict[str, object]:
    """Produce recursive multi-step revenue, expense, and uncertainty forecast.

    - Checks valid cache matching merchant's current consent_version & ai_enabled.
    - When ai_enabled=False (ablation): removes ML predictions and returns explicit AI-off notice
      plus simple historical average baseline only (no personalized optimization/ML forecast).
    - When < 28 days of history: cold-start baseline with high-uncertainty warning (or abstain if < 7 days).
    """
    settings = get_settings()
    required_scopes = ["sales_forecast"]

    if use_cache:
        cached = db.scalar(
            select(ForecastRecord)
            .where(
                ForecastRecord.merchant_id == merchant.id,
                ForecastRecord.horizon_days == horizon_days,
                ForecastRecord.ai_enabled == (1 if ai_enabled else 0),
                ForecastRecord.consent_version == merchant.consent_version,
                ForecastRecord.invalidated_at.is_(None),
            )
            .order_by(ForecastRecord.created_at.desc())
            .limit(1)
        )
        if cached:
            payload = json.loads(cached.payload_json)
            payload["from_cache"] = True
            return payload

    snapshots = db.scalars(
        select(DailyCashSnapshot)
        .where(DailyCashSnapshot.merchant_id == merchant.id)
        .order_by(DailyCashSnapshot.snapshot_date.asc())
    ).all()

    n_obs = len(snapshots)
    if n_obs < 7:
        return {
            "merchant_id": merchant.id,
            "horizon_days": horizon_days,
            "ai_enabled": ai_enabled,
            "abstained": True,
            "abstain_reason": (
                f"Insufficient history ({n_obs} days observed; minimum 7 days required for baseline, "
                "28 days for ML lags). Log sales or import synthetic CSV first."
            ),
            "model_version": "abstained-insufficient-data",
            "days_observed": n_obs,
            "series": [],
            "from_cache": False,
        }

    as_of = date.fromisoformat(snapshots[-1].snapshot_date)
    hist_revs = [round(s.revenue_paise / 100.0, 2) for s in snapshots]
    hist_cogs_ratio = (
        sum(s.cogs_paise for s in snapshots[-30:]) / max(1, sum(s.revenue_paise for s in snapshots[-30:]))
    )
    hist_cogs_ratio = float(np.clip(hist_cogs_ratio, 0.35, 0.90))

    # Variable expense ratio (non-fixed operating expenses / revenue)
    var_exps = db.scalars(
        select(Expense).where(
            Expense.merchant_id == merchant.id,
            Expense.is_fixed == 0,
            Expense.is_capex == 0,
            Expense.expense_date >= (as_of - timedelta(days=30)).isoformat(),
        )
    ).all()
    recent_rev = sum(s.revenue_paise for s in snapshots[-30:])
    var_exp_ratio = (
        sum(e.amount_paise for e in var_exps) / max(1, recent_rev)
        if var_exps and recent_rev > 0
        else 0.035
    )
    var_exp_ratio = float(np.clip(var_exp_ratio, 0.01, 0.25))
    daily_fixed_inr = round((merchant.monthly_fixed_cost_paise / 100.0) / 30.0, 2)

    bundle = load_trusted_model_bundle(settings.model_artifact_path) if ai_enabled else None
    eval_metrics = load_evaluation_metrics()

    if not ai_enabled:
        mode = "ai_off_ablation"
        model_version = "ai-off-simple-baseline"
        ablation_note = (
            "AI-off ablation active: ML model predictions and personalized optimization are disabled. "
            "Showing simple 7-day average baseline only."
        )
        avg7 = float(np.mean(hist_revs[-7:]))
        spread = float(np.std(hist_revs[-14:], ddof=0)) if len(hist_revs) >= 14 else avg7 * 0.25
        series = []
        for step in range(1, horizon_days + 1):
            dt = as_of + timedelta(days=step)
            p50 = round(max(0.0, avg7), 2)
            p10 = round(max(0.0, avg7 - 1.28 * spread), 2)
            p90 = round(max(p50, avg7 + 1.28 * spread), 2)
            est_var_exp = round(p50 * var_exp_ratio + daily_fixed_inr, 2)
            series.append(
                {
                    "date": dt.isoformat(),
                    "p10_revenue_inr": p10,
                    "p50_revenue_inr": p50,
                    "p90_revenue_inr": p90,
                    "expected_cogs_inr": round(p50 * hist_cogs_ratio, 2),
                    "expected_expense_inr": est_var_exp,
                }
            )
    elif n_obs < 28 or bundle is None:
        mode = "sparse_cold_start_baseline" if n_obs < 28 else "model_missing_baseline"
        model_version = "seasonal-naive-fallback"
        ablation_note = (
            "Cold-start mode (<28 days history): using weekday/rolling baseline with wide uncertainty."
            if n_obs < 28
            else "Trained ML artifact not found; using seasonal-naive baseline."
        )
        hist_work = list(hist_revs)
        spread = float(np.std(hist_revs[-min(len(hist_revs), 28) :], ddof=0))
        series = []
        for step in range(1, horizon_days + 1):
            dt = as_of + timedelta(days=step)
            base_val = hist_work[-7] if len(hist_work) >= 7 else float(np.mean(hist_work))
            p50 = round(max(0.0, base_val), 2)
            p10 = round(max(0.0, p50 - 1.28 * max(spread, p50 * 0.2)), 2)
            p90 = round(max(p50, p50 + 1.28 * max(spread, p50 * 0.2)), 2)
            hist_work.append(p50)
            series.append(
                {
                    "date": dt.isoformat(),
                    "p10_revenue_inr": p10,
                    "p50_revenue_inr": p50,
                    "p90_revenue_inr": p90,
                    "expected_cogs_inr": round(p50 * hist_cogs_ratio, 2),
                    "expected_expense_inr": round(p50 * var_exp_ratio + daily_fixed_inr, 2),
                }
            )
    else:
        mode = "ml_hist_gbdt"
        model_version = str(bundle["model_version"])
        ablation_note = None
        point_model = bundle["point_model"]
        q10_model = bundle["q10_model"]
        q90_model = bundle["q90_model"]

        last_day_so = db.scalar(
            select(DailySale.stockout_units)
            .where(DailySale.merchant_id == merchant.id, DailySale.sale_date == as_of.isoformat())
            .limit(1)
        ) or 0

        hist_work = list(hist_revs)
        series = []
        rows_for_batch = []
        # Recursive prediction: each step feeds its own predicted p50 into subsequent lags
        for step in range(1, horizon_days + 1):
            dt = as_of + timedelta(days=step)
            feats = build_single_step_row(
                hist_work, dt, merchant.category, int(last_day_so) if step == 1 else 0
            )
            x_arr = np.array([[feats[col] for col in FEATURE_COLUMNS]], dtype=np.float64)
            p50 = max(0.0, float(point_model.predict(x_arr)[0]))
            p10 = max(0.0, float(q10_model.predict(x_arr)[0]))
            p90 = max(p50, float(q90_model.predict(x_arr)[0]))
            # Mild horizon widening to reflect multi-step compounding uncertainty
            horizon_scale = 1.0 + 0.003 * step
            p10 = round(max(0.0, p50 - (p50 - min(p10, p50)) * horizon_scale), 2)
            p90 = round(max(p50, p50 + (max(p90, p50) - p50) * horizon_scale), 2)
            p50 = round(p50, 2)

            hist_work.append(p50)
            series.append(
                {
                    "date": dt.isoformat(),
                    "p10_revenue_inr": p10,
                    "p50_revenue_inr": p50,
                    "p90_revenue_inr": p90,
                    "expected_cogs_inr": round(p50 * hist_cogs_ratio, 2),
                    "expected_expense_inr": round(p50 * var_exp_ratio + daily_fixed_inr, 2),
                }
            )
            rows_for_batch.append(p50)

    # Drift / recent actual-vs-baseline monitor on last 14 observed days
    recent_14 = snapshots[-14:]
    recent_wape = None
    drift_status = "normal"
    if len(recent_14) >= 14:
        r_vals = np.array([s.revenue_paise / 100.0 for s in recent_14])
        # Compare last 7 days against prior 7 days (same-weekday proxy) for drift alert
        err = np.abs(r_vals[7:] - r_vals[:7])
        denom = float(np.sum(np.abs(r_vals[7:])))
        recent_wape = round(float((np.sum(err) / denom) * 100.0), 2) if denom > 1e-9 else 0.0
        if recent_wape > 30.0:
            drift_status = "elevated_variance"

    payload: dict[str, object] = {
        "merchant_id": merchant.id,
        "as_of_date": as_of.isoformat(),
        "horizon_days": horizon_days,
        "ai_enabled": ai_enabled,
        "mode": mode,
        "abstained": False,
        "model_version": model_version,
        "days_observed": n_obs,
        "assumed_cogs_ratio": round(hist_cogs_ratio, 4),
        "assumed_var_expense_ratio": round(var_exp_ratio, 4),
        "daily_fixed_cost_inr": daily_fixed_inr,
        "uncertainty_level": "80% prediction interval (P10 to P90)",
        "holdout_summary": (
            eval_metrics.get("one_step_holdout") if eval_metrics else None
        ),
        "drift_monitor": {
            "recent_7d_vs_prior_7d_wape_pct": recent_wape,
            "status": drift_status,
        },
        "ablation_note": ablation_note,
        "conditional_disclaimer": (
            "Forecasts are conditional on historical patterns and stated assumptions; "
            "not guaranteed revenue or an official credit score."
        ),
        "summary": {
            "total_p50_revenue_inr": round(sum(r["p50_revenue_inr"] for r in series), 2),
            "total_p10_revenue_inr": round(sum(r["p10_revenue_inr"] for r in series), 2),
            "total_p90_revenue_inr": round(sum(r["p90_revenue_inr"] for r in series), 2),
            "total_expected_expense_inr": round(sum(r["expected_expense_inr"] for r in series), 2),
        },
        "series": series,
        "from_cache": False,
    }

    db.add(
        ForecastRecord(
            id=str(uuid.uuid4()),
            merchant_id=merchant.id,
            owner_user_id=owner_user_id,
            horizon_days=horizon_days,
            ai_enabled=1 if ai_enabled else 0,
            model_version=model_version,
            input_scopes_json=json.dumps(required_scopes),
            consent_version=merchant.consent_version,
            as_of_date=as_of.isoformat(),
            payload_json=json.dumps(payload),
            invalidated_at=None,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
    )
    db.commit()
    return payload
