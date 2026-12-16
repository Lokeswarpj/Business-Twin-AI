"""Tests for Monte Carlo simulation, optimization, stress tests, and zero-network mock lender."""

from __future__ import annotations

import socket
from datetime import date

import pytest

from app.finance.optimizer import compare_funding_options
from app.finance.simulation import generate_common_paths, simulate_scenario
from app.schemas import SimulationInput
from app.services.lending_provider import MockLendingOfferProvider


def _base_kwargs() -> dict:
    return {
        "as_of_date": date(2026, 12, 15),
        "opening_cash_inr": 80_000.0,
        "opening_inventory_inr": 90_000.0,
        "opening_debt_inr": 0.0,
        "default_reserve_inr": 35_000.0,
        "daily_fixed_cost_inr": 1_200.0,
        "cogs_ratio": 0.72,
        "var_expense_ratio": 0.035,
        "baseline_daily_revenues_inr": [12_000.0] * 90,
        "existing_repayments": [],
        "model_version": "test-sim-v1",
    }


def test_fixed_seed_reproducibility_and_zero_shock_determinism() -> None:
    p1 = generate_common_paths(n_paths=100, horizon_days=60, seed=42)
    p2 = generate_common_paths(n_paths=100, horizon_days=60, seed=42)
    assert (p1.demand_multipliers == p2.demand_multipliers).all()
    assert (p1.cost_multipliers == p2.cost_multipliers).all()

    zero_paths = generate_common_paths(n_paths=50, horizon_days=30, seed=1, zero_shock=True)
    sim_in = SimulationInput(horizon_days=30, stock_purchase_inr=0, loan_amount_inr=0, n_paths=50)
    res = simulate_scenario(sim_input=sim_in, common_paths=zero_paths, **_base_kwargs())
    # Zero shock -> all paths identical so P10 == P50 == P90
    assert res["p10_end_cash_inr"] == res["p50_end_cash_inr"] == res["p90_end_cash_inr"]
    assert res["p10_profit_inr"] == res["p50_profit_inr"] == res["p90_profit_inr"]


def test_breach_probability_exact_zero_and_one_boundaries() -> None:
    zero_paths = generate_common_paths(n_paths=50, horizon_days=30, seed=1, zero_shock=True)
    kw = _base_kwargs()
    # Huge reserve -> guaranteed breach (prob == 1.0)
    res_all_breach = simulate_scenario(
        sim_input=SimulationInput(
            horizon_days=30, stock_purchase_inr=0, loan_amount_inr=0, operating_reserve_inr=5_000_000.0, n_paths=50
        ),
        common_paths=zero_paths,
        **kw,
    )
    assert res_all_breach["prob_reserve_breach"] == 1.0

    # Zero reserve with strong cash -> guaranteed no breach (prob == 0.0)
    res_no_breach = simulate_scenario(
        sim_input=SimulationInput(
            horizon_days=30, stock_purchase_inr=0, loan_amount_inr=0, operating_reserve_inr=0.0, n_paths=50
        ),
        common_paths=zero_paths,
        **kw,
    )
    assert res_no_breach["prob_reserve_breach"] == 0.0
    assert res_no_breach["prob_negative_cash"] == 0.0


def test_demand_drop_increases_risk_and_oversized_loan_increases_obligations() -> None:
    paths = generate_common_paths(n_paths=200, horizon_days=60, seed=99)
    kw = _base_kwargs()
    kw["opening_cash_inr"] = 40_000.0

    normal = simulate_scenario(
        sim_input=SimulationInput(horizon_days=60, stock_purchase_inr=0, loan_amount_inr=0, n_paths=200),
        common_paths=paths,
        **kw,
    )
    stressed = simulate_scenario(
        sim_input=SimulationInput(
            horizon_days=60, stock_purchase_inr=0, loan_amount_inr=0, demand_stress_pct=-40.0, n_paths=200
        ),
        common_paths=paths,
        **kw,
    )
    assert stressed["prob_reserve_breach"] >= normal["prob_reserve_breach"]
    assert stressed["expected_profit_inr"] < normal["expected_profit_inr"]

    small_loan = simulate_scenario(
        sim_input=SimulationInput(horizon_days=60, stock_purchase_inr=20_000, loan_amount_inr=20_000, n_paths=200),
        common_paths=paths,
        **kw,
    )
    huge_loan = simulate_scenario(
        sim_input=SimulationInput(horizon_days=60, stock_purchase_inr=20_000, loan_amount_inr=200_000, n_paths=200),
        common_paths=paths,
        **kw,
    )
    assert huge_loan["loan_summary"]["total_repayment_inr"] > small_loan["loan_summary"]["total_repayment_inr"]
    assert huge_loan["remaining_debt_inr"] > small_loan["remaining_debt_inr"]


def test_optimizer_prefers_debt_free_and_abstains_when_infeasible() -> None:
    paths = generate_common_paths(n_paths=150, horizon_days=60, seed=7)
    kw = _base_kwargs()
    # Rich cash and modest stock purchase -> zero-loan wins
    kw["opening_cash_inr"] = 250_000.0
    comp = compare_funding_options(
        requested=SimulationInput(
            horizon_days=60, stock_purchase_inr=20_000, loan_amount_inr=50_000, demand_uplift_pct=5.0, n_paths=150
        ),
        common_paths=paths,
        **kw,
    )
    assert comp["recommendation_status"] == "no_loan_recommended"

    # Impossible reserve threshold -> abstains cleanly
    kw_bad = _base_kwargs()
    kw_bad["opening_cash_inr"] = 5_000.0
    kw_bad["default_reserve_inr"] = 900_000.0
    comp_abstain = compare_funding_options(
        requested=SimulationInput(
            horizon_days=60, stock_purchase_inr=50_000, loan_amount_inr=50_000, n_paths=150
        ),
        common_paths=paths,
        **kw_bad,
    )
    assert comp_abstain["recommendation_status"] == "abstained_no_feasible_plan"


def test_mock_lender_makes_zero_outbound_network_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_socket(*_args, **_kwargs):
        raise AssertionError("Outbound network socket call attempted!")

    monkeypatch.setattr(socket, "create_connection", fail_socket)
    provider = MockLendingOfferProvider()
    offers = provider.list_illustrative_offers(
        requested_amount_inr=50_000.0, tenure_months=6, disbursed_date=date(2026, 12, 15)
    )
    assert len(offers) >= 2
    assert all(o["is_simulated_fictional"] is True for o in offers)
