"""Auditable daily state-transition accounting engine (integer paise)."""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    DailyCashSnapshot,
    DailySale,
    Expense,
    Loan,
    LoanRepayment,
    Merchant,
    Product,
    Purchase,
)


@dataclass(frozen=True)
class DailyTransitionInput:
    day: date
    opening_cash_paise: int
    opening_inventory_units: int
    weighted_avg_unit_cost_paise: int
    opening_debt_paise: int
    demand_units: int
    selling_price_paise: int
    received_units: int = 0
    received_unit_cost_paise: int = 0
    writeoff_units: int = 0
    supplier_payments_paise: int = 0
    operating_expenses_paise: int = 0
    capex_cash_outflow_paise: int = 0
    loan_disbursed_principal_paise: int = 0
    loan_origination_fee_paise: int = 0
    principal_repaid_paise: int = 0
    interest_paid_paise: int = 0
    collected_receivables_paise: int = 0
    settlement_collected_sales_override_paise: int | None = None


@dataclass(frozen=True)
class DailyTransitionOutput:
    day: date
    units_sold: int
    stockout_units: int
    revenue_paise: int
    cogs_paise: int
    gross_profit_paise: int
    net_profit_paise: int
    opening_cash_paise: int
    collected_sales_paise: int
    closing_cash_paise: int
    closing_inventory_units: int
    weighted_avg_unit_cost_paise: int
    closing_inventory_value_paise: int
    closing_debt_paise: int
    unmet_funding_need_paise: int


def step_daily_accounting(inp: DailyTransitionInput) -> DailyTransitionOutput:
    """Advance accounting state by one day respecting stock limits and cash/profit separation.

    - Unsold inventory remains an asset (not expensed until sold via COGS).
    - Loan principal disbursed/repaid affects cash and debt, never revenue/expense.
    - Capex cash outflow reduces cash, not net_profit (depreciation unmodeled and flagged).
    - Stockouts cap realized units_sold at available stock; excess demand is unmet.
    """
    if inp.opening_inventory_units < 0 or inp.received_units < 0 or inp.demand_units < 0:
        raise ValueError("Inventory and demand quantities must be nonnegative.")

    total_units_before_sale = inp.opening_inventory_units + inp.received_units
    if total_units_before_sale > 0 and inp.received_units > 0:
        total_cost = (
            inp.opening_inventory_units * inp.weighted_avg_unit_cost_paise
            + inp.received_units * inp.received_unit_cost_paise
        )
        new_avg_cost = int(round(total_cost / total_units_before_sale))
    else:
        new_avg_cost = inp.weighted_avg_unit_cost_paise

    writeoffs = min(total_units_before_sale, max(0, inp.writeoff_units))
    available_for_sale = total_units_before_sale - writeoffs

    units_sold = min(available_for_sale, inp.demand_units)
    stockout_units = max(0, inp.demand_units - units_sold)

    revenue = units_sold * inp.selling_price_paise
    cogs = units_sold * new_avg_cost
    gross_profit = revenue - cogs
    net_profit = (
        gross_profit
        - inp.operating_expenses_paise
        - inp.interest_paid_paise
        - inp.loan_origination_fee_paise
    )

    collected_sales = (
        inp.settlement_collected_sales_override_paise
        if inp.settlement_collected_sales_override_paise is not None
        else revenue
    )

    closing_cash = (
        inp.opening_cash_paise
        + collected_sales
        + inp.loan_disbursed_principal_paise
        + inp.collected_receivables_paise
        - inp.supplier_payments_paise
        - inp.operating_expenses_paise
        - inp.capex_cash_outflow_paise
        - inp.principal_repaid_paise
        - inp.interest_paid_paise
        - inp.loan_origination_fee_paise
    )

    closing_inventory_units = available_for_sale - units_sold
    closing_inventory_value = closing_inventory_units * new_avg_cost
    closing_debt = max(0, inp.opening_debt_paise + inp.loan_disbursed_principal_paise - inp.principal_repaid_paise)
    unmet_need = max(0, -closing_cash)

    return DailyTransitionOutput(
        day=inp.day,
        units_sold=units_sold,
        stockout_units=stockout_units,
        revenue_paise=revenue,
        cogs_paise=cogs,
        gross_profit_paise=gross_profit,
        net_profit_paise=net_profit,
        opening_cash_paise=inp.opening_cash_paise,
        collected_sales_paise=collected_sales,
        closing_cash_paise=closing_cash,
        closing_inventory_units=closing_inventory_units,
        weighted_avg_unit_cost_paise=new_avg_cost,
        closing_inventory_value_paise=closing_inventory_value,
        closing_debt_paise=closing_debt,
        unmet_funding_need_paise=unmet_need,
    )


