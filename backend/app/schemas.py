"""Pydantic v2 request and response schemas for Business Twin AI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class UserSummary(BaseModel):
    id: str
    username: str
    display_name: str
    role: str


class SessionResponse(BaseModel):
    authenticated: bool
    user: UserSummary | None = None
    csrf_token: str | None = None
    demo_mode: bool = True
    prototype_notice: str = "Independent hackathon prototype • Demo data only"


class ConsentActionRequest(BaseModel):
    scope: Literal[
        "sales_forecast",
        "expense_analysis",
        "inventory_analysis",
        "debt_simulation",
        "partner_share",
    ]
    notice_version: str = Field(default="1.0", max_length=16)
    purpose: str | None = Field(default=None, max_length=240)
    recipient: str | None = Field(default=None, max_length=120)
    expires_hours: int | None = Field(default=None, ge=1, le=24 * 90)


class RightsRequestCreate(BaseModel):
    request_type: Literal["access", "correction", "erasure", "grievance", "withdrawal_review"]
    subject: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=5, max_length=1000)


class MerchantCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    category: Literal["kirana", "restaurant", "clothing"]
    city: str = Field(min_length=2, max_length=60)
    operating_reserve_inr: float = Field(ge=0, le=10_000_000)
    monthly_fixed_cost_inr: float = Field(ge=0, le=10_000_000)
    opening_cash_inr: float = Field(ge=0, le=50_000_000)


class MerchantUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    city: str | None = Field(default=None, min_length=2, max_length=60)
    operating_reserve_inr: float | None = Field(default=None, ge=0, le=10_000_000)
    monthly_fixed_cost_inr: float | None = Field(default=None, ge=0, le=10_000_000)


class DeleteMerchantDataRequest(BaseModel):
    confirmation_phrase: str = Field(min_length=3, max_length=64)


class SimulationInput(BaseModel):
    horizon_days: Literal[30, 60, 90] = 60
    purpose: Literal["stock", "equipment", "expansion", "maintenance"] = "stock"
    stock_purchase_inr: float = Field(default=30000, ge=0, le=5_000_000)
    capex_amount_inr: float = Field(default=0, ge=0, le=5_000_000)
    price_change_pct: float = Field(default=0.0, ge=-30.0, le=30.0)
    demand_uplift_pct: float = Field(default=0.0, ge=-50.0, le=80.0)
    demand_uplift_assumption_note: str = Field(
        default="Merchant-specified demand uplift assumption", max_length=200
    )
    loan_amount_inr: float = Field(default=50000, ge=0, le=5_000_000)
    tenure_months: int = Field(default=6, ge=1, le=36)
    annual_interest_pct: float = Field(default=16.0, ge=0.0, le=45.0)
    origination_fee_pct: float = Field(default=1.5, ge=0.0, le=10.0)
    disbursement_day_offset: int = Field(default=1, ge=0, le=30)
    own_cash_contribution_inr: float = Field(default=0, ge=0, le=5_000_000)
    extra_monthly_opex_inr: float = Field(default=0, ge=0, le=500_000)
    operating_reserve_inr: float | None = Field(default=None, ge=0, le=10_000_000)
    opening_cash_override_inr: float | None = Field(default=None, ge=0, le=50_000_000)
    demand_stress_pct: float = Field(default=0.0, ge=-80.0, le=80.0)
    supplier_cost_stress_pct: float = Field(default=0.0, ge=-30.0, le=80.0)
    closure_days: int = Field(default=0, ge=0, le=30)
    emergency_expense_inr: float = Field(default=0, ge=0, le=2_000_000)
    lead_time_days: int = Field(default=3, ge=0, le=30)
    n_paths: int = Field(default=500, ge=50, le=1000)
    seed: int = Field(default=20261215, ge=1, le=999_999_999)
    max_breach_prob_pct: float = Field(default=20.0, ge=1.0, le=100.0)
    ai_enabled: bool = True


class SaveScenarioRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    inputs: SimulationInput


class StressTestRequest(BaseModel):
    preset: Literal[
        "demand_drop_30",
        "supplier_cost_15",
        "closure_7d",
        "emergency_20k",
        "festival_surge_35",
        "combined_adverse",
        "custom",
    ] = "demand_drop_30"
    base_inputs: SimulationInput = Field(default_factory=SimulationInput)


class ManualTransactionRequest(BaseModel):
    entry_type: Literal["sale", "expense", "cash_adjustment"]
    entry_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    sku_code: str | None = Field(default=None, max_length=32)
    channel: Literal["upi", "cash", "card"] = "upi"
    units: int = Field(default=1, ge=0, le=100_000)
    amount_inr: float = Field(ge=0, le=10_000_000)
    category: str = Field(default="supplies", max_length=40)
    is_fixed: bool = False
    is_capex: bool = False
    note: str = Field(default="", max_length=160)


class InventoryEventRequest(BaseModel):
    sku_code: str = Field(min_length=2, max_length=32)
    event_type: Literal["restock", "writeoff", "adjustment"]
    quantity_delta: int = Field(ge=-10_000, le=100_000)
    unit_cost_inr: float | None = Field(default=None, ge=0, le=1_000_000)
    event_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    note: str = Field(default="", max_length=160)


class ImportCommitRequest(BaseModel):
    import_kind: Literal["sales", "expenses", "inventory"]
    preview_token: str = Field(min_length=8, max_length=128)


class PartnerHandoffPreviewRequest(BaseModel):
    lender_id: str = Field(min_length=2, max_length=64)
    purpose: str = Field(min_length=4, max_length=160)
    requested_amount_inr: float = Field(ge=1000, le=5_000_000)
    tenure_months: int = Field(ge=1, le=36)


class PartnerHandoffConfirmRequest(PartnerHandoffPreviewRequest):
    confirm_explicit_share: bool


class AssistantRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    language: Literal["en", "hi", "kn"] = "en"


class DemoResetRequest(BaseModel):
    confirmation_phrase: str = Field(min_length=3, max_length=64)
