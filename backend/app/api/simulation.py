"""Monte Carlo simulation, scenario comparison, optimization, stress tests & mock lending routes."""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.finance.optimizer import STRESS_PRESETS, compare_funding_options
from app.finance.simulation import generate_common_paths, simulate_scenario
from app.ml.forecast import generate_merchant_forecast, load_trusted_model_bundle
from app.models import (
    DailyCashSnapshot,
    LoanRepayment,
    Merchant,
    ScenarioRecord,
    User,
    UserSession,
)
from app.schemas import (
    PartnerHandoffConfirmRequest,
    PartnerHandoffPreviewRequest,
    SaveScenarioRequest,
    SimulationInput,
    StressTestRequest,
)
from app.services.audit import record_audit_event
from app.services.auth import get_current_session_and_user, require_csrf
from app.services.lending_provider import (
    MockLendingOfferProvider,
    confirm_partner_handoff,
    preview_partner_handoff,
)
from app.services.policy import check_access, start_job, verify_and_complete_job

router = APIRouter(tags=["simulation"])


def _load_merchant_sim_context(
    db: Session, *, merchant: Merchant, user: User, sim_input: SimulationInput
) -> dict[str, object]:
    latest = db.scalar(
        select(DailyCashSnapshot)
        .where(DailyCashSnapshot.merchant_id == merchant.id)
        .order_by(DailyCashSnapshot.snapshot_date.desc())
        .limit(1)
    )
    if latest is None:
        raise HTTPException(status_code=400, detail="Insufficient ledger snapshots for simulation.")

    forecast_payload = generate_merchant_forecast(
        db,
        merchant=merchant,
        owner_user_id=user.id,
        horizon_days=sim_input.horizon_days,
        ai_enabled=sim_input.ai_enabled,
        use_cache=True,
    )
    if forecast_payload.get("abstained"):
        raise HTTPException(status_code=400, detail=forecast_payload.get("abstain_reason"))

    as_of = date.fromisoformat(str(forecast_payload["as_of_date"]))
    repayments = db.scalars(
        select(LoanRepayment).where(
            LoanRepayment.merchant_id == merchant.id,
            LoanRepayment.status == "scheduled",
        )
    ).all()
    existing_repay = [
        (date.fromisoformat(r.due_date), r.principal_paise, r.interest_paise) for r in repayments
    ]

    bundle = None
    if sim_input.ai_enabled:
        from app.config import get_settings

        bundle = load_trusted_model_bundle(get_settings().model_artifact_path)

    val_residuals = bundle.get("val_rel_residuals") if bundle else None
    common_paths = generate_common_paths(
        n_paths=sim_input.n_paths,
        horizon_days=sim_input.horizon_days,
        seed=sim_input.seed,
        val_rel_residuals=val_residuals,
    )
    baseline_revs = [float(r["p50_revenue_inr"]) for r in forecast_payload["series"]]

    return {
        "as_of_date": as_of,
        "opening_cash_inr": round(latest.closing_cash_paise / 100.0, 2),
        "opening_inventory_inr": round(latest.inventory_value_paise / 100.0, 2),
        "opening_debt_inr": round(latest.outstanding_debt_paise / 100.0, 2),
        "default_reserve_inr": round(merchant.operating_reserve_paise / 100.0, 2),
        "daily_fixed_cost_inr": float(forecast_payload["daily_fixed_cost_inr"]),
        "cogs_ratio": float(forecast_payload["assumed_cogs_ratio"]),
        "var_expense_ratio": float(forecast_payload["assumed_var_expense_ratio"]),
        "baseline_daily_revenues_inr": baseline_revs,
        "existing_repayments": existing_repay,
        "common_paths": common_paths,
        "model_version": str(forecast_payload["model_version"]),
    }


