"""Merchant management, read-only pre-consent sample preview, Dashboard, Twin, and Demo Reset."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.data.seed import seed_database
from app.db import get_db
from app.models import (
    DailyCashSnapshot,
    DailySale,
    EffectiveConsent,
    Expense,
    Loan,
    LoanRepayment,
    Merchant,
    MerchantMembership,
    Product,
    User,
    UserSession,
)
from app.schemas import DemoResetRequest, MerchantCreateRequest
from app.services.audit import record_audit_event
from app.services.auth import get_current_session_and_user, require_csrf
from app.services.crypto import encrypt_payload
from app.services.policy import (
    SCOPE_PURPOSES,
    VALID_SCOPES,
    check_access,
    get_effective_consent_map,
    is_scope_granted,
    require_merchant_membership,
)

router = APIRouter(tags=["merchants"])


def _paise_to_inr(paise: int) -> float:
    return round(paise / 100.0, 2)


@router.get("/api/merchants")
def list_my_merchants(
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List merchants belonging to the authenticated user."""
    _, user = session_and_user
    rows = db.scalars(
        select(Merchant)
        .join(MerchantMembership, MerchantMembership.merchant_id == Merchant.id)
        .where(MerchantMembership.user_id == user.id, Merchant.is_deleted == 0)
        .order_by(Merchant.is_seeded_demo.desc(), Merchant.name.asc())
    ).all()
    items = []
    for m in rows:
        eff_map = get_effective_consent_map(db, user.id, m.id)
        now = datetime.now(timezone.utc)
        active_scopes = [sc for sc, row in eff_map.items() if is_scope_granted(row, now)]
        items.append(
            {
                "id": m.id,
                "slug": m.slug,
                "name": m.name,
                "category": m.category,
                "city": m.city,
                "currency": m.currency,
                "timezone": m.timezone,
                "operating_reserve_inr": _paise_to_inr(m.operating_reserve_paise),
                "monthly_fixed_cost_inr": _paise_to_inr(m.monthly_fixed_cost_paise),
                "last_synced_date": m.last_synced_date,
                "is_seeded_demo": bool(m.is_seeded_demo),
                "active_scopes": active_scopes,
            }
        )
    return {"merchants": items}


