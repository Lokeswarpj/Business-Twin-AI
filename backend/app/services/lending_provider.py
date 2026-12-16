"""Mock payment data and lending partner provider interfaces (zero outbound network calls)."""

from __future__ import annotations

import json
import uuid
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.finance.loans import build_amortization_schedule
from app.models import ConsentEvent, Merchant, MockHandoff, User
from app.services.audit import record_audit_event
from app.services.crypto import encrypt_payload
from app.services.policy import check_access, get_effective_consent_map, is_scope_granted


class PaymentDataProvider(ABC):
    """Abstract interface for future authorized payment/QR telemetry integration."""

    @abstractmethod
    def get_channel_summary(self, merchant_id: str) -> dict[str, object]:
        raise NotImplementedError


class SyntheticPaymentDataProvider(PaymentDataProvider):
    """Local synthetic adapter — never connects to external Paytm or bank APIs."""

    def get_channel_summary(self, merchant_id: str) -> dict[str, object]:
        return {
            "merchant_id": merchant_id,
            "source": "synthetic_local_ledger",
            "live_integration": False,
        }


class LendingOfferProvider(ABC):
    """Abstract interface for regulated lender offer estimation & handoff."""

    @abstractmethod
    def list_illustrative_offers(
        self, *, requested_amount_inr: float, tenure_months: int, disbursed_date: date
    ) -> list[dict[str, object]]:
        raise NotImplementedError


class MockLendingOfferProvider(LendingOfferProvider):
    """Zero-network simulated lending catalog using fictional NBFC names only."""

    FICTIONAL_LENDERS = [
        {
            "lender_id": "sahyadri_nbfc_sim",
            "lender_name": "Sahyadri Microfin NBFC (Simulated)",
            "annual_rate_bps": 1600,
            "origination_fee_pct": 1.5,
            "cooling_off_days": 3,
            "grievance_officer": "Nodal Officer (Simulated Demo Desk)",
        },
        {
            "lender_id": "narmada_capital_sim",
            "lender_name": "Narmada Merchant Capital (Simulated)",
            "annual_rate_bps": 1850,
            "origination_fee_pct": 1.0,
            "cooling_off_days": 3,
            "grievance_officer": "Nodal Officer (Simulated Demo Desk)",
        },
        {
            "lender_id": "cauvery_fin_sim",
            "lender_name": "Cauvery Working Capital Ltd (Simulated)",
            "annual_rate_bps": 1450,
            "origination_fee_pct": 2.0,
            "cooling_off_days": 5,
            "grievance_officer": "Nodal Officer (Simulated Demo Desk)",
        },
    ]

    def list_illustrative_offers(
        self, *, requested_amount_inr: float, tenure_months: int, disbursed_date: date
    ) -> list[dict[str, object]]:
        """Generate unbiased, fee-disclosed illustrative terms with zero external calls."""
        principal_paise = int(round(requested_amount_inr * 100))
        offers = []
        for lender in self.FICTIONAL_LENDERS:
            fee_paise = int(round(principal_paise * (lender["origination_fee_pct"] / 100.0)))
            sched = build_amortization_schedule(
                principal_paise=principal_paise,
                annual_rate_bps=lender["annual_rate_bps"],
                tenure_months=tenure_months,
                origination_fee_paise=fee_paise,
                disbursed_date=disbursed_date,
            )
            offers.append(
                {
                    "lender_id": lender["lender_id"],
                    "lender_name": lender["lender_name"],
                    "is_simulated_fictional": True,
                    "not_a_lender_offer_disclaimer": (
                        "Illustrative mock KFS summary only — NOT a lender-issued KFS, underwriting decision, or approved loan offer."
                    ),
                    "principal_inr": round(principal_paise / 100.0, 2),
                    "tenure_months": tenure_months,
                    "interest_basis": "Reducing balance monthly EMI",
                    "nominal_annual_rate_pct": sched.nominal_annual_rate_pct,
                    "origination_fee_pct": lender["origination_fee_pct"],
                    "origination_fee_inr": round(sched.total_fees_paise / 100.0, 2),
                    "net_disbursed_inr": round(sched.net_disbursed_paise / 100.0, 2),
                    "monthly_emi_inr": round(sched.monthly_emi_paise / 100.0, 2),
                    "total_interest_inr": round(sched.total_interest_paise / 100.0, 2),
                    "total_repayment_inr": round(sched.total_repayment_paise / 100.0, 2),
                    "illustrative_annual_apr_pct": sched.effective_annual_apr_pct,
                    "cooling_off_days": lender["cooling_off_days"],
                    "grievance_officer": lender["grievance_officer"],
                    "ranking_note": "Sorted strictly by lowest illustrative effective APR (zero commission bias).",
                    "schedule": [
                        {
                            "installment_no": r.installment_no,
                            "due_date": r.due_date.isoformat(),
                            "emi_inr": round(r.emi_paise / 100.0, 2),
                            "principal_inr": round(r.principal_paise / 100.0, 2),
                            "interest_inr": round(r.interest_paise / 100.0, 2),
                            "closing_balance_inr": round(r.closing_balance_paise / 100.0, 2),
                        }
                        for r in sched.rows
                    ],
                }
            )
        offers.sort(key=lambda o: o["illustrative_annual_apr_pct"])
        return offers

    def get_lender_by_id(self, lender_id: str) -> dict | None:
        return next((item for item in self.FICTIONAL_LENDERS if item["lender_id"] == lender_id), None)


