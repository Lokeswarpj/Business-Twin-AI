"""Unit tests for accounting state transitions, loan amortization, and dated-cash-flow APR."""

from __future__ import annotations

from datetime import date

from app.finance.accounting import DailyTransitionInput, step_daily_accounting
from app.finance.loans import (
    build_amortization_schedule,
    calculate_emi_paise,
    calculate_xirr_apr_pct,
)


def test_daily_accounting_reconciliation_and_profit_vs_cash() -> None:
    # Unsold inventory remains an asset; loan principal is not income; capex reduces cash not profit
    out = step_daily_accounting(
        DailyTransitionInput(
            day=date(2026, 12, 16),
            opening_cash_paise=5_000_000,       # INR 50,000
            opening_inventory_units=10,
            weighted_avg_unit_cost_paise=10_000, # INR 100/unit
            opening_debt_paise=0,
            demand_units=4,
            selling_price_paise=15_000,          # INR 150/unit
            received_units=10,
            received_unit_cost_paise=12_000,     # INR 120/unit -> weighted avg = 110
            supplier_payments_paise=120_000,     # INR 1,200 paid for new stock
            operating_expenses_paise=20_000,     # INR 200 opex
            capex_cash_outflow_paise=500_000,    # INR 5,000 equipment purchase (capex)
            loan_disbursed_principal_paise=1_000_000, # INR 10,000 loan
            loan_origination_fee_paise=15_000,   # INR 150 fee
            principal_repaid_paise=0,
            interest_paid_paise=0,
        )
    )
    assert out.units_sold == 4
    assert out.stockout_units == 0
    assert out.weighted_avg_unit_cost_paise == 11_000
    assert out.revenue_paise == 60_000
    assert out.cogs_paise == 44_000
    assert out.gross_profit_paise == 16_000
    # Net profit = 16,000 - 20,000 opex - 15,000 fee = -19,000 (excludes capex & principal)
    assert out.net_profit_paise == -19_000
    # Closing cash = 5,000,000 + 60,000 + 1,000,000 - 120,000 - 20,000 - 500,000 - 15,000 = 5,405,000
    assert out.closing_cash_paise == 5_405_000
    assert out.closing_inventory_units == 16
    assert out.closing_inventory_value_paise == 16 * 11_000
    assert out.closing_debt_paise == 1_000_000


def test_stockout_caps_realized_sales_and_never_goes_negative() -> None:
    out = step_daily_accounting(
        DailyTransitionInput(
            day=date(2026, 12, 16),
            opening_cash_paise=100_000,
            opening_inventory_units=3,
            weighted_avg_unit_cost_paise=10_000,
            opening_debt_paise=0,
            demand_units=10,
            selling_price_paise=15_000,
        )
    )
    assert out.units_sold == 3
    assert out.stockout_units == 7
    assert out.closing_inventory_units == 0
    assert out.revenue_paise == 45_000


def test_emi_zero_interest_and_zero_principal() -> None:
    assert calculate_emi_paise(0, 1600, 6) == 0
    assert calculate_emi_paise(1_000_000, 0, 5) == 200_000

    sched_zero_rate = build_amortization_schedule(
        principal_paise=1_000_000,
        annual_rate_bps=0,
        tenure_months=3,
        origination_fee_paise=0,
        disbursed_date=date(2026, 12, 15),
    )
    assert sched_zero_rate.total_principal_paise == 1_000_000
    assert sched_zero_rate.total_interest_paise == 0
    assert sched_zero_rate.rows[-1].closing_balance_paise == 0
    assert sched_zero_rate.effective_annual_apr_pct == 0.0

    sched_zero_p = build_amortization_schedule(
        principal_paise=0,
        annual_rate_bps=1600,
        tenure_months=6,
        origination_fee_paise=0,
        disbursed_date=date(2026, 12, 15),
    )
    assert sched_zero_p.rows == []
    assert sched_zero_p.total_repayment_paise == 0


def test_full_amortization_and_known_apr_calculation() -> None:
    # Known example: INR 50,000 (5,000,000 paise), 16% p.a. nominal, 6 months, 0 fee
    sched = build_amortization_schedule(
        principal_paise=5_000_000,
        annual_rate_bps=1600,
        tenure_months=6,
        origination_fee_paise=0,
        disbursed_date=date(2026, 12, 15),
    )
    assert sched.total_principal_paise == 5_000_000
    assert sched.rows[-1].closing_balance_paise == 0
    # Monthly EMI ~ 8,726.31 INR -> 872631 paise
    assert 872_500 <= sched.monthly_emi_paise <= 872_800
    # Effective annual rate for 16% nominal monthly compounding ~ (1 + 0.16/12)^12 - 1 = 17.23%
    assert 16.5 <= sched.effective_annual_apr_pct <= 18.0

    # With 2% upfront fee, effective APR must be higher than no-fee case
    sched_fee = build_amortization_schedule(
        principal_paise=5_000_000,
        annual_rate_bps=1600,
        tenure_months=6,
        origination_fee_paise=100_000,
        disbursed_date=date(2026, 12, 15),
    )
    assert sched_fee.net_disbursed_paise == 4_900_000
    assert sched_fee.effective_annual_apr_pct > sched.effective_annual_apr_pct

    # Exact XIRR test on known 1-year single-bullet cashflow: +10000 on 2026-01-01, -11000 on 2027-01-01 -> 10.0%
    apr = calculate_xirr_apr_pct([(date(2026, 1, 1), 10_000), (date(2027, 1, 1), -11_000)])
    assert abs(apr - 10.0) < 0.05