@router.post("/api/merchants/{merchant_id}/simulate")
def run_simulation(
    merchant_id: str,
    payload: SimulationInput,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Run paired Monte Carlo simulation against no-action baseline."""
    _, user = session_and_user
    required = ["sales_forecast", "expense_analysis", "inventory_analysis", "debt_simulation"]
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=required,
        purpose="Run Monte Carlo business-twin what-if simulation",
        resource="simulation:run",
    )
    job = start_job(
        db,
        user=user,
        merchant_id=merchant_id,
        job_type="simulate",
        required_scopes=required,
        purpose="Run Monte Carlo simulation",
    )
    ctx = _load_merchant_sim_context(db, merchant=merchant, user=user, sim_input=payload)

    no_action_in = payload.model_copy(
        update={
            "stock_purchase_inr": 0.0,
            "capex_amount_inr": 0.0,
            "loan_amount_inr": 0.0,
            "own_cash_contribution_inr": 0.0,
            "demand_uplift_pct": 0.0,
            "extra_monthly_opex_inr": 0.0,
        }
    )
    baseline_res = simulate_scenario(sim_input=no_action_in, **ctx)
    proposal_res = simulate_scenario(
        sim_input=payload,
        baseline_expected_profit_inr=float(baseline_res["expected_profit_inr"]),
        **ctx,
    )
    verify_and_complete_job(db, job_id=job.id, user=user, result_ref=payload.purpose)
    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="simulation_executed",
        outcome="allowed",
        resource="simulation:run",
        details={"purpose": payload.purpose, "horizon_days": payload.horizon_days},
        commit=True,
    )
    return {
        "merchant_id": merchant.id,
        "inputs": payload.model_dump(),
        "baseline": baseline_res,
        "proposal": proposal_res,
    }


@router.post("/api/merchants/{merchant_id}/compare")
def compare_plans(
    merchant_id: str,
    payload: SimulationInput,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Compare No Action, Self-Funded, Smaller Loan, Requested Loan, and Optimized Plan."""
    _, user = session_and_user
    required = ["sales_forecast", "expense_analysis", "inventory_analysis", "debt_simulation"]
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=required,
        purpose="Compare zero-loan and loan funding alternatives",
        resource="simulation:compare",
    )
    if not payload.ai_enabled:
        return {
            "merchant_id": merchant.id,
            "ai_enabled": False,
            "abstained": True,
            "message": "AI-off ablation active: personalized multi-option optimization is disabled.",
        }
    ctx = _load_merchant_sim_context(db, merchant=merchant, user=user, sim_input=payload)
    comparison = compare_funding_options(requested=payload, **ctx)
    return {"merchant_id": merchant.id, "ai_enabled": True, "abstained": False, **comparison}


@router.post("/api/merchants/{merchant_id}/optimize")
def optimize_plan(
    merchant_id: str,
    payload: SimulationInput,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Alias for compare_funding_options emphasizing grid-search Pareto optimization."""
    return compare_plans(merchant_id=merchant_id, payload=payload, session_and_user=session_and_user, db=db)


@router.post("/api/merchants/{merchant_id}/stress-test")
def run_stress_test(
    merchant_id: str,
    payload: StressTestRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Evaluate adverse stress scenario vs unstressed baseline on common paths."""
    _, user = session_and_user
    required = ["sales_forecast", "expense_analysis", "inventory_analysis", "debt_simulation"]
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=required,
        purpose="Run adverse cash-flow stress test",
        resource="simulation:stress_test",
    )
    base_in = payload.base_inputs.model_copy(
        update={
            "demand_stress_pct": 0.0,
            "supplier_cost_stress_pct": 0.0,
            "closure_days": 0,
            "emergency_expense_inr": 0.0,
        }
    )
    if payload.preset == "custom":
        stressed_in = payload.base_inputs
        preset_label = "Custom Adverse Stress"
    else:
        cfg = STRESS_PRESETS[payload.preset]
        preset_label = str(cfg["label"])
        stressed_in = base_in.model_copy(
            update={
                "demand_stress_pct": float(cfg["demand_stress_pct"]),
                "supplier_cost_stress_pct": float(cfg["supplier_cost_stress_pct"]),
                "closure_days": int(cfg["closure_days"]),
                "emergency_expense_inr": float(cfg["emergency_expense_inr"]),
            }
        )

    ctx = _load_merchant_sim_context(db, merchant=merchant, user=user, sim_input=base_in)
    baseline_res = simulate_scenario(sim_input=base_in, **ctx)
    stressed_res = simulate_scenario(
        sim_input=stressed_in,
        baseline_expected_profit_inr=float(baseline_res["expected_profit_inr"]),
        **ctx,
    )
    # Also compute zero-loan resilient alternative under the same stress
    zero_loan_stress = stressed_in.model_copy(update={"loan_amount_inr": 0.0, "stock_purchase_inr": 0.0})
    zero_loan_res = simulate_scenario(
        sim_input=zero_loan_stress,
        baseline_expected_profit_inr=float(baseline_res["expected_profit_inr"]),
        **ctx,
    )
    return {
        "merchant_id": merchant.id,
        "preset": payload.preset,
        "preset_label": preset_label,
        "baseline": baseline_res,
        "stressed": stressed_res,
        "zero_new_loan_under_stress": zero_loan_res,
    }


