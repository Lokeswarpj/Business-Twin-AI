# Financial & Accounting Assumptions

## 1. Authoritative Ledger Precision
- All persisted monetary ledger amounts (`daily_sales`, `expenses`, `purchases`, `loans`, `loan_repayments`, `daily_cash_snapshots`, `merchants`) are stored in **integer paise** (`INR 1 = 100 paise`).
- Timezone: `Asia/Kolkata`; Currency: `INR`.

## 2. Daily State Transition Equations
```text
revenue_paise = units_sold * selling_price_paise
COGS_paise = units_sold * weighted_average_unit_cost_paise
gross_profit_paise = revenue_paise - COGS_paise
net_profit_before_tax_paise = gross_profit_paise - operating_expenses_paise - interest_paid_paise - origination_fees_paise
closing_cash_paise = opening_cash_paise + collected_sales_paise + loan_disbursements_paise
                   - supplier_payments_paise - paid_operating_expenses_paise - capex_cash_outflow_paise
                   - principal_repayments_paise - interest_paid_paise - paid_fees_paise
closing_inventory_units = opening_units + received_units - units_sold - writeoff_units
closing_debt_paise = opening_debt_paise + disbursed_principal_paise - principal_repaid_paise
```

## 3. Simplifying Assumptions & Disclosures
1. **Immediate Cash Settlement:** Default model assumes sales settle on the same day; credit sales/receivables can be added via `collected_receivables_paise` in `step_daily_accounting`.
2. **No Tax or Depreciation:** `net_profit_before_tax` omits GST/income tax and equipment depreciation. Hypothetical capex purchases reduce cash on Day 1 without expensing the full asset into profit; this limitation is explicitly flagged whenever `capex_amount_inr > 0`.
3. **Stockouts:** Realized `units_sold` is strictly bounded by available stock (`opening + received - writeoffs`). Unmet stockout demand is recorded separately (`stockout_units`) and never booked as revenue.
4. **Loan Amortization & Illustrative APR:** Fixed-rate reducing balance EMI uses `EMI = P * r * (1+r)^n / ((1+r)^n - 1)` with `r = (annual_bps / 10000) / 12` (handling `r = 0` and `P = 0`), final-installment principal rounding adjustment, and Actual/365 XIRR from dated net disbursement (`+`) and EMI (`-`) cash flows.
5. **No Causal Loan Effect:** Borrowing never automatically increases demand; any demand uplift in simulations is an explicit merchant-entered assumption.