@router.post("/api/merchants", status_code=status.HTTP_201_CREATED)
def create_merchant_profile(
    payload: MerchantCreateRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Create a new synthetic merchant profile with ALL optional consent scopes OFF."""
    _, user = session_and_user
    now_iso = datetime.now(timezone.utc).isoformat()
    settings = get_settings()
    m_id = f"custom_{uuid.uuid4().hex[:10]}"
    slug_base = "".join(ch if ch.isalnum() else "-" for ch in payload.name.lower()).strip("-")
    slug = f"{slug_base or 'merchant'}-{m_id[-6:]}"

    enc_notes = encrypt_payload(
        f"User-created synthetic profile in {payload.city}.",
        aad_context=f"{m_id}:merchants:notes",
    )
    opening_cash_p = int(round(payload.opening_cash_inr * 100))
    merchant = Merchant(
        id=m_id,
        slug=slug,
        name=payload.name.strip(),
        category=payload.category,
        city=payload.city.strip(),
        currency="INR",
        timezone="Asia/Kolkata",
        operating_reserve_paise=int(round(payload.operating_reserve_inr * 100)),
        monthly_fixed_cost_paise=int(round(payload.monthly_fixed_cost_inr * 100)),
        opening_cash_paise=opening_cash_p,
        consent_version=1,
        is_seeded_demo=0,
        is_deleted=0,
        last_synced_date=settings.demo_as_of_date,
        encrypted_notes=enc_notes,
        created_at=now_iso,
        updated_at=now_iso,
    )
    db.add(merchant)
    db.flush()
    db.add(
        MerchantMembership(
            id=str(uuid.uuid4()),
            user_id=user.id,
            merchant_id=m_id,
            role="owner",
            created_at=now_iso,
        )
    )
    # Section 0A.C: All optional scopes start OFF for newly created profiles
    for scope in VALID_SCOPES:
        db.add(
            EffectiveConsent(
                id=str(uuid.uuid4()),
                user_id=user.id,
                merchant_id=m_id,
                scope=scope,
                purpose=SCOPE_PURPOSES[scope],
                notice_version="1.0",
                granted=0,
                recipient=None,
                expires_at=None,
                consent_version=1,
                updated_at=now_iso,
            )
        )

    # Seed initial opening cash snapshot so twin starts with valid cash state (0 sales history -> sparse cold start)
    db.add(
        DailyCashSnapshot(
            id=str(uuid.uuid4()),
            merchant_id=m_id,
            snapshot_date=settings.demo_as_of_date,
            opening_cash_paise=opening_cash_p,
            collected_sales_paise=0,
            loan_disbursements_paise=0,
            supplier_payments_paise=0,
            paid_operating_expenses_paise=0,
            principal_repayments_paise=0,
            interest_paid_paise=0,
            paid_fees_paise=0,
            closing_cash_paise=opening_cash_p,
            revenue_paise=0,
            cogs_paise=0,
            gross_profit_paise=0,
            net_profit_paise=0,
            inventory_value_paise=0,
            outstanding_debt_paise=0,
            provenance="manual",
        )
    )
    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=m_id,
        event_type="merchant_profile_created",
        outcome="allowed",
        resource="merchants:create",
        details={"category": payload.category, "all_scopes_start_off": True},
    )
    db.commit()
    return {
        "merchant": {
            "id": merchant.id,
            "slug": merchant.slug,
            "name": merchant.name,
            "category": merchant.category,
            "city": merchant.city,
            "operating_reserve_inr": _paise_to_inr(merchant.operating_reserve_paise),
            "monthly_fixed_cost_inr": _paise_to_inr(merchant.monthly_fixed_cost_paise),
            "opening_cash_inr": _paise_to_inr(merchant.opening_cash_paise),
            "active_scopes": [],
        }
    }


@router.get("/api/merchants/{merchant_id}/sample-preview")
def get_pre_consent_sample_preview(
    merchant_id: str,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Read-only generic onboarding preview before personalized consent is granted."""
    _, user = session_and_user
    merchant = require_merchant_membership(db, user, merchant_id, "merchant:sample-preview")
    eff_map = get_effective_consent_map(db, user.id, merchant_id)
    now = datetime.now(timezone.utc)
    return {
        "merchant_id": merchant.id,
        "name": merchant.name,
        "category": merchant.category,
        "city": merchant.city,
        "mode": "read_only_sample_preview",
        "notice": (
            "No personalized sales/expense/inventory records are accessed until you grant "
            "explicit consent in Privacy Centre."
        ),
        "consent_status": {
            sc: is_scope_granted(eff_map.get(sc), now) for sc in VALID_SCOPES
        },
        "example_capabilities": [
            "30/60/90-day demand & cash-flow forecasting (requires sales_forecast)",
            "Expense & cash-bridge tracking (requires expense_analysis)",
            "SKU stockout & reorder estimation (requires inventory_analysis)",
            "Monte Carlo credit & zero-loan optimizer (requires debt_simulation + sales_forecast)",
        ],
    }


@router.get("/api/merchants/{merchant_id}/dashboard")
def get_merchant_dashboard(
    merchant_id: str,
    days: int = Query(default=30, ge=7, le=120),
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return consent-scoped dashboard KPIs, actual series, upcoming repayments, and rule-based health."""
    _, user = session_and_user
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["sales_forecast"],
        purpose="View merchant dashboard KPIs and recent sales trajectory",
        resource="dashboard:read",
    )

    eff_map = get_effective_consent_map(db, user.id, merchant_id)
    now = datetime.now(timezone.utc)
    has_expense = is_scope_granted(eff_map.get("expense_analysis"), now)
    has_inventory = is_scope_granted(eff_map.get("inventory_analysis"), now)
    has_debt = is_scope_granted(eff_map.get("debt_simulation"), now)

    snapshots = db.scalars(
        select(DailyCashSnapshot)
        .where(DailyCashSnapshot.merchant_id == merchant_id)
        .order_by(DailyCashSnapshot.snapshot_date.desc())
        .limit(days)
    ).all()
    snapshots = list(reversed(snapshots))

    if not snapshots:
        return {
            "merchant_id": merchant.id,
            "name": merchant.name,
            "category": merchant.category,
            "data_completeness": {"days_observed": 0, "status": "insufficient_data"},
            "abstained": True,
            "abstain_reason": "No historical transactions found. Import CSV or log manual entries.",
        }

    latest = snapshots[-1]
    rev_window = sum(s.revenue_paise for s in snapshots)
    cogs_window = sum(s.cogs_paise for s in snapshots)
    opex_window = sum(s.paid_operating_expenses_paise for s in snapshots) if has_expense else None
    net_profit_window = sum(s.net_profit_paise for s in snapshots) if has_expense else None

    total_days_observed = db.scalar(
        select(func.count(DailyCashSnapshot.id)).where(DailyCashSnapshot.merchant_id == merchant_id)
    ) or 0

    next_repayment = None
    if has_debt:
        rp = db.scalar(
            select(LoanRepayment)
            .where(LoanRepayment.merchant_id == merchant_id, LoanRepayment.status == "scheduled")
            .order_by(LoanRepayment.due_date.asc())
            .limit(1)
        )
        if rp:
            next_repayment = {
                "due_date": rp.due_date,
                "emi_inr": _paise_to_inr(rp.emi_paise),
                "principal_inr": _paise_to_inr(rp.principal_paise),
                "interest_inr": _paise_to_inr(rp.interest_paise),
            }

    # Transparent rule-based business health indicators (NOT a credit score)
    reserve_ratio = (
        round(latest.closing_cash_paise / merchant.operating_reserve_paise, 2)
        if merchant.operating_reserve_paise > 0
        else 1.0
    )
    reserve_alert = latest.closing_cash_paise < merchant.operating_reserve_paise
    health_indicators = [
        {
            "label": "Cash Buffer vs Reserve",
            "value": f"{reserve_ratio:.2f}x",
            "status": "healthy" if reserve_ratio >= 1.2 else ("watch" if reserve_ratio >= 1.0 else "alert"),
            "rule": "Closing cash divided by configured operating reserve",
        },
        {
            "label": "History Coverage",
            "value": f"{total_days_observed} days",
            "status": "healthy" if total_days_observed >= 90 else ("watch" if total_days_observed >= 28 else "sparse"),
            "rule": ">=90 days preferred for seasonal ML forecasting; <28 days uses baseline",
        },
    ]
    if has_expense and net_profit_window is not None:
        margin_pct = round((net_profit_window / rev_window) * 100.0, 1) if rev_window > 0 else 0.0
        health_indicators.append(
            {
                "label": f"{len(snapshots)}d Operating Margin",
                "value": f"{margin_pct:.1f}%",
                "status": "healthy" if margin_pct >= 8.0 else ("watch" if margin_pct >= 0 else "alert"),
                "rule": "Net profit before tax divided by realized revenue (not a credit score)",
            }
        )

    channel_rows = db.execute(
        select(DailySale.channel, func.sum(DailySale.revenue_paise))
        .where(
            DailySale.merchant_id == merchant_id,
            DailySale.sale_date >= snapshots[0].snapshot_date,
        )
        .group_by(DailySale.channel)
    ).all()

    return {
        "merchant_id": merchant.id,
        "name": merchant.name,
        "category": merchant.category,
        "city": merchant.city,
        "as_of_date": latest.snapshot_date,
        "last_synced_date": merchant.last_synced_date,
        "kpis": {
            "window_days": len(snapshots),
            "revenue_inr": _paise_to_inr(rev_window),
            "cogs_inr": _paise_to_inr(cogs_window),
            "expenses_inr": _paise_to_inr(opex_window) if opex_window is not None else None,
            "net_profit_inr": _paise_to_inr(net_profit_window) if net_profit_window is not None else None,
            "closing_cash_inr": _paise_to_inr(latest.closing_cash_paise),
            "operating_reserve_inr": _paise_to_inr(merchant.operating_reserve_paise),
            "inventory_value_inr": _paise_to_inr(latest.inventory_value_paise) if has_inventory else None,
            "outstanding_debt_inr": _paise_to_inr(latest.outstanding_debt_paise) if has_debt else None,
            "reserve_alert": reserve_alert,
        },
        "missing_optional_scopes": [
            sc
            for sc, granted in [
                ("expense_analysis", has_expense),
                ("inventory_analysis", has_inventory),
                ("debt_simulation", has_debt),
            ]
            if not granted
        ],
        "next_repayment": next_repayment,
        "health_disclaimer": "Rule-based operational health indicators only — not a credit score or loan approval.",
        "health_indicators": health_indicators,
        "channel_mix": [
            {"channel": ch, "revenue_inr": _paise_to_inr(int(val or 0))}
            for ch, val in channel_rows
        ],
        "data_completeness": {
            "days_observed": total_days_observed,
            "status": "complete" if total_days_observed >= 90 else ("partial" if total_days_observed >= 28 else "sparse"),
            "partial_qr_disclaimer": "Partial QR/UPI receipts do not represent full cash sales or profit unless cash & stock are recorded.",
        },
        "series": [
            {
                "date": s.snapshot_date,
                "revenue_inr": _paise_to_inr(s.revenue_paise),
                "expenses_inr": _paise_to_inr(s.paid_operating_expenses_paise) if has_expense else None,
                "closing_cash_inr": _paise_to_inr(s.closing_cash_paise),
                "net_profit_inr": _paise_to_inr(s.net_profit_paise) if has_expense else None,
            }
            for s in snapshots
        ],
    }


@router.get("/api/merchants/{merchant_id}/twin")
def get_digital_twin(
    merchant_id: str,
    window_days: int = Query(default=30, ge=7, le=90),
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return full accounting digital twin state, cash bridge, channel coverage, and debt summary."""
    _, user = session_and_user
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["sales_forecast", "expense_analysis"],
        purpose="Inspect financial digital twin cash bridge and historical ledger state",
        resource="twin:read",
    )

    snapshots = db.scalars(
        select(DailyCashSnapshot)
        .where(DailyCashSnapshot.merchant_id == merchant_id)
        .order_by(DailyCashSnapshot.snapshot_date.desc())
        .limit(window_days)
    ).all()
    snapshots = list(reversed(snapshots))
    if not snapshots:
        raise HTTPException(status_code=404, detail="No cash snapshots available.")

    first = snapshots[0]
    latest = snapshots[-1]

    cash_bridge = {
        "period_start": first.snapshot_date,
        "period_end": latest.snapshot_date,
        "opening_cash_inr": _paise_to_inr(first.opening_cash_paise),
        "collected_sales_inr": _paise_to_inr(sum(s.collected_sales_paise for s in snapshots)),
        "loan_disbursements_inr": _paise_to_inr(sum(s.loan_disbursements_paise for s in snapshots)),
        "supplier_payments_inr": _paise_to_inr(sum(s.supplier_payments_paise for s in snapshots)),
        "operating_expenses_inr": _paise_to_inr(sum(s.paid_operating_expenses_paise for s in snapshots)),
        "principal_repayments_inr": _paise_to_inr(sum(s.principal_repayments_paise for s in snapshots)),
        "interest_paid_inr": _paise_to_inr(sum(s.interest_paid_paise for s in snapshots)),
        "paid_fees_inr": _paise_to_inr(sum(s.paid_fees_paise for s in snapshots)),
        "closing_cash_inr": _paise_to_inr(latest.closing_cash_paise),
    }

    expense_breakdown = db.execute(
        select(Expense.category, func.sum(Expense.amount_paise))
        .where(
            Expense.merchant_id == merchant_id,
            Expense.expense_date >= first.snapshot_date,
        )
        .group_by(Expense.category)
    ).all()

    channel_coverage = db.execute(
        select(
            DailySale.channel,
            func.count(DailySale.id),
            func.sum(DailySale.units_sold),
            func.sum(DailySale.revenue_paise),
        )
        .where(
            DailySale.merchant_id == merchant_id,
            DailySale.sale_date >= first.snapshot_date,
        )
        .group_by(DailySale.channel)
    ).all()

    sku_count = db.scalar(select(func.count(Product.id)).where(Product.merchant_id == merchant_id)) or 0
    active_loans = db.scalars(
        select(Loan).where(Loan.merchant_id == merchant_id, Loan.status == "active")
    ).all()

    return {
        "merchant": {
            "id": merchant.id,
            "name": merchant.name,
            "category": merchant.category,
            "city": merchant.city,
            "operating_reserve_inr": _paise_to_inr(merchant.operating_reserve_paise),
            "monthly_fixed_cost_inr": _paise_to_inr(merchant.monthly_fixed_cost_paise),
            "last_synced_date": merchant.last_synced_date,
        },
        "current_state": {
            "as_of_date": latest.snapshot_date,
            "closing_cash_inr": _paise_to_inr(latest.closing_cash_paise),
            "inventory_value_inr": _paise_to_inr(latest.inventory_value_paise),
            "outstanding_debt_inr": _paise_to_inr(latest.outstanding_debt_paise),
            "sku_count": sku_count,
            "active_loans": [
                {
                    "id": ln.id,
                    "lender_name": ln.lender_name,
                    "principal_inr": _paise_to_inr(ln.principal_paise),
                    "annual_rate_pct": round(ln.annual_rate_bps / 100.0, 2),
                    "tenure_months": ln.tenure_months,
                    "disbursed_date": ln.disbursed_date,
                }
                for ln in active_loans
            ],
        },
        "cash_bridge": cash_bridge,
        "expense_breakdown": [
            {"category": cat, "amount_inr": _paise_to_inr(int(val or 0))}
            for cat, val in expense_breakdown
        ],
        "channel_coverage": [
            {
                "channel": ch,
                "records": int(cnt or 0),
                "units": int(u or 0),
                "revenue_inr": _paise_to_inr(int(rev or 0)),
            }
            for ch, cnt, u, rev in channel_coverage
        ],
        "accounting_notes": [
            "Revenue = realized units sold x selling price; stockout demand is excluded.",
            "Unsold inventory stays an asset at weighted-average cost until sold.",
            "Loan principal affects cash and debt balances, not revenue or operating profit.",
            "Partial UPI/QR payment feeds alone cannot infer cash sales or full profit.",
        ],
        "daily_series": [
            {
                "date": s.snapshot_date,
                "revenue_inr": _paise_to_inr(s.revenue_paise),
                "cogs_inr": _paise_to_inr(s.cogs_paise),
                "expenses_inr": _paise_to_inr(s.paid_operating_expenses_paise),
                "net_profit_inr": _paise_to_inr(s.net_profit_paise),
                "closing_cash_inr": _paise_to_inr(s.closing_cash_paise),
            }
            for s in snapshots
        ],
    }


@router.post("/api/demo/reset")
def reset_demo_workspace(
    payload: DemoResetRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Safely reset seeded demo records after explicit confirmation (dev mode only)."""
    settings = get_settings()
    if not settings.allow_demo_mode:
        raise HTTPException(status_code=403, detail="Demo reset disabled outside local demo mode.")
    if payload.confirmation_phrase.strip() != "RESET DEMO":
        raise HTTPException(status_code=400, detail="Confirmation phrase must be 'RESET DEMO'.")
    _, user = session_and_user
    record_audit_event(
        db,
        actor_user_id=user.id,
        event_type="demo_workspace_reset",
        outcome="allowed",
        resource="demo:reset",
        commit=True,
    )
    stats = seed_database(reset=True)
    return {"ok": True, "reset_stats": stats}
