-- 001_initial.sql: Initial schema for Paytm Business Twin AI (synthetic-data prototype)

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'merchant_user',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    csrf_token TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS merchants (
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL, -- kirana | restaurant | clothing
    city TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
    operating_reserve_paise INTEGER NOT NULL,
    monthly_fixed_cost_paise INTEGER NOT NULL,
    opening_cash_paise INTEGER NOT NULL,
    consent_version INTEGER NOT NULL DEFAULT 1,
    is_seeded_demo INTEGER NOT NULL DEFAULT 0,
    is_deleted INTEGER NOT NULL DEFAULT 0,
    last_synced_date TEXT,
    encrypted_notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS merchant_memberships (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT 'owner',
    created_at TEXT NOT NULL,
    UNIQUE(user_id, merchant_id)
);

CREATE TABLE IF NOT EXISTS consent_notices (
    id TEXT PRIMARY KEY,
    version TEXT NOT NULL,
    language TEXT NOT NULL, -- en | hi | kn
    title TEXT NOT NULL,
    body_markdown TEXT NOT NULL,
    categories_json TEXT NOT NULL,
    purposes_json TEXT NOT NULL,
    retention_summary TEXT NOT NULL,
    grievance_contact TEXT NOT NULL,
    published_at TEXT NOT NULL,
    UNIQUE(version, language)
);

CREATE TABLE IF NOT EXISTS consent_events (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    scope TEXT NOT NULL, -- sales_forecast | expense_analysis | inventory_analysis | debt_simulation | partner_share
    purpose TEXT NOT NULL,
    notice_version TEXT NOT NULL,
    action TEXT NOT NULL, -- grant | revoke
    recipient TEXT,
    expires_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS effective_consents (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    scope TEXT NOT NULL,
    purpose TEXT NOT NULL,
    notice_version TEXT NOT NULL,
    granted INTEGER NOT NULL DEFAULT 0,
    recipient TEXT,
    expires_at TEXT,
    consent_version INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id, merchant_id, scope)
);

CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    actor_user_id TEXT,
    merchant_id TEXT,
    event_type TEXT NOT NULL,
    outcome TEXT NOT NULL, -- allowed | denied | error | info
    resource TEXT NOT NULL,
    detail_safe TEXT NOT NULL, -- scrubbed metadata only, never secrets or financial values
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rights_requests (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    request_type TEXT NOT NULL, -- access | correction | erasure | grievance | withdrawal_review
    subject TEXT NOT NULL,
    description_encrypted TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'submitted', -- submitted | in_review | resolved
    resolution_note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mock_handoffs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    lender_name TEXT NOT NULL,
    purpose TEXT NOT NULL,
    payload_encrypted TEXT NOT NULL,
    consent_event_id TEXT NOT NULL REFERENCES consent_events(id),
    consent_version INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'simulated_receipt_only',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    sku_code TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price_paise INTEGER NOT NULL,
    unit_cost_paise INTEGER NOT NULL,
    current_stock_units INTEGER NOT NULL,
    reorder_point_units INTEGER NOT NULL,
    safety_stock_units INTEGER NOT NULL,
    lead_time_days INTEGER NOT NULL DEFAULT 3,
    provenance TEXT NOT NULL DEFAULT 'synthetic',
    created_at TEXT NOT NULL,
    UNIQUE(merchant_id, sku_code)
);

CREATE TABLE IF NOT EXISTS inventory_lots (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    event_date TEXT NOT NULL,
    event_type TEXT NOT NULL, -- initial | restock | sale | writeoff | adjustment
    quantity_delta INTEGER NOT NULL,
    unit_cost_paise INTEGER NOT NULL,
    provenance TEXT NOT NULL DEFAULT 'synthetic',
    note TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_sales (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
    sale_date TEXT NOT NULL,
    channel TEXT NOT NULL, -- upi | cash | card
    units_sold INTEGER NOT NULL,
    unit_price_paise INTEGER NOT NULL,
    unit_cost_paise INTEGER NOT NULL,
    revenue_paise INTEGER NOT NULL,
    cogs_paise INTEGER NOT NULL,
    stockout_units INTEGER NOT NULL DEFAULT 0,
    is_closed_day INTEGER NOT NULL DEFAULT 0,
    provenance TEXT NOT NULL DEFAULT 'synthetic',
    import_batch_id TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_daily_sales_merchant_date ON daily_sales(merchant_id, sale_date);

CREATE TABLE IF NOT EXISTS expenses (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    expense_date TEXT NOT NULL,
    category TEXT NOT NULL, -- rent | wages | utilities | supplies | maintenance | emergency | other
    amount_paise INTEGER NOT NULL,
    is_fixed INTEGER NOT NULL DEFAULT 0,
    is_capex INTEGER NOT NULL DEFAULT 0,
    provenance TEXT NOT NULL DEFAULT 'synthetic',
    import_batch_id TEXT,
    note TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_expenses_merchant_date ON expenses(merchant_id, expense_date);

CREATE TABLE IF NOT EXISTS purchases (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
    order_date TEXT NOT NULL,
    received_date TEXT NOT NULL,
    units_ordered INTEGER NOT NULL,
    unit_cost_paise INTEGER NOT NULL,
    total_cost_paise INTEGER NOT NULL,
    paid_paise INTEGER NOT NULL,
    provenance TEXT NOT NULL DEFAULT 'synthetic',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS loans (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    lender_name TEXT NOT NULL,
    purpose TEXT NOT NULL,
    principal_paise INTEGER NOT NULL,
    annual_rate_bps INTEGER NOT NULL, -- basis points, e.g. 1600 = 16.00%
    tenure_months INTEGER NOT NULL,
    origination_fee_paise INTEGER NOT NULL DEFAULT 0,
    disbursed_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active', -- active | closed | hypothetical
    provenance TEXT NOT NULL DEFAULT 'synthetic',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS loan_repayments (
    id TEXT PRIMARY KEY,
    loan_id TEXT NOT NULL REFERENCES loans(id) ON DELETE CASCADE,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    installment_no INTEGER NOT NULL,
    due_date TEXT NOT NULL,
    emi_paise INTEGER NOT NULL,
    principal_paise INTEGER NOT NULL,
    interest_paise INTEGER NOT NULL,
    closing_balance_paise INTEGER NOT NULL,
    paid_paise INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'scheduled' -- scheduled | paid
);

CREATE TABLE IF NOT EXISTS daily_cash_snapshots (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    snapshot_date TEXT NOT NULL,
    opening_cash_paise INTEGER NOT NULL,
    collected_sales_paise INTEGER NOT NULL,
    loan_disbursements_paise INTEGER NOT NULL,
    supplier_payments_paise INTEGER NOT NULL,
    paid_operating_expenses_paise INTEGER NOT NULL,
    principal_repayments_paise INTEGER NOT NULL,
    interest_paid_paise INTEGER NOT NULL,
    paid_fees_paise INTEGER NOT NULL,
    closing_cash_paise INTEGER NOT NULL,
    revenue_paise INTEGER NOT NULL,
    cogs_paise INTEGER NOT NULL,
    gross_profit_paise INTEGER NOT NULL,
    net_profit_paise INTEGER NOT NULL,
    inventory_value_paise INTEGER NOT NULL,
    outstanding_debt_paise INTEGER NOT NULL,
    provenance TEXT NOT NULL DEFAULT 'synthetic',
    UNIQUE(merchant_id, snapshot_date)
);

CREATE TABLE IF NOT EXISTS import_batches (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    import_kind TEXT NOT NULL, -- sales | expenses | inventory
    file_sha256 TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(merchant_id, import_kind, file_sha256)
);

CREATE TABLE IF NOT EXISTS model_metadata (
    id TEXT PRIMARY KEY,
    model_version TEXT NOT NULL UNIQUE,
    algorithm TEXT NOT NULL,
    seed INTEGER NOT NULL,
    train_start TEXT NOT NULL,
    train_end TEXT NOT NULL,
    val_start TEXT NOT NULL,
    val_end TEXT NOT NULL,
    test_start TEXT NOT NULL,
    test_end TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    feature_schema_json TEXT NOT NULL,
    artifact_path TEXT NOT NULL,
    trained_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS forecasts (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    horizon_days INTEGER NOT NULL,
    ai_enabled INTEGER NOT NULL DEFAULT 1,
    model_version TEXT NOT NULL,
    input_scopes_json TEXT NOT NULL,
    consent_version INTEGER NOT NULL,
    as_of_date TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    invalidated_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scenarios (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    purpose TEXT NOT NULL,
    input_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    input_scopes_json TEXT NOT NULL,
    consent_version INTEGER NOT NULL,
    model_version TEXT NOT NULL,
    invalidated_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_runs (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    owner_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_type TEXT NOT NULL,
    required_scopes_json TEXT NOT NULL,
    consent_version INTEGER NOT NULL,
    status TEXT NOT NULL, -- running | completed | cancelled_consent_revoked | failed
    result_ref TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assistant_messages (
    id TEXT PRIMARY KEY,
    merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    language TEXT NOT NULL DEFAULT 'en',
    intent TEXT NOT NULL,
    response_summary TEXT NOT NULL,
    target_route TEXT,
    created_at TEXT NOT NULL
);