@router.get("/api/merchants/{merchant_id}/scenarios")
def list_scenarios(
    merchant_id: str,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List saved valid scenarios matching merchant's current consent version."""
    _, user = session_and_user
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["debt_simulation"],
        purpose="List saved simulation scenarios",
        resource="scenarios:list",
    )
    rows = db.scalars(
        select(ScenarioRecord)
        .where(
            ScenarioRecord.merchant_id == merchant_id,
            ScenarioRecord.owner_user_id == user.id,
            ScenarioRecord.consent_version == merchant.consent_version,
            ScenarioRecord.invalidated_at.is_(None),
        )
        .order_by(ScenarioRecord.created_at.desc())
    ).all()
    return {
        "merchant_id": merchant_id,
        "scenarios": [
            {
                "id": r.id,
                "name": r.name,
                "purpose": r.purpose,
                "model_version": r.model_version,
                "inputs": json.loads(r.input_json),
                "result": json.loads(r.result_json),
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


@router.post("/api/merchants/{merchant_id}/scenarios", status_code=status.HTTP_201_CREATED)
def save_scenario(
    merchant_id: str,
    payload: SaveScenarioRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Run real simulation and persist named scenario tagged with consent lineage."""
    _, user = session_and_user
    required = ["sales_forecast", "expense_analysis", "inventory_analysis", "debt_simulation"]
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=required,
        purpose="Save named what-if scenario",
        resource="scenarios:save",
    )
    ctx = _load_merchant_sim_context(db, merchant=merchant, user=user, sim_input=payload.inputs)
    no_action_in = payload.inputs.model_copy(
        update={
            "stock_purchase_inr": 0.0,
            "capex_amount_inr": 0.0,
            "loan_amount_inr": 0.0,
            "own_cash_contribution_inr": 0.0,
            "demand_uplift_pct": 0.0,
            "extra_monthly_opex_inr": 0.0,
        }
    )
    base_res = simulate_scenario(sim_input=no_action_in, **ctx)
    prop_res = simulate_scenario(
        sim_input=payload.inputs,
        baseline_expected_profit_inr=float(base_res["expected_profit_inr"]),
        **ctx,
    )

    sc_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    rec = ScenarioRecord(
        id=sc_id,
        merchant_id=merchant.id,
        owner_user_id=user.id,
        name=payload.name.strip(),
        purpose=payload.inputs.purpose,
        input_json=json.dumps(payload.inputs.model_dump()),
        result_json=json.dumps({"baseline": base_res, "proposal": prop_res}),
        input_scopes_json=json.dumps(required),
        consent_version=merchant.consent_version,
        model_version=str(prop_res["model_version"]),
        invalidated_at=None,
        created_at=now_iso,
    )
    db.add(rec)
    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="scenario_saved",
        outcome="allowed",
        resource="scenarios:save",
        details={"scenario_id": sc_id, "purpose": payload.inputs.purpose},
    )
    db.commit()
    return {
        "scenario": {
            "id": sc_id,
            "name": rec.name,
            "purpose": rec.purpose,
            "model_version": rec.model_version,
            "inputs": payload.inputs.model_dump(),
            "result": {"baseline": base_res, "proposal": prop_res},
            "created_at": now_iso,
        }
    }


@router.get("/api/merchants/{merchant_id}/mock-offers")
def get_mock_lending_offers(
    merchant_id: str,
    amount_inr: float = Query(default=50000.0, ge=1000.0, le=5_000_000.0),
    tenure_months: int = Query(default=6, ge=1, le=36),
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return illustrative zero-network mock KFS summaries from fictional NBFCs."""
    _, user = session_and_user
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["debt_simulation"],
        purpose="View illustrative mock lending terms and KFS summary",
        resource="mock_offers:read",
    )
    provider = MockLendingOfferProvider()
    as_of = date.fromisoformat(merchant.last_synced_date or "2026-12-15")
    offers = provider.list_illustrative_offers(
        requested_amount_inr=amount_inr,
        tenure_months=tenure_months,
        disbursed_date=as_of,
    )
    return {
        "merchant_id": merchant.id,
        "external_network_calls": 0,
        "offers": offers,
    }


@router.post("/api/merchants/{merchant_id}/partner-handoff/preview")
def partner_handoff_preview_route(
    merchant_id: str,
    payload: PartnerHandoffPreviewRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Preview exact minimal fields for one simulated lender handoff."""
    _, user = session_and_user
    try:
        return preview_partner_handoff(
            db,
            user=user,
            merchant_id=merchant_id,
            lender_id=payload.lender_id,
            purpose=payload.purpose,
            requested_amount_inr=payload.requested_amount_inr,
            tenure_months=payload.tenure_months,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/merchants/{merchant_id}/partner-handoff/confirm")
def partner_handoff_confirm_route(
    merchant_id: str,
    payload: PartnerHandoffConfirmRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Write local synthetic partner handoff receipt only (requires separate partner_share consent)."""
    _, user = session_and_user
    if not payload.confirm_explicit_share:
        raise HTTPException(status_code=400, detail="Explicit confirmation checkbox is required.")
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["debt_simulation", "partner_share"],
        purpose="Confirm simulated one-time partner handoff receipt",
        resource="partner_handoff:confirm",
    )
    try:
        return confirm_partner_handoff(
            db,
            user=user,
            merchant=merchant,
            lender_id=payload.lender_id,
            purpose=payload.purpose,
            requested_amount_inr=payload.requested_amount_inr,
            tenure_months=payload.tenure_months,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
