"""Transparent grid-search credit & working-capital optimizer + stress-test presets."""

from __future__ import annotations

from datetime import date

from app.finance.simulation import CommonRandomPaths, simulate_scenario
from app.schemas import SimulationInput

STRESS_PRESETS: dict[str, dict[str, float | int | str]] = {
    "demand_drop_30": {
        "label": "30% Demand Drop",
        "demand_stress_pct": -30.0,
        "supplier_cost_stress_pct": 0.0,
        "closure_days": 0,
        "emergency_expense_inr": 0.0,
    },
    "supplier_cost_15": {
        "label": "15% Supplier Cost Surge",
        "demand_stress_pct": 0.0,
        "supplier_cost_stress_pct": 15.0,
        "closure_days": 0,
        "emergency_expense_inr": 0.0,
    },
    "closure_7d": {
        "label": "7-Day Shop Closure",
        "demand_stress_pct": 0.0,
        "supplier_cost_stress_pct": 0.0,
        "closure_days": 7,
        "emergency_expense_inr": 0.0,
    },
    "emergency_20k": {
        "label": "INR 20,000 Emergency Expense",
        "demand_stress_pct": 0.0,
        "supplier_cost_stress_pct": 0.0,
        "closure_days": 0,
        "emergency_expense_inr": 20_000.0,
    },
    "festival_surge_35": {
        "label": "35% Festival Demand Surge",
        "demand_stress_pct": 35.0,
        "supplier_cost_stress_pct": 0.0,
        "closure_days": 0,
        "emergency_expense_inr": 0.0,
    },
    "combined_adverse": {
        "label": "Combined Stress (-20% Demand + 10% Cost + INR 15k Shock)",
        "demand_stress_pct": -20.0,
        "supplier_cost_stress_pct": 10.0,
        "closure_days": 0,
        "emergency_expense_inr": 15_000.0,
    },
}