def recompute_merchant_snapshots(db: Session, merchant_id: str) -> int:
    """Recompute daily_cash_snapshots from authoritative sales, expenses, purchases, and loans."""
    merchant = db.scalar(select(Merchant).where(Merchant.id == merchant_id))
    if merchant is None:
        return 0

    sales = db.scalars(select(DailySale).where(DailySale.merchant_id == merchant_id)).all()
    expenses = db.scalars(select(Expense).where(Expense.merchant_id == merchant_id)).all()
    purchases = db.scalars(select(Purchase).where(Purchase.merchant_id == merchant_id)).all()
    loans = db.scalars(
        select(Loan).where(Loan.merchant_id == merchant_id, Loan.status != "hypothetical")
    ).all()
    repayments = db.scalars(
        select(LoanRepayment).where(LoanRepayment.merchant_id == merchant_id)
    ).all()
    products = db.scalars(select(Product).where(Product.merchant_id == merchant_id)).all()

    all_dates: list[date] = []
    for s in sales:
        all_dates.append(date.fromisoformat(s.sale_date))
    for e in expenses:
        all_dates.append(date.fromisoformat(e.expense_date))
    for p in purchases:
        all_dates.append(date.fromisoformat(p.order_date))
    if not all_dates:
        return 0

    start_day = min(all_dates)
    end_day = max(all_dates)

    sales_by_day: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))
    for s in sales:
        rev, cogs = sales_by_day[s.sale_date]
        sales_by_day[s.sale_date] = (rev + s.revenue_paise, cogs + s.cogs_paise)

    opex_by_day: dict[str, int] = defaultdict(int)
    capex_by_day: dict[str, int] = defaultdict(int)
    for e in expenses:
        if e.is_capex:
            capex_by_day[e.expense_date] += e.amount_paise
        else:
            opex_by_day[e.expense_date] += e.amount_paise

    supplier_by_day: dict[str, int] = defaultdict(int)
    for p in purchases:
        supplier_by_day[p.order_date] += p.paid_paise

    disb_by_day: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))
    for ln in loans:
        p_sum, f_sum = disb_by_day[ln.disbursed_date]
        disb_by_day[ln.disbursed_date] = (p_sum + ln.principal_paise, f_sum + ln.origination_fee_paise)

    repay_by_day: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))
    for rp in repayments:
        if rp.due_date <= end_day.isoformat():
            pr, it = repay_by_day[rp.due_date]
            repay_by_day[rp.due_date] = (pr + rp.principal_paise, it + rp.interest_paise)

    current_inv_value = sum(pr.current_stock_units * pr.unit_cost_paise for pr in products)
    db.execute(delete(DailyCashSnapshot).where(DailyCashSnapshot.merchant_id == merchant_id))

    cash = merchant.opening_cash_paise
    debt = 0
    for ln in loans:
        if ln.disbursed_date < start_day.isoformat():
            debt += ln.principal_paise
    for rp in repayments:
        if rp.due_date < start_day.isoformat():
            debt = max(0, debt - rp.principal_paise)

    count = 0
    cur = start_day
    while cur <= end_day:
        ds = cur.isoformat()
        rev, cogs = sales_by_day[ds]
        opex = opex_by_day[ds]
        capex = capex_by_day[ds]
        sup_paid = supplier_by_day[ds]
        disb_p, disb_fee = disb_by_day[ds]
        rep_p, rep_i = repay_by_day[ds]

        opening_cash = cash
        closing_cash = (
            opening_cash
            + rev
            + disb_p
            - sup_paid
            - opex
            - capex
            - rep_p
            - rep_i
            - disb_fee
        )
        debt = max(0, debt + disb_p - rep_p)
        gross_profit = rev - cogs
        net_profit = gross_profit - opex - rep_i - disb_fee

        db.add(
            DailyCashSnapshot(
                id=str(uuid.uuid4()),
                merchant_id=merchant_id,
                snapshot_date=ds,
                opening_cash_paise=opening_cash,
                collected_sales_paise=rev,
                loan_disbursements_paise=disb_p,
                supplier_payments_paise=sup_paid,
                paid_operating_expenses_paise=opex + capex,
                principal_repayments_paise=rep_p,
                interest_paid_paise=rep_i,
                paid_fees_paise=disb_fee,
                closing_cash_paise=closing_cash,
                revenue_paise=rev,
                cogs_paise=cogs,
                gross_profit_paise=gross_profit,
                net_profit_paise=net_profit,
                inventory_value_paise=current_inv_value,
                outstanding_debt_paise=debt,
                provenance="recomputed",
            )
        )
        cash = closing_cash
        count += 1
        cur += timedelta(days=1)

    merchant.last_synced_date = end_day.isoformat()
    db.commit()
    return count
