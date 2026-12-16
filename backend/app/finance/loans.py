"""Fixed-rate amortizing EMI schedule and illustrative dated-cash-flow APR calculator.

All monetary values are integer paise (INR 1 = 100 paise).
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date


def add_months(start: date, months: int) -> date:
    """Add calendar months preserving end-of-month clamping."""
    month_idx = start.month - 1 + months
    year = start.year + month_idx // 12
    month = month_idx % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(start.day, last_day))


@dataclass(frozen=True)
class AmortizationRow:
    installment_no: int
    due_date: date
    emi_paise: int
    principal_paise: int
    interest_paise: int
    closing_balance_paise: int


@dataclass(frozen=True)
class LoanScheduleResult:
    principal_paise: int
    annual_rate_bps: int
    tenure_months: int
    origination_fee_paise: int
    net_disbursed_paise: int
    monthly_emi_paise: int
    total_principal_paise: int
    total_interest_paise: int
    total_fees_paise: int
    total_repayment_paise: int
    nominal_annual_rate_pct: float
    effective_annual_apr_pct: float
    rows: list[AmortizationRow]


def calculate_emi_paise(principal_paise: int, annual_rate_bps: int, tenure_months: int) -> int:
    """Compute fixed monthly EMI in integer paise using standard reducing-balance formula."""
    if principal_paise <= 0 or tenure_months <= 0:
        return 0
    if annual_rate_bps <= 0:
        return int(round(principal_paise / tenure_months))
    monthly_rate = (annual_rate_bps / 10_000.0) / 12.0
    factor = (1.0 + monthly_rate) ** tenure_months
    emi = principal_paise * monthly_rate * factor / (factor - 1.0)
    return int(round(emi))


def calculate_xirr_apr_pct(cash_flows: list[tuple[date, int]]) -> float:
    """Compute illustrative annualized effective rate (XIRR, Actual/365) from dated cash flows.

    Borrower perspective: disbursement net of fees is positive (+), repayments are negative (-).
    Returns percentage (e.g., 17.42 means 17.42% p.a.).
    """
    if len(cash_flows) < 2:
        return 0.0
    t0 = cash_flows[0][0]
    total_in = sum(cf for _, cf in cash_flows if cf > 0)
    total_out = -sum(cf for _, cf in cash_flows if cf < 0)
    if total_in <= 0 or total_out <= 0:
        return 0.0
    if total_out <= total_in:
        return 0.0

    def npv(rate: float) -> float:
        total = 0.0
        for dt, cf in cash_flows:
            years = (dt - t0).days / 365.0
            total += cf / ((1.0 + rate) ** years)
        return total

    low, high = -0.5, 5.0
    while npv(low) > 0 and low > -0.99:
        low = (low - 1.0) / 2.0
    while npv(high) < 0 and high < 50.0:
        high *= 2.0

    for _ in range(100):
        mid = (low + high) / 2.0
        val = npv(mid)
        if abs(val) < 1e-6:
            return round(mid * 100.0, 2)
        if val < 0:
            low = mid
        else:
            high = mid
    return round(((low + high) / 2.0) * 100.0, 2)


def build_amortization_schedule(
    *,
    principal_paise: int,
    annual_rate_bps: int,
    tenure_months: int,
    origination_fee_paise: int,
    disbursed_date: date,
) -> LoanScheduleResult:
    """Generate a complete reducing-balance EMI schedule with exact final-payment rounding."""
    if principal_paise < 0 or annual_rate_bps < 0 or origination_fee_paise < 0:
        raise ValueError("Loan parameters must be nonnegative.")
    if principal_paise == 0 or tenure_months <= 0:
        return LoanScheduleResult(
            principal_paise=0,
            annual_rate_bps=annual_rate_bps,
            tenure_months=max(0, tenure_months),
            origination_fee_paise=0,
            net_disbursed_paise=0,
            monthly_emi_paise=0,
            total_principal_paise=0,
            total_interest_paise=0,
            total_fees_paise=0,
            total_repayment_paise=0,
            nominal_annual_rate_pct=round(annual_rate_bps / 100.0, 2),
            effective_annual_apr_pct=0.0,
            rows=[],
        )
    if origination_fee_paise >= principal_paise:
        raise ValueError("Origination fee cannot equal or exceed principal.")

    monthly_rate = (annual_rate_bps / 10_000.0) / 12.0
    emi = calculate_emi_paise(principal_paise, annual_rate_bps, tenure_months)
    balance = principal_paise
    rows: list[AmortizationRow] = []
    cash_flows: list[tuple[date, int]] = [(disbursed_date, principal_paise - origination_fee_paise)]

    total_interest = 0
    total_repaid_principal = 0

    for idx in range(1, tenure_months + 1):
        due = add_months(disbursed_date, idx)
        interest = int(round(balance * monthly_rate)) if monthly_rate > 0 else 0
        if idx == tenure_months:
            principal_comp = balance
            actual_emi = principal_comp + interest
            balance = 0
        else:
            principal_comp = min(balance, max(0, emi - interest))
            actual_emi = principal_comp + interest
            balance -= principal_comp

        total_interest += interest
        total_repaid_principal += principal_comp
        rows.append(
            AmortizationRow(
                installment_no=idx,
                due_date=due,
                emi_paise=actual_emi,
                principal_paise=principal_comp,
                interest_paise=interest,
                closing_balance_paise=balance,
            )
        )
        cash_flows.append((due, -actual_emi))

    apr_pct = calculate_xirr_apr_pct(cash_flows)
    return LoanScheduleResult(
        principal_paise=principal_paise,
        annual_rate_bps=annual_rate_bps,
        tenure_months=tenure_months,
        origination_fee_paise=origination_fee_paise,
        net_disbursed_paise=principal_paise - origination_fee_paise,
        monthly_emi_paise=emi,
        total_principal_paise=total_repaid_principal,
        total_interest_paise=total_interest,
        total_fees_paise=origination_fee_paise,
        total_repayment_paise=total_repaid_principal + total_interest + origination_fee_paise,
        nominal_annual_rate_pct=round(annual_rate_bps / 100.0, 2),
        effective_annual_apr_pct=apr_pct,
        rows=rows,
    )