def compare_funding_options(
    *,
    requested: SimulationInput,
    as_of_date: date,
    opening_cash_inr: float,
    opening_inventory_inr: float,
    opening_debt_inr: float,
    default_reserve_inr: float,
    daily_fixed_cost_inr: float,
    cogs_ratio: float,
    var_expense_ratio: float,
    baseline_daily_revenues_inr: list[float],
    existing_repayments: list[tuple[date, int, int]],
    common_paths: CommonRandomPaths,
    model_version: str,
) -> dict[str, object]:
    """Compare No Action, Self-Funded, Smaller Loan, Requested Loan, and Grid-Optimized plan."""
    shared_kwargs = {
        "as_of_date": as_of_date,
        "opening_cash_inr": opening_cash_inr,
        "opening_inventory_inr": opening_inventory_inr,
        "opening_debt_inr": opening_debt_inr,
        "default_reserve_inr": default_reserve_inr,
        "daily_fixed_cost_inr": daily_fixed_cost_inr,
        "cogs_ratio": cogs_ratio,
        "var_expense_ratio": var_expense_ratio,
        "baseline_daily_revenues_inr": baseline_daily_revenues_inr,
        "existing_repayments": existing_repayments,
        "common_paths": common_paths,
        "model_version": model_version,
    }

    no_action_in = requested.model_copy(
        update={
            "stock_purchase_inr": 0.0,
            "capex_amount_inr": 0.0,
            "loan_amount_inr": 0.0,
            "own_cash_contribution_inr": 0.0,
            "demand_uplift_pct": 0.0,
            "extra_monthly_opex_inr": 0.0,
        }
    )
    no_action_res = simulate_scenario(sim_input=no_action_in, **shared_kwargs)
    base_profit = float(no_action_res["expected_profit_inr"])

    self_funded_in = requested.model_copy(
        update={
            "loan_amount_inr": 0.0,
            "own_cash_contribution_inr": 0.0,
        }
    )
    self_funded_res = simulate_scenario(
        sim_input=self_funded_in, baseline_expected_profit_inr=base_profit, **shared_kwargs
    )

    smaller_amt = round(max(0.0, requested.loan_amount_inr * 0.5) / 2500.0) * 2500.0
    smaller_in = requested.model_copy(update={"loan_amount_inr": smaller_amt})
    smaller_res = simulate_scenario(
        sim_input=smaller_in, baseline_expected_profit_inr=base_profit, **shared_kwargs
    )

    requested_res = simulate_scenario(
        sim_input=requested, baseline_expected_profit_inr=base_profit, **shared_kwargs
    )

    # Transparent grid search over loan amounts in INR 5,000 steps (0 to max(requested, 100k))
    max_grid_loan = max(requested.loan_amount_inr, requested.stock_purchase_inr, 60_000.0)
    step = 5_000.0
    candidates: list[dict] = []
    loan_amt = 0.0
    while loan_amt <= min(max_grid_loan, 250_000.0):
        cand_in = requested.model_copy(update={"loan_amount_inr": loan_amt})
        res = simulate_scenario(
            sim_input=cand_in, baseline_expected_profit_inr=base_profit, **shared_kwargs
        )
        # Utility = E[incremental_profit] - 1.5 * E[shortfall] - tiny debt tie-breaker (0.01 * loan)
        utility = (
            float(res["expected_incremental_profit_inr"])
            - 1.5 * float(res["expected_shortfall_inr"])
            - 0.01 * loan_amt
        )
        candidates.append(
            {
                "loan_amount_inr": loan_amt,
                "tenure_months": requested.tenure_months if loan_amt > 0 else 0,
                "utility_score": round(utility, 2),
                "result": res,
            }
        )
        loan_amt += step

    feasible_cands = [c for c in candidates if c["result"]["feasible"]]
    if feasible_cands:
        best = max(feasible_cands, key=lambda c: c["utility_score"])
        # Prefer zero debt if zero-debt option achieves >= 95% of best feasible utility
        zero_cand = next((c for c in feasible_cands if c["loan_amount_inr"] == 0.0), None)
        if zero_cand and zero_cand["utility_score"] >= 0.95 * best["utility_score"]:
            best = zero_cand
        optimized_res = best["result"]
        recommendation_status = "no_loan_recommended" if best["loan_amount_inr"] == 0.0 else "optimized_plan_found"
        recommendation_reason = (
            "Self-funded / zero-loan option keeps reserve breach risk within policy and delivers comparable net profit without debt cost."
            if best["loan_amount_inr"] == 0.0
            else f"Loan of INR {best['loan_amount_inr']:,.0f} maximizes risk-adjusted incremental profit while keeping reserve breach probability <= {requested.max_breach_prob_pct:.0f}%."
        )
    else:
        best = min(candidates, key=lambda c: (c["result"]["prob_reserve_breach"], c["result"]["expected_shortfall_inr"]))
        optimized_res = best["result"]
        recommendation_status = "abstained_no_feasible_plan"
        recommendation_reason = (
            "No tested funding plan meets the configured cash-reserve breach threshold. "
            "Reduce planned spend/uplift assumptions or build cash buffer before borrowing."
        )

    options = [
        {"option_key": "no_action", "label": "No Action (Baseline)", "result": no_action_res},
        {"option_key": "self_funded", "label": "Self-Funded (Zero Loan)", "result": self_funded_res},
        {"option_key": "smaller_loan", "label": f"Smaller Loan (INR {smaller_amt:,.0f})", "result": smaller_res},
        {"option_key": "requested_loan", "label": f"Requested Loan (INR {requested.loan_amount_inr:,.0f})", "result": requested_res},
        {"option_key": "optimized", "label": f"Optimized Plan (INR {best['loan_amount_inr']:,.0f})", "result": optimized_res},
    ]

    return {
        "recommendation_status": recommendation_status,
        "recommendation_reason": recommendation_reason,
        "ranking_formula_disclosure": (
            "Utility = Expected Incremental Profit - 1.5 * Expected Reserve Shortfall - 0.01 * Loan Principal; "
            "subject to simulated P(reserve breach) <= user threshold. No commission weighting."
        ),
        "options": options,
        "pareto_grid": [
            {
                "loan_amount_inr": c["loan_amount_inr"],
                "expected_incremental_profit_inr": c["result"]["expected_incremental_profit_inr"],
                "prob_reserve_breach": c["result"]["prob_reserve_breach"],
                "expected_shortfall_inr": c["result"]["expected_shortfall_inr"],
                "feasible": c["result"]["feasible"],
                "utility_score": c["utility_score"],
            }
            for c in candidates
        ],
    }
