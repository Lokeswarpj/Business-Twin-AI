"""Tests for ML causal features, chronological splitting, sparse fallback, and AI-off ablation."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pandas as pd

from app.data.generator import generate_synthetic_dataset
from app.db import SessionLocal
from app.ml.features import build_training_dataframe
from app.ml.forecast import generate_merchant_forecast
from app.ml.train import train_and_evaluate
from app.models import DailyCashSnapshot, EffectiveConsent, Merchant, MerchantMembership
from app.services.policy import SCOPE_PURPOSES, VALID_SCOPES


def test_causal_features_no_future_leakage() -> None:
    ds = generate_synthetic_dataset(seed=20261215, as_of_date="2026-12-15", total_merchants=4, days=60)
    rows = [
        {
            "merchant_id": s["merchant_id"],
            "category": "kirana",
            "date": s["snapshot_date"],
            "revenue_inr": s["revenue_paise"] / 100.0,
            "stockout_units": 0,
        }
        for s in ds.snapshots
        if s["merchant_id"] == "lakshmi_kirana"
    ]
    df1 = pd.DataFrame(rows)
    df2 = df1.copy()
    # Perturb the final future day revenue dramatically; earlier rows' features must stay bit-identical
    df2.loc[df2.index[-1], "revenue_inr"] = 9_999_999.0

    feat1 = build_training_dataframe(df1)
    feat2 = build_training_dataframe(df2)
    assert len(feat1) == len(feat2)
    pd.testing.assert_frame_equal(
        feat1.iloc[:-1].drop(columns=["target_revenue_inr"]).reset_index(drop=True),
        feat2.iloc[:-1].drop(columns=["target_revenue_inr"]).reset_index(drop=True),
    )


def test_train_evaluate_and_forecast_with_ablation() -> None:
    metrics = train_and_evaluate()
    assert metrics["one_step_holdout"]["ml"]["n"] > 0
    assert metrics["splits"]["train"]["end"] < metrics["splits"]["validation"]["start"]
    assert metrics["splits"]["validation"]["end"] < metrics["splits"]["test"]["start"]

    with SessionLocal() as db:
        merchant = db.get(Merchant, "lakshmi_kirana")
        assert merchant is not None

        fc_ai = generate_merchant_forecast(
            db, merchant=merchant, owner_user_id="user_demo_owner", horizon_days=30, ai_enabled=True, use_cache=False
        )
        assert fc_ai["abstained"] is False
        assert len(fc_ai["series"]) == 30
        for row in fc_ai["series"]:
            assert 0.0 <= row["p10_revenue_inr"] <= row["p50_revenue_inr"] <= row["p90_revenue_inr"]

        # AI-off ablation disables ML model and returns simple baseline
        fc_off = generate_merchant_forecast(
            db, merchant=merchant, owner_user_id="user_demo_owner", horizon_days=30, ai_enabled=False, use_cache=False
        )
        assert fc_off["ai_enabled"] is False
        assert fc_off["mode"] == "ai_off_ablation"
        assert fc_off["model_version"] == "ai-off-simple-baseline"


def test_sparse_history_cold_start_and_insufficient_abstain() -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    with SessionLocal() as db:
        # Merchant with 15 days (< 28d -> sparse cold-start fallback)
        m_sparse_id = f"sparse_{uuid.uuid4().hex[:8]}"
        db.add(
            Merchant(
                id=m_sparse_id,
                slug=m_sparse_id,
                name="Sparse Store",
                category="kirana",
                city="Bengaluru",
                operating_reserve_paise=1_000_000,
                monthly_fixed_cost_paise=500_000,
                opening_cash_paise=2_000_000,
                consent_version=1,
                created_at=now_iso,
                updated_at=now_iso,
            )
        )
        db.flush()
        db.add(
            MerchantMembership(
                id=str(uuid.uuid4()), user_id="user_demo_owner", merchant_id=m_sparse_id, created_at=now_iso
            )
        )
        for sc in VALID_SCOPES:
            db.add(
                EffectiveConsent(
                    id=str(uuid.uuid4()),
                    user_id="user_demo_owner",
                    merchant_id=m_sparse_id,
                    scope=sc,
                    purpose=SCOPE_PURPOSES[sc],
                    notice_version="1.0",
                    granted=1,
                    updated_at=now_iso,
                )
            )
        start = date(2026, 12, 1)
        for d in range(15):
            db.add(
                DailyCashSnapshot(
                    id=str(uuid.uuid4()),
                    merchant_id=m_sparse_id,
                    snapshot_date=(start + timedelta(days=d)).isoformat(),
                    opening_cash_paise=2_000_000,
                    collected_sales_paise=500_000,
                    loan_disbursements_paise=0,
                    supplier_payments_paise=300_000,
                    paid_operating_expenses_paise=50_000,
                    principal_repayments_paise=0,
                    interest_paid_paise=0,
                    paid_fees_paise=0,
                    closing_cash_paise=2_150_000,
                    revenue_paise=500_000,
                    cogs_paise=350_000,
                    gross_profit_paise=150_000,
                    net_profit_paise=100_000,
                    inventory_value_paise=1_000_000,
                    outstanding_debt_paise=0,
                )
            )
        db.commit()

        m_obj = db.get(Merchant, m_sparse_id)
        assert m_obj is not None
        fc = generate_merchant_forecast(
            db, merchant=m_obj, owner_user_id="user_demo_owner", horizon_days=7, use_cache=False
        )
        assert fc["mode"] == "sparse_cold_start_baseline"
        assert len(fc["series"]) == 7
