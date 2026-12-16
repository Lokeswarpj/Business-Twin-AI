"""Deterministic seeded Monte Carlo cash-flow and working-capital simulator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from app.finance.loans import LoanScheduleResult, build_amortization_schedule
from app.schemas import SimulationInput


@dataclass(frozen=True)
class CommonRandomPaths:
    demand_multipliers: np.ndarray  # shape (n_paths, horizon_days)
    cost_multipliers: np.ndarray    # shape (n_paths, horizon_days)
    unexpected_opex_inr: np.ndarray # shape (n_paths, horizon_days)


def generate_common_paths(
    *,
    n_paths: int,
    horizon_days: int,
    seed: int,
    val_rel_residuals: list[float] | None = None,
    zero_shock: bool = False,
) -> CommonRandomPaths:
    """Generate common random demand/cost/shock paths so scenario comparisons are paired."""
    if zero_shock:
        return CommonRandomPaths(
            demand_multipliers=np.ones((n_paths, horizon_days), dtype=float),
            cost_multipliers=np.ones((n_paths, horizon_days), dtype=float),
            unexpected_opex_inr=np.zeros((n_paths, horizon_days), dtype=float),
        )

    rng = np.random.default_rng(seed)
    demand_mult = np.ones((n_paths, horizon_days), dtype=float)

    if val_rel_residuals and len(val_rel_residuals) >= 21:
        res_arr = np.asarray(val_rel_residuals, dtype=float)
        block_len = 7
        max_start = len(res_arr) - block_len
        for p in range(n_paths):
            row: list[float] = []
            while len(row) < horizon_days:
                idx = int(rng.integers(0, max_start + 1))
                row.extend(res_arr[idx : idx + block_len].tolist())
            demand_mult[p, :] = np.clip(1.0 + np.asarray(row[:horizon_days]), 0.35, 1.85)
    else:
        # Fallback AR(1)-correlated demand shocks when validation residuals unavailable
        eps = rng.normal(0.0, 0.11, size=(n_paths, horizon_days))
        for d in range(1, horizon_days):
            eps[:, d] = 0.35 * eps[:, d - 1] + 0.65 * eps[:, d]
        demand_mult = np.clip(1.0 + eps, 0.40, 1.80)

    cost_mult = np.clip(rng.normal(1.0, 0.04, size=(n_paths, horizon_days)), 0.85, 1.35)
    # Rare unexpected small equipment/spoilage incident (~1.5% daily chance)
    shock_mask = rng.random(size=(n_paths, horizon_days)) < 0.015
    unexpected = np.where(shock_mask, rng.uniform(300.0, 2200.0, size=(n_paths, horizon_days)), 0.0)

    return CommonRandomPaths(
        demand_multipliers=demand_mult,
        cost_multipliers=cost_mult,
        unexpected_opex_inr=unexpected,
    )


def simulate_scenario(
    *,
    sim_input: SimulationInput,
    as_of_date: date,
    opening_cash_inr: float,
    opening_inventory_inr: float,
    opening_debt_inr: float,
    default_reserve_inr: float,
    daily_fixed_cost_inr: float,
    cogs_ratio: float,
    var_expense_ratio: float,
    baseline_daily_revenues_inr: list[float],
    existing_repayments: list[tuple[date, int, int]],  # (due_date, principal_paise, interest_paise)
    common_paths: CommonRandomPaths,
    model_version: str,
    baseline_expected_profit_inr: float | None = None,
) -> dict[str, object]:
    """Run paired Monte Carlo accounting simulation over horizon_days."""
    h = sim_input.horizon_days
    n_paths = common_paths.demand_multipliers.shape[0]
    start_cash = (
        sim_input.opening_cash_override_inr
        if sim_input.opening_cash_override_inr is not None
        else opening_cash_inr
    )
    reserve = (
        sim_input.operating_reserve_inr
        if sim_input.operating_reserve_inr is not None
        else default_reserve_inr
    )

    # Loan schedule for hypothetical loan
    disb_day = as_of_date + timedelta(days=sim_input.disbursement_day_offset)
    loan_p_paise = int(round(sim_input.loan_amount_inr * 100))
    fee_paise = int(round(loan_p_paise * (sim_input.origination_fee_pct / 100.0)))
    loan_sched: LoanScheduleResult = build_amortization_schedule(
        principal_paise=loan_p_paise,
        annual_rate_bps=int(round(sim_input.annual_interest_pct * 100)),
        tenure_months=sim_input.tenure_months,
        origination_fee_paise=fee_paise,
        disbursed_date=disb_day,
    )

    new_repay_by_day: dict[int, tuple[float, float]] = {}
    remaining_new_debt_at_horizon = float(sim_input.loan_amount_inr)
    for row in loan_sched.rows:
        offset = (row.due_date - as_of_date).days
        if 1 <= offset <= h:
            p_inr = row.principal_paise / 100.0
            i_inr = row.interest_paise / 100.0
            prev_p, prev_i = new_repay_by_day.get(offset, (0.0, 0.0))
            new_repay_by_day[offset] = (prev_p + p_inr, prev_i + i_inr)
            remaining_new_debt_at_horizon = row.closing_balance_paise / 100.0

    existing_repay_by_day: dict[int, tuple[float, float]] = {}
    remaining_existing_debt = opening_debt_inr
    for due_dt, p_paise, i_paise in existing_repayments:
        offset = (due_dt - as_of_date).days
        if 1 <= offset <= h:
            p_inr = p_paise / 100.0
            i_inr = i_paise / 100.0
            prev_p, prev_i = existing_repay_by_day.get(offset, (0.0, 0.0))
            existing_repay_by_day[offset] = (prev_p + p_inr, prev_i + i_inr)
            remaining_existing_debt = max(0.0, remaining_existing_debt - p_inr)

    # Price, merchant-specified uplift, and stress multipliers
    price_mult = 1.0 + sim_input.price_change_pct / 100.0
    uplift_mult = 1.0 + sim_input.demand_uplift_pct / 100.0
    stress_dem_mult = max(0.0, 1.0 + sim_input.demand_stress_pct / 100.0)
    supplier_cost_mult = max(0.5, 1.0 + sim_input.supplier_cost_stress_pct / 100.0)

    # Effective COGS ratio adjusted for selling price change & supplier cost stress
    eff_cogs_ratio = min(0.95, max(0.20, cogs_ratio * supplier_cost_mult / max(0.5, price_mult)))
    extra_daily_opex = sim_input.extra_monthly_opex_inr / 30.0
    lead_day = max(1, sim_input.lead_time_days)
    disb_offset = max(1, sim_input.disbursement_day_offset)

    # Track daily cash paths: shape (n_paths, h)
    cash_paths = np.zeros((n_paths, h), dtype=float)
    total_revs = np.zeros(n_paths, dtype=float)
    total_profits = np.zeros(n_paths, dtype=float)
    end_inventory = np.zeros(n_paths, dtype=float)
    total_cogs_paths = np.zeros(n_paths, dtype=float)
    total_debt_service_paths = np.zeros(n_paths, dtype=float)
    operating_cash_gen_paths = np.zeros(n_paths, dtype=float)

    base_rev_arr = np.asarray(baseline_daily_revenues_inr[:h], dtype=float)
    if len(base_rev_arr) < h:
        pad_val = float(np.mean(base_rev_arr)) if len(base_rev_arr) > 0 else 0.0
        base_rev_arr = np.pad(base_rev_arr, (0, h - len(base_rev_arr)), constant_values=pad_val)

    for p in range(n_paths):
        cash = start_cash - sim_input.own_cash_contribution_inr
        inv_cost_val = opening_inventory_inr
        p_rev = 0.0
        p_cogs = 0.0
        p_profit = 0.0
        p_debt_svc = 0.0
        p_op_cash = 0.0
        stock_order_paid = False
        stock_received = False

        # Routine inventory replenishment budget (replaces sold COGS every 7 days if cash permits)
        inbound_routine_cost = 0.0
        inbound_routine_day = -1

        for d_idx in range(h):
            day_num = d_idx + 1
            # Loan disbursement timing
            disb_net = 0.0
            fee_today = 0.0
            if day_num == disb_offset and sim_input.loan_amount_inr > 0:
                disb_net = loan_sched.net_disbursed_paise / 100.0
                fee_today = loan_sched.total_fees_paise / 100.0
                cash += disb_net

            # Capex cash outflow on day 1 (does NOT reduce profit; flagged as unmodeled depreciation)
            capex_out = sim_input.capex_amount_inr if day_num == 1 else 0.0

            # Planned stock purchase payment on day 1 (or disbursement day if funded by loan)
            planned_stock_pay = 0.0
            if sim_input.stock_purchase_inr > 0 and not stock_order_paid:
                if day_num == 1 and (cash + sim_input.own_cash_contribution_inr >= sim_input.stock_purchase_inr or sim_input.loan_amount_inr == 0):
                    planned_stock_pay = sim_input.stock_purchase_inr
                    stock_order_paid = True
                    stock_delivery_day = day_num + sim_input.lead_time_days
                elif day_num == disb_offset and sim_input.loan_amount_inr > 0:
                    planned_stock_pay = sim_input.stock_purchase_inr
                    stock_order_paid = True
                    stock_delivery_day = day_num + sim_input.lead_time_days
                else:
                    stock_delivery_day = 9999
            elif not stock_order_paid:
                stock_delivery_day = 9999

            if stock_order_paid and not stock_received and day_num >= stock_delivery_day:
                inv_cost_val += sim_input.stock_purchase_inr
                stock_received = True

            # Receive routine restock
            if day_num == inbound_routine_day and inbound_routine_cost > 0:
                inv_cost_val += inbound_routine_cost
                inbound_routine_cost = 0.0
                inbound_routine_day = -1

            # Demand under closure, stress, uplift, and stochastic path
            if day_num <= sim_input.closure_days:
                demand_rev = 0.0
            else:
                demand_rev = (
                    base_rev_arr[d_idx]
                    * price_mult
                    * uplift_mult
                    * stress_dem_mult
                    * common_paths.demand_multipliers[p, d_idx]
                )
            demand_cogs = demand_rev * eff_cogs_ratio * common_paths.cost_multipliers[p, d_idx]

            # Physical inventory cap: cannot sell more COGS than available inventory
            realized_cogs = min(inv_cost_val, max(0.0, demand_cogs))
            realized_ratio = (realized_cogs / demand_cogs) if demand_cogs > 1e-6 else 1.0
            realized_rev = demand_rev * realized_ratio
            inv_cost_val = max(0.0, inv_cost_val - realized_cogs)

            # Routine replenishment check every 7 days when stock drops below 10 days of COGS
            routine_pay = 0.0
            target_buffer = max(5000.0, base_rev_arr[d_idx] * eff_cogs_ratio * 10.0)
            if day_num % 7 == 0 and inv_cost_val < target_buffer and inbound_routine_day == -1:
                order_amt = target_buffer - inv_cost_val
                if cash + realized_rev - routine_pay > order_amt * 0.4:
                    routine_pay = order_amt
                    inbound_routine_cost = order_amt
                    inbound_routine_day = day_num + lead_day

            emergency_out = sim_input.emergency_expense_inr if day_num == 3 else 0.0
            opex_today = (
                daily_fixed_cost_inr
                + extra_daily_opex
                + realized_rev * var_expense_ratio
                + common_paths.unexpected_opex_inr[p, d_idx]
                + emergency_out
            )

            ex_p, ex_i = existing_repay_by_day.get(day_num, (0.0, 0.0))
            nw_p, nw_i = new_repay_by_day.get(day_num, (0.0, 0.0))
            pr_today = ex_p + nw_p
            int_today = ex_i + nw_i

            cash = (
                cash
                + realized_rev
                - planned_stock_pay
                - routine_pay
                - opex_today
                - capex_out
                - pr_today
                - int_today
            )
            daily_net_profit = (realized_rev - realized_cogs) - opex_today - int_today - fee_today

            p_rev += realized_rev
            p_cogs += realized_cogs
            p_profit += daily_net_profit
            p_debt_svc += pr_today + int_today
            p_op_cash += realized_rev - opex_today - routine_pay
            cash_paths[p, d_idx] = cash

        total_revs[p] = p_rev
        total_cogs_paths[p] = p_cogs
        total_profits[p] = p_profit
        end_inventory[p] = inv_cost_val
        total_debt_service_paths[p] = p_debt_svc
        operating_cash_gen_paths[p] = p_op_cash

    min_cash_per_path = np.min(cash_paths, axis=1)
    end_cash_per_path = cash_paths[:, -1]

    breach_flags = min_cash_per_path < reserve
    neg_flags = min_cash_per_path < 0.0
    prob_reserve_breach = float(np.mean(breach_flags))
    prob_negative_cash = float(np.mean(neg_flags))
    shortfalls = np.maximum(0.0, reserve - min_cash_per_path)
    expected_shortfall = float(np.mean(shortfalls))

    p10_daily = np.percentile(cash_paths, 10, axis=0)
    p50_daily = np.percentile(cash_paths, 50, axis=0)
    p90_daily = np.percentile(cash_paths, 90, axis=0)

    first_breach_date = None
    for idx in range(h):
        if p10_daily[idx] < reserve:
            first_breach_date = (as_of_date + timedelta(days=idx + 1)).isoformat()
            break

    avg_debt_svc = float(np.mean(total_debt_service_paths))
    avg_op_cash = float(np.mean(operating_cash_gen_paths)) + start_cash
    repayment_coverage = round(avg_op_cash / avg_debt_svc, 2) if avg_debt_svc > 1e-6 else None

    avg_inv_end = float(np.mean(end_inventory))
    avg_inv_mid = max(1.0, (opening_inventory_inr + sim_input.stock_purchase_inr + avg_inv_end) / 2.0)
    inv_turnover = round(float(np.mean(total_cogs_paths)) / avg_inv_mid, 2)

    exp_profit = float(np.mean(total_profits))
    inc_profit = (
        round(exp_profit - baseline_expected_profit_inr, 2)
        if baseline_expected_profit_inr is not None
        else 0.0
    )

    feasibility_reasons: list[str] = []
    feasible = True
    if prob_reserve_breach > (sim_input.max_breach_prob_pct / 100.0):
        feasible = False
        feasibility_reasons.append(
            f"Simulated reserve breach probability ({prob_reserve_breach * 100:.1f}%) exceeds threshold ({sim_input.max_breach_prob_pct:.0f}%)."
        )
    if prob_negative_cash > 0.15:
        feasible = False
        feasibility_reasons.append(
            f"Negative cash shortfall probability ({prob_negative_cash * 100:.1f}%) indicates unmet funding gap."
        )
    if sim_input.own_cash_contribution_inr > start_cash:
        feasible = False
        feasibility_reasons.append("Own cash contribution exceeds current opening cash.")

    limitations = [
        "Probabilistic results depend on synthetic demand/cost assumptions and are not guaranteed.",
        "Borrowing itself does not create demand; demand uplift reflects merchant-entered assumptions.",
    ]
    if sim_input.capex_amount_inr > 0:
        limitations.append(
            "Capex outflow reduces cash immediately; accounting depreciation is not modeled in net profit."
        )

    return {
        "purpose": sim_input.purpose,
        "horizon_days": h,
        "seed": sim_input.seed,
        "n_paths": n_paths,
        "model_version": model_version,
        "operating_reserve_inr": round(reserve, 2),
        "expected_revenue_inr": round(float(np.mean(total_revs)), 2),
        "median_revenue_inr": round(float(np.median(total_revs)), 2),
        "expected_profit_inr": round(exp_profit, 2),
        "median_profit_inr": round(float(np.median(total_profits)), 2),
        "p10_profit_inr": round(float(np.percentile(total_profits, 10)), 2),
        "p50_profit_inr": round(float(np.percentile(total_profits, 50)), 2),
        "p90_profit_inr": round(float(np.percentile(total_profits, 90)), 2),
        "expected_end_cash_inr": round(float(np.mean(end_cash_per_path)), 2),
        "p10_end_cash_inr": round(float(np.percentile(end_cash_per_path, 10)), 2),
        "p50_end_cash_inr": round(float(np.percentile(end_cash_per_path, 50)), 2),
        "p90_end_cash_inr": round(float(np.percentile(end_cash_per_path, 90)), 2),
        "min_daily_cash_p10_inr": round(float(np.percentile(min_cash_per_path, 10)), 2),
        "min_daily_cash_p50_inr": round(float(np.median(min_cash_per_path)), 2),
        "prob_reserve_breach": round(prob_reserve_breach, 4),
        "prob_negative_cash": round(prob_negative_cash, 4),
        "expected_shortfall_inr": round(expected_shortfall, 2),
        "first_potential_breach_date": first_breach_date,
        "repayment_coverage_ratio": repayment_coverage,
        "inventory_turnover": inv_turnover,
        "unsold_stock_value_inr": round(avg_inv_end, 2),
        "expected_incremental_profit_inr": inc_profit,
        "remaining_debt_inr": round(remaining_existing_debt + remaining_new_debt_at_horizon, 2),
        "feasible": feasible,
        "feasibility_reasons": feasibility_reasons,
        "limitations": limitations,
        "loan_summary": {
            "loan_amount_inr": round(sim_input.loan_amount_inr, 2),
            "tenure_months": sim_input.tenure_months if sim_input.loan_amount_inr > 0 else 0,
            "annual_interest_pct": sim_input.annual_interest_pct,
            "origination_fee_inr": round(loan_sched.total_fees_paise / 100.0, 2),
            "net_disbursed_inr": round(loan_sched.net_disbursed_paise / 100.0, 2),
            "monthly_emi_inr": round(loan_sched.monthly_emi_paise / 100.0, 2),
            "total_interest_inr": round(loan_sched.total_interest_paise / 100.0, 2),
            "total_repayment_inr": round(loan_sched.total_repayment_paise / 100.0, 2),
            "effective_annual_apr_pct": loan_sched.effective_annual_apr_pct,
            "illustrative_disclaimer": "Illustrative terms only — not a lender-issued KFS, credit score, or loan approval.",
            "schedule": [
                {
                    "installment_no": r.installment_no,
                    "due_date": r.due_date.isoformat(),
                    "emi_inr": round(r.emi_paise / 100.0, 2),
                    "principal_inr": round(r.principal_paise / 100.0, 2),
                    "interest_inr": round(r.interest_paise / 100.0, 2),
                    "closing_balance_inr": round(r.closing_balance_paise / 100.0, 2),
                }
                for r in loan_sched.rows
            ],
        },
        "daily_fan": [
            {
                "date": (as_of_date + timedelta(days=i + 1)).isoformat(),
                "p10_cash_inr": round(float(p10_daily[i]), 2),
                "p50_cash_inr": round(float(p50_daily[i]), 2),
                "p90_cash_inr": round(float(p90_daily[i]), 2),
                "reserve_inr": round(reserve, 2),
            }
            for i in range(h)
        ],
    }