def preview_partner_handoff(
    db: Session,
    *,
    user: User,
    merchant_id: str,
    lender_id: str,
    purpose: str,
    requested_amount_inr: float,
    tenure_months: int,
) -> dict[str, object]:
    """Preview exact minimal fields for one simulated partner handoff (does not transmit)."""
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["debt_simulation"],
        purpose="Preview minimal partner handoff summary",
        resource="partner_handoff:preview",
    )
    provider = MockLendingOfferProvider()
    lender = provider.get_lender_by_id(lender_id)
    if lender is None:
        raise ValueError(f"Unknown simulated lender: {lender_id}")

    eff_map = get_effective_consent_map(db, user.id, merchant_id)
    partner_consent = eff_map.get("partner_share")
    has_partner_consent = is_scope_granted(partner_consent)
    recipient_matches = (
        has_partner_consent
        and partner_consent is not None
        and partner_consent.recipient == lender["lender_name"]
    )

    minimal_payload = {
        "merchant_display_name": merchant.name,
        "business_category": merchant.category,
        "city": merchant.city,
        "requested_amount_inr": round(requested_amount_inr, 2),
        "tenure_months": tenure_months,
        "stated_purpose": purpose,
        "prohibited_fields_omitted": ["PAN", "Aadhaar", "UPI_PIN", "bank_account", "raw_ledgers"],
    }
    return {
        "recipient_lender": lender["lender_name"],
        "purpose": purpose,
        "expiry_hours": 24,
        "partner_share_consent_ready": bool(recipient_matches),
        "required_recipient_for_consent": lender["lender_name"],
        "minimal_fields_payload": minimal_payload,
        "network_calls_made": 0,
        "notice": "Simulated preview only. Confirming writes a local receipt and never calls external servers.",
    }


def confirm_partner_handoff(
    db: Session,
    *,
    user: User,
    merchant: Merchant,
    lender_id: str,
    purpose: str,
    requested_amount_inr: float,
    tenure_months: int,
) -> dict[str, object]:
    """Write a local synthetic handoff receipt after verifying separate partner_share consent."""
    provider = MockLendingOfferProvider()
    lender = provider.get_lender_by_id(lender_id)
    if lender is None:
        raise ValueError(f"Unknown simulated lender: {lender_id}")

    eff_map = get_effective_consent_map(db, user.id, merchant.id)
    partner_eff = eff_map.get("partner_share")
    if not is_scope_granted(partner_eff) or not partner_eff or partner_eff.recipient != lender["lender_name"]:
        record_audit_event(
            db,
            actor_user_id=user.id,
            merchant_id=merchant.id,
            event_type="partner_handoff_denied",
            outcome="denied",
            resource="partner_handoff:confirm",
            details={"reason": "missing_or_mismatched_partner_share_consent"},
            commit=True,
        )
        raise PermissionError(
            f"Separate partner_share consent specifically for '{lender['lender_name']}' is required."
        )

    latest_event = (
        db.query(ConsentEvent)
        .filter(
            ConsentEvent.user_id == user.id,
            ConsentEvent.merchant_id == merchant.id,
            ConsentEvent.scope == "partner_share",
            ConsentEvent.action == "grant",
        )
        .order_by(ConsentEvent.created_at.desc())
        .first()
    )
    if latest_event is None:
        raise PermissionError("Missing partner_share consent event record.")

    handoff_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(hours=24)).isoformat()
    payload = {
        "merchant_name": merchant.name,
        "category": merchant.category,
        "city": merchant.city,
        "lender_name": lender["lender_name"],
        "purpose": purpose,
        "requested_amount_inr": round(requested_amount_inr, 2),
        "tenure_months": tenure_months,
    }
    enc_payload = encrypt_payload(
        json.dumps(payload), aad_context=f"{merchant.id}:mock_handoffs:{handoff_id}"
    )
    row = MockHandoff(
        id=handoff_id,
        user_id=user.id,
        merchant_id=merchant.id,
        lender_name=lender["lender_name"],
        purpose=purpose,
        payload_encrypted=enc_payload,
        consent_event_id=latest_event.id,
        consent_version=merchant.consent_version,
        expires_at=expires_at,
        status="simulated_receipt_only",
        created_at=now.isoformat(),
    )
    db.add(row)
    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant.id,
        event_type="mock_partner_handoff_recorded",
        outcome="allowed",
        resource="partner_handoff:confirm",
        details={
            "handoff_id": handoff_id,
            "lender_name": lender["lender_name"],
            "external_calls": 0,
        },
    )
    db.commit()
    return {
        "ok": True,
        "receipt": {
            "handoff_id": handoff_id,
            "lender_name": lender["lender_name"],
            "purpose": purpose,
            "status": row.status,
            "consent_event_id": latest_event.id,
            "expires_at": expires_at,
            "external_network_calls": 0,
            "disclaimer": "Synthetic local handoff receipt only — no real loan application or external transmission occurred.",
        },
    }
