"""SQLAlchemy 2 ORM models aligned with backend/migrations/001_initial.sql."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String, default="merchant_user", nullable=False)
    is_active: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class UserSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    csrf_token: Mapped[str] = mapped_column(String, nullable=False)
    expires_at: Mapped[str] = mapped_column(String, nullable=False)
    revoked_at: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class Merchant(Base):
    __tablename__ = "merchants"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    slug: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)
    city: Mapped[str] = mapped_column(String, nullable=False)
    currency: Mapped[str] = mapped_column(String, default="INR", nullable=False)
    timezone: Mapped[str] = mapped_column(String, default="Asia/Kolkata", nullable=False)
    operating_reserve_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    monthly_fixed_cost_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    opening_cash_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    consent_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_seeded_demo: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_deleted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_synced_date: Mapped[str | None] = mapped_column(String, nullable=True)
    encrypted_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)


class MerchantMembership(Base):
    __tablename__ = "merchant_memberships"
    __table_args__ = (UniqueConstraint("user_id", "merchant_id"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String, default="owner", nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class ConsentNotice(Base):
    __tablename__ = "consent_notices"
    __table_args__ = (UniqueConstraint("version", "language"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    version: Mapped[str] = mapped_column(String, nullable=False)
    language: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    body_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    categories_json: Mapped[str] = mapped_column(Text, nullable=False)
    purposes_json: Mapped[str] = mapped_column(Text, nullable=False)
    retention_summary: Mapped[str] = mapped_column(Text, nullable=False)
    grievance_contact: Mapped[str] = mapped_column(Text, nullable=False)
    published_at: Mapped[str] = mapped_column(String, nullable=False)


class ConsentEvent(Base):
    __tablename__ = "consent_events"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    scope: Mapped[str] = mapped_column(String, nullable=False)
    purpose: Mapped[str] = mapped_column(String, nullable=False)
    notice_version: Mapped[str] = mapped_column(String, nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)
    recipient: Mapped[str | None] = mapped_column(String, nullable=True)
    expires_at: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class EffectiveConsent(Base):
    __tablename__ = "effective_consents"
    __table_args__ = (UniqueConstraint("user_id", "merchant_id", "scope"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    scope: Mapped[str] = mapped_column(String, nullable=False)
    purpose: Mapped[str] = mapped_column(String, nullable=False)
    notice_version: Mapped[str] = mapped_column(String, nullable=False)
    granted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recipient: Mapped[str | None] = mapped_column(String, nullable=True)
    expires_at: Mapped[str | None] = mapped_column(String, nullable=True)
    consent_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    actor_user_id: Mapped[str | None] = mapped_column(String, nullable=True)
    merchant_id: Mapped[str | None] = mapped_column(String, nullable=True)
    event_type: Mapped[str] = mapped_column(String, nullable=False)
    outcome: Mapped[str] = mapped_column(String, nullable=False)
    resource: Mapped[str] = mapped_column(String, nullable=False)
    detail_safe: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class RightsRequest(Base):
    __tablename__ = "rights_requests"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    request_type: Mapped[str] = mapped_column(String, nullable=False)
    subject: Mapped[str] = mapped_column(String, nullable=False)
    description_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, default="submitted", nullable=False)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)


class MockHandoff(Base):
    __tablename__ = "mock_handoffs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    lender_name: Mapped[str] = mapped_column(String, nullable=False)
    purpose: Mapped[str] = mapped_column(String, nullable=False)
    payload_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    consent_event_id: Mapped[str] = mapped_column(String, ForeignKey("consent_events.id"), nullable=False)
    consent_version: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="simulated_receipt_only", nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("merchant_id", "sku_code"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    sku_code: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    current_stock_units: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_point_units: Mapped[int] = mapped_column(Integer, nullable=False)
    safety_stock_units: Mapped[int] = mapped_column(Integer, nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    provenance: Mapped[str] = mapped_column(String, default="synthetic", nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class InventoryLot(Base):
    __tablename__ = "inventory_lots"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str] = mapped_column(String, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    event_date: Mapped[str] = mapped_column(String, nullable=False)
    event_type: Mapped[str] = mapped_column(String, nullable=False)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    provenance: Mapped[str] = mapped_column(String, default="synthetic", nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class DailySale(Base):
    __tablename__ = "daily_sales"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str | None] = mapped_column(String, ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    sale_date: Mapped[str] = mapped_column(String, nullable=False)
    channel: Mapped[str] = mapped_column(String, nullable=False)
    units_sold: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    revenue_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    cogs_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    stockout_units: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_closed_day: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    provenance: Mapped[str] = mapped_column(String, default="synthetic", nullable=False)
    import_batch_id: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    expense_date: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    is_fixed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_capex: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    provenance: Mapped[str] = mapped_column(String, default="synthetic", nullable=False)
    import_batch_id: Mapped[str | None] = mapped_column(String, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str | None] = mapped_column(String, ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    order_date: Mapped[str] = mapped_column(String, nullable=False)
    received_date: Mapped[str] = mapped_column(String, nullable=False)
    units_ordered: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    total_cost_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    paid_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    provenance: Mapped[str] = mapped_column(String, default="synthetic", nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class Loan(Base):
    __tablename__ = "loans"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    lender_name: Mapped[str] = mapped_column(String, nullable=False)
    purpose: Mapped[str] = mapped_column(String, nullable=False)
    principal_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    annual_rate_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False)
    origination_fee_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    disbursed_date: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="active", nullable=False)
    provenance: Mapped[str] = mapped_column(String, default="synthetic", nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class LoanRepayment(Base):
    __tablename__ = "loan_repayments"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    loan_id: Mapped[str] = mapped_column(String, ForeignKey("loans.id", ondelete="CASCADE"), nullable=False)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    installment_no: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[str] = mapped_column(String, nullable=False)
    emi_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    principal_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    interest_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    closing_balance_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    paid_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String, default="scheduled", nullable=False)


class DailyCashSnapshot(Base):
    __tablename__ = "daily_cash_snapshots"
    __table_args__ = (UniqueConstraint("merchant_id", "snapshot_date"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    snapshot_date: Mapped[str] = mapped_column(String, nullable=False)
    opening_cash_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    collected_sales_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    loan_disbursements_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    supplier_payments_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    paid_operating_expenses_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    principal_repayments_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    interest_paid_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    paid_fees_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    closing_cash_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    revenue_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    cogs_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_profit_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    net_profit_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    inventory_value_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    outstanding_debt_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    provenance: Mapped[str] = mapped_column(String, default="synthetic", nullable=False)


class ImportBatch(Base):
    __tablename__ = "import_batches"
    __table_args__ = (UniqueConstraint("merchant_id", "import_kind", "file_sha256"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    import_kind: Mapped[str] = mapped_column(String, nullable=False)
    file_sha256: Mapped[str] = mapped_column(String, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class ModelMetadata(Base):
    __tablename__ = "model_metadata"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    model_version: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    algorithm: Mapped[str] = mapped_column(String, nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    train_start: Mapped[str] = mapped_column(String, nullable=False)
    train_end: Mapped[str] = mapped_column(String, nullable=False)
    val_start: Mapped[str] = mapped_column(String, nullable=False)
    val_end: Mapped[str] = mapped_column(String, nullable=False)
    test_start: Mapped[str] = mapped_column(String, nullable=False)
    test_end: Mapped[str] = mapped_column(String, nullable=False)
    metrics_json: Mapped[str] = mapped_column(Text, nullable=False)
    feature_schema_json: Mapped[str] = mapped_column(Text, nullable=False)
    artifact_path: Mapped[str] = mapped_column(Text, nullable=False)
    trained_at: Mapped[str] = mapped_column(String, nullable=False)


class ForecastRecord(Base):
    __tablename__ = "forecasts"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    owner_user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    ai_enabled: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    model_version: Mapped[str] = mapped_column(String, nullable=False)
    input_scopes_json: Mapped[str] = mapped_column(Text, nullable=False)
    consent_version: Mapped[int] = mapped_column(Integer, nullable=False)
    as_of_date: Mapped[str] = mapped_column(String, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    invalidated_at: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class ScenarioRecord(Base):
    __tablename__ = "scenarios"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    owner_user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    purpose: Mapped[str] = mapped_column(String, nullable=False)
    input_json: Mapped[str] = mapped_column(Text, nullable=False)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    input_scopes_json: Mapped[str] = mapped_column(Text, nullable=False)
    consent_version: Mapped[int] = mapped_column(Integer, nullable=False)
    model_version: Mapped[str] = mapped_column(String, nullable=False)
    invalidated_at: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)


class JobRun(Base):
    __tablename__ = "job_runs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    owner_user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_type: Mapped[str] = mapped_column(String, nullable=False)
    required_scopes_json: Mapped[str] = mapped_column(Text, nullable=False)
    consent_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    result_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, nullable=False)


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    merchant_id: Mapped[str] = mapped_column(String, ForeignKey("merchants.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    language: Mapped[str] = mapped_column(String, default="en", nullable=False)
    intent: Mapped[str] = mapped_column(String, nullable=False)
    response_summary: Mapped[str] = mapped_column(Text, nullable=False)
    target_route: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
