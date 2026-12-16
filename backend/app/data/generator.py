"""Deterministic 60-merchant, 400-day bottom-up synthetic dataset generator.

All amounts are integer paise. Daily sales, COGS, inventory lots, expenses,
purchases, loan repayments, and daily cash snapshots reconcile to the paisa.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from app.finance.loans import build_amortization_schedule

FESTIVAL_DATES: dict[str, float] = {
    # 2025 Diwali / year-end & 2026 Indian festival demand multipliers
    "2025-11-12": 1.35,
    "2025-11-13": 1.30,
    "2025-12-25": 1.22,
    "2025-12-31": 1.25,
    "2026-01-14": 1.28,  # Makar Sankranti / Pongal
    "2026-01-15": 1.30,
    "2026-03-04": 1.22,  # Holi
    "2026-03-19": 1.28,  # Ugadi / Gudi Padwa
    "2026-03-31": 1.20,  # Eid window
    "2026-08-15": 1.18,
    "2026-09-14": 1.26,  # Ganesh Chaturthi
    "2026-10-19": 1.35,  # Dussehra
    "2026-10-20": 1.40,
    "2026-11-06": 1.42,  # Diwali window
    "2026-11-07": 1.48,
    "2026-11-08": 1.52,
    "2026-11-09": 1.35,
    "2026-12-12": 1.18,
    "2026-12-13": 1.20,
}

CATEGORY_SKUS: dict[str, list[tuple[str, str, int, int, int, int, int, int]]] = {
    # (sku_code, name, unit_price_paise, unit_cost_paise, init_stock, reorder_pt, safety_stock, lead_days)
    "kirana": [
        ("KIR-RICE25", "Sona Masoori Rice 25kg", 135000, 112000, 40, 14, 8, 3),
        ("KIR-OIL1L", "Refined Sunflower Oil 1L", 14500, 12200, 120, 40, 20, 2),
        ("KIR-DAL1K", "Toor Dal Premium 1kg", 16800, 13600, 95, 32, 16, 2),
        ("KIR-ATTA10", "Whole Wheat Atta 10kg", 46000, 38500, 60, 22, 10, 3),
        ("KIR-COF500", "Filter Coffee Blend 500g", 28000, 21500, 55, 18, 9, 3),
    ],
    "restaurant": [
        ("RES-THALI", "South Indian Meals Thali", 14000, 7400, 140, 55, 25, 1),
        ("RES-DOSA", "Butter Masala Dosa", 9500, 4400, 180, 65, 30, 1),
        ("RES-KAAPI", "Filter Kaapi Cup", 3500, 1300, 260, 90, 40, 1),
        ("RES-BIRY", "Veg Dum Biryani Parcel", 19000, 9800, 90, 35, 18, 1),
        ("RES-TRAY", "Mini Office Catering Tray", 95000, 54000, 24, 8, 4, 2),
    ],
    "clothing": [
        ("CLO-KURTA", "Handloom Cotton Kurta", 89900, 51000, 65, 22, 10, 5),
        ("CLO-DENIM", "Everyday Stretch Denim", 129900, 74000, 50, 18, 8, 6),
        ("CLO-SAREE", "Festive Silk-Blend Saree", 249900, 148000, 30, 10, 5, 7),
        ("CLO-KIDS", "Kids Festive Set", 79900, 43000, 55, 20, 9, 5),
        ("CLO-SHIRT", "Linen Casual Shirt", 99900, 56000, 60, 22, 10, 5),
    ],
}

HERO_MERCHANTS = [
    {
        "id": "lakshmi_kirana",
        "slug": "lakshmi-kirana",
        "name": "Lakshmi Kirana",
        "category": "kirana",
        "city": "Bengaluru",
        "owner": "demo_owner",
        "reserve_paise": 3_500_000,      # INR 35,000
        "opening_cash_paise": 9_500_000, # INR 95,000
        "rent_paise": 1_800_000,         # INR 18,000 / mo
        "wages_paise": 2_200_000,        # INR 22,000 / mo
        "utilities_paise": 350_000,      # INR 3,500 / mo
        "loan_principal_paise": 2_500_000, # INR 25,000 active loan
        "loan_rate_bps": 1600,
        "loan_tenure_months": 6,
        "scale": 1.05,
    },
    {
        "id": "namma_meals",
        "slug": "namma-meals",
        "name": "Namma Meals",
        "category": "restaurant",
        "city": "Mysuru",
        "owner": "demo_owner",
        "reserve_paise": 4_500_000,      # INR 45,000
        "opening_cash_paise": 11_000_000,# INR 1,10,000
        "rent_paise": 2_600_000,         # INR 26,000 / mo
        "wages_paise": 3_800_000,        # INR 38,000 / mo
        "utilities_paise": 650_000,      # INR 6,500 / mo
        "loan_principal_paise": 4_000_000, # INR 40,000 active loan
        "loan_rate_bps": 1750,
        "loan_tenure_months": 9,
        "scale": 1.15,
    },
    {
        "id": "city_threads",
        "slug": "city-threads",
        "name": "City Threads",
        "category": "clothing",
        "city": "Bengaluru",
        "owner": "demo_owner",
        "reserve_paise": 6_000_000,      # INR 60,000
        "opening_cash_paise": 16_000_000,# INR 1,60,000
        "rent_paise": 3_200_000,         # INR 32,000 / mo
        "wages_paise": 3_000_000,        # INR 30,000 / mo
        "utilities_paise": 450_000,      # INR 4,500 / mo
        "loan_principal_paise": 8_000_000, # INR 80,000 active loan
        "loan_rate_bps": 1650,
        "loan_tenure_months": 12,
        "scale": 1.0,
    },
    {
        "id": "kaveri_groceries",
        "slug": "kaveri-groceries",
        "name": "Kaveri Groceries",
        "category": "kirana",
        "city": "Hubballi",
        "owner": "demo_isolated",
        "reserve_paise": 3_000_000,
        "opening_cash_paise": 8_500_000,
        "rent_paise": 1_500_000,
        "wages_paise": 1_800_000,
        "utilities_paise": 300_000,
        "loan_principal_paise": 0,
        "loan_rate_bps": 0,
        "loan_tenure_months": 0,
        "scale": 0.92,
    },
]

CITIES = ["Bengaluru", "Mysuru", "Hubballi", "Mangaluru", "Belagavi", "Tumakuru", "Pune", "Jaipur"]


@dataclass
class GeneratedDataset:
    merchants: list[dict]
    products: list[dict]
    inventory_lots: list[dict]
    daily_sales: list[dict]
    expenses: list[dict]
    purchases: list[dict]
    loans: list[dict]
    loan_repayments: list[dict]
    snapshots: list[dict]


def _festival_multiplier(day: date) -> float:
    return FESTIVAL_DATES.get(day.isoformat(), 1.0)


def generate_synthetic_dataset(
    *, seed: int = 20261215, as_of_date: str = "2026-12-15", total_merchants: int = 60, days: int = 400
) -> GeneratedDataset:
    """Generate a reproducible bottom-up multi-merchant synthetic dataset."""
    rng = np.random.default_rng(seed)
    end_day = date.fromisoformat(as_of_date)
    start_day = end_day - timedelta(days=days - 1)
    now_ts = f"{as_of_date}T09:00:00+05:30"

    merchant_specs = list(HERO_MERCHANTS)
    categories = ["kirana", "restaurant", "clothing"]
    for idx in range(len(HERO_MERCHANTS), total_merchants):
        cat = categories[idx % 3]
        city = CITIES[idx % len(CITIES)]
        scale = float(rng.uniform(0.65, 1.35))
        rent = int(round(rng.integers(12, 35) * 100_000))
        wages = int(round(rng.integers(15, 42) * 100_000))
        utilities = int(round(rng.integers(25, 70) * 10_000))
        has_loan = (idx % 3) != 0
        loan_p = int(rng.choice([2_000_000, 3_500_000, 5_000_000, 7_500_000])) if has_loan else 0
        merchant_specs.append(
            {
                "id": f"sim_merchant_{idx:03d}",
                "slug": f"sim-merchant-{idx:03d}",
                "name": f"{city} {cat.title()} #{idx:02d}",
                "category": cat,
                "city": city,
                "owner": "sim_pool",
                "reserve_paise": int(round(rng.integers(25, 65) * 100_000)),
                "opening_cash_paise": int(round(rng.integers(75, 180) * 100_000)),
                "rent_paise": rent,
                "wages_paise": wages,
                "utilities_paise": utilities,
                "loan_principal_paise": loan_p,
                "loan_rate_bps": int(rng.choice([1500, 1650, 1800])) if has_loan else 0,
                "loan_tenure_months": int(rng.choice([6, 9, 12])) if has_loan else 0,
                "scale": scale,
            }
        )

    all_merchants: list[dict] = []
    all_products: list[dict] = []
    all_lots: list[dict] = []
    all_sales: list[dict] = []
    all_expenses: list[dict] = []
    all_purchases: list[dict] = []
    all_loans: list[dict] = []
    all_repayments: list[dict] = []
    all_snapshots: list[dict] = []

    for m_idx, spec in enumerate(merchant_specs):
        m_id = spec["id"]
        cat = spec["category"]
        scale = spec["scale"]
        sku_defs = CATEGORY_SKUS[cat]

        sku_states = []
        for s_idx, (sku_code, name, price_p, cost_p, init_stock, reorder_pt, safety_stock, lead_days) in enumerate(sku_defs):
            p_id = f"{m_id}_sku_{s_idx + 1}"
            price_adj = int(round(price_p * rng.uniform(0.96, 1.04) / 100.0)) * 100
            cost_adj = int(round(cost_p * rng.uniform(0.96, 1.04) / 100.0)) * 100
            init_qty = max(10, int(round(init_stock * scale)))
            sku_states.append(
                {
                    "id": p_id,
                    "sku_code": sku_code,
                    "name": name,
                    "category": cat,
                    "price_paise": price_adj,
                    "cost_paise": cost_adj,
                    "stock": init_qty,
                    "reorder_pt": max(4, int(round(reorder_pt * scale))),
                    "safety_stock": max(2, int(round(safety_stock * scale))),
                    "lead_days": lead_days,
                    "base_daily_demand": max(1.2, (init_qty / 14.0)),
                }
            )
            all_lots.append(
                {
                    "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{m_id}:{p_id}:init")),
                    "merchant_id": m_id,
                    "product_id": p_id,
                    "event_date": start_day.isoformat(),
                    "event_type": "initial",
                    "quantity_delta": init_qty,
                    "unit_cost_paise": cost_adj,
                    "provenance": "synthetic",
                    "note": "Initial synthetic opening inventory",
                    "created_at": now_ts,
                }
            )

        # Existing loan disbursed ~90 days into history so both historical repayments and upcoming EMIs exist
        loan_disb_day = start_day + timedelta(days=250)
        repay_by_day: dict[str, tuple[int, int]] = {}
        disb_by_day: dict[str, tuple[int, int]] = {}
        if spec["loan_principal_paise"] > 0:
            fee_paise = int(round(spec["loan_principal_paise"] * 0.015))
            sched = build_amortization_schedule(
                principal_paise=spec["loan_principal_paise"],
                annual_rate_bps=spec["loan_rate_bps"],
                tenure_months=spec["loan_tenure_months"],
                origination_fee_paise=fee_paise,
                disbursed_date=loan_disb_day,
            )
            loan_id = f"{m_id}_loan_1"
            all_loans.append(
                {
                    "id": loan_id,
                    "merchant_id": m_id,
                    "lender_name": "Sahyadri Microfin NBFC (Simulated)",
                    "purpose": "Working capital stock cycle",
                    "principal_paise": spec["loan_principal_paise"],
                    "annual_rate_bps": spec["loan_rate_bps"],
                    "tenure_months": spec["loan_tenure_months"],
                    "origination_fee_paise": fee_paise,
                    "disbursed_date": loan_disb_day.isoformat(),
                    "status": "active",
                    "provenance": "synthetic",
                    "created_at": now_ts,
                }
            )
            disb_by_day[loan_disb_day.isoformat()] = (spec["loan_principal_paise"], fee_paise)
            for rp in sched.rows:
                due_s = rp.due_date.isoformat()
                paid = rp.due_date <= end_day
                all_repayments.append(
                    {
                        "id": f"{loan_id}_inst_{rp.installment_no}",
                        "loan_id": loan_id,
                        "merchant_id": m_id,
                        "installment_no": rp.installment_no,
                        "due_date": due_s,
                        "emi_paise": rp.emi_paise,
                        "principal_paise": rp.principal_paise,
                        "interest_paise": rp.interest_paise,
                        "closing_balance_paise": rp.closing_balance_paise,
                        "paid_paise": rp.emi_paise if paid else 0,
                        "status": "paid" if paid else "scheduled",
                    }
                )
                if paid:
                    repay_by_day[due_s] = (rp.principal_paise, rp.interest_paise)

        pending_deliveries: dict[str, list[tuple[int, int, int]]] = {}
        cash = int(spec["opening_cash_paise"])
        debt = 0
        upi_share = {"kirana": 0.56, "restaurant": 0.64, "clothing": 0.48}[cat]

        for d_idx in range(days):
            cur = start_day + timedelta(days=d_idx)
            ds = cur.isoformat()
            dow = cur.weekday()
            weekend_mult = 1.18 if dow in (5, 6) else (0.94 if dow == 1 else 1.0)
            salary_week_mult = 1.10 if cur.day <= 7 else 1.0
            seasonal_wave = 1.0 + 0.08 * math.sin(2.0 * math.pi * d_idx / 90.0)
            fest_mult = _festival_multiplier(cur)
            # Occasional realistic demand shock
            shock = 0.72 if rng.random() < 0.025 else float(rng.normal(1.0, 0.09))
            shock = max(0.55, min(1.45, shock))

            # Receive scheduled purchase deliveries
            for sku_idx, qty_rec, rec_cost in pending_deliveries.get(ds, []):
                sku_states[sku_idx]["stock"] += qty_rec
                all_lots.append(
                    {
                        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{m_id}:{ds}:{sku_idx}:rec")),
                        "merchant_id": m_id,
                        "product_id": sku_states[sku_idx]["id"],
                        "event_date": ds,
                        "event_type": "restock",
                        "quantity_delta": qty_rec,
                        "unit_cost_paise": rec_cost,
                        "provenance": "synthetic",
                        "note": "Supplier restock received",
                        "created_at": now_ts,
                    }
                )

            day_rev = 0
            day_cogs = 0
            # Simulate SKU sales
            for sku_idx, sk in enumerate(sku_states):
                lam = max(0.3, sk["base_daily_demand"] * weekend_mult * salary_week_mult * seasonal_wave * fest_mult * shock)
                dem_units = int(rng.poisson(lam))
                sold_units = min(sk["stock"], dem_units)
                stockout = max(0, dem_units - sold_units)
                sk["stock"] -= sold_units

                rev = sold_units * sk["price_paise"]
                cogs = sold_units * sk["cost_paise"]
                day_rev += rev
                day_cogs += cogs

                # Split realized sales across UPI/cash/card while keeping totals exact
                upi_u = int(round(sold_units * upi_share))
                cash_u = int(round(sold_units * (1.0 - upi_share) * 0.8))
                card_u = max(0, sold_units - upi_u - cash_u)
                if upi_u + cash_u + card_u != sold_units:
                    upi_u = max(0, sold_units - cash_u - card_u)

                for ch_idx, (ch_name, ch_units, ch_stockout) in enumerate(
                    [("upi", upi_u, stockout), ("cash", cash_u, 0), ("card", card_u, 0)]
                ):
                    if ch_units == 0 and ch_stockout == 0 and ch_idx > 0:
                        continue
                    all_sales.append(
                        {
                            "id": f"{m_id}_{ds}_{sku_idx}_{ch_name}",
                            "merchant_id": m_id,
                            "product_id": sk["id"],
                            "sale_date": ds,
                            "channel": ch_name,
                            "units_sold": ch_units,
                            "unit_price_paise": sk["price_paise"],
                            "unit_cost_paise": sk["cost_paise"],
                            "revenue_paise": ch_units * sk["price_paise"],
                            "cogs_paise": ch_units * sk["cost_paise"],
                            "stockout_units": ch_stockout,
                            "is_closed_day": 0,
                            "provenance": "synthetic",
                            "import_batch_id": None,
                            "created_at": now_ts,
                        }
                    )

            # Reorder check after sales (only place if none already inbound)
            supplier_paid_today = 0
            for sku_idx, sk in enumerate(sku_states):
                already_inbound = any(
                    s_i == sku_idx
                    for dt_k, items in pending_deliveries.items()
                    if dt_k > ds
                    for (s_i, _, _) in items
                )
                if sk["stock"] <= sk["reorder_pt"] and not already_inbound:
                    order_qty = max(6, int(round(sk["base_daily_demand"] * 12)))
                    order_cost = order_qty * sk["cost_paise"]
                    # Pay supplier when cash covers order; otherwise defer 1 day or order half lot
                    if cash + day_rev - supplier_paid_today >= order_cost:
                        rec_date = (cur + timedelta(days=sk["lead_days"])).isoformat()
                        pending_deliveries.setdefault(rec_date, []).append((sku_idx, order_qty, sk["cost_paise"]))
                        supplier_paid_today += order_cost
                        all_purchases.append(
                            {
                                "id": f"{m_id}_po_{ds}_{sku_idx}",
                                "merchant_id": m_id,
                                "product_id": sk["id"],
                                "order_date": ds,
                                "received_date": rec_date,
                                "units_ordered": order_qty,
                                "unit_cost_paise": sk["cost_paise"],
                                "total_cost_paise": order_cost,
                                "paid_paise": order_cost,
                                "provenance": "synthetic",
                                "created_at": now_ts,
                            }
                        )

            # Expenses: fixed scheduled + daily variable
            opex_today = 0
            if cur.day == 1:
                amt = spec["rent_paise"]
                opex_today += amt
                all_expenses.append(
                    {
                        "id": f"{m_id}_exp_{ds}_rent",
                        "merchant_id": m_id,
                        "expense_date": ds,
                        "category": "rent",
                        "amount_paise": amt,
                        "is_fixed": 1,
                        "is_capex": 0,
                        "provenance": "synthetic",
                        "import_batch_id": None,
                        "note": "Monthly shop rent",
                        "created_at": now_ts,
                    }
                )
            if cur.day == 5:
                amt = spec["wages_paise"]
                opex_today += amt
                all_expenses.append(
                    {
                        "id": f"{m_id}_exp_{ds}_wages",
                        "merchant_id": m_id,
                        "expense_date": ds,
                        "category": "wages",
                        "amount_paise": amt,
                        "is_fixed": 1,
                        "is_capex": 0,
                        "provenance": "synthetic",
                        "import_batch_id": None,
                        "note": "Monthly staff wages",
                        "created_at": now_ts,
                    }
                )
            if cur.day == 10:
                amt = spec["utilities_paise"]
                opex_today += amt
                all_expenses.append(
                    {
                        "id": f"{m_id}_exp_{ds}_util",
                        "merchant_id": m_id,
                        "expense_date": ds,
                        "category": "utilities",
                        "amount_paise": amt,
                        "is_fixed": 1,
                        "is_capex": 0,
                        "provenance": "synthetic",
                        "import_batch_id": None,
                        "note": "Monthly electricity & internet",
                        "created_at": now_ts,
                    }
                )
            var_amt = max(5_000, int(round(day_rev * 0.035 / 100.0)) * 100)
            opex_today += var_amt
            all_expenses.append(
                {
                    "id": f"{m_id}_exp_{ds}_var",
                    "merchant_id": m_id,
                    "expense_date": ds,
                    "category": "supplies",
                    "amount_paise": var_amt,
                    "is_fixed": 0,
                    "is_capex": 0,
                    "provenance": "synthetic",
                    "import_batch_id": None,
                    "note": "Daily packaging & local transport",
                    "created_at": now_ts,
                }
            )

            disb_p, disb_fee = disb_by_day.get(ds, (0, 0))
            rep_p, rep_i = repay_by_day.get(ds, (0, 0))

            opening_cash = cash
            closing_cash = (
                opening_cash
                + day_rev
                + disb_p
                - supplier_paid_today
                - opex_today
                - rep_p
                - rep_i
                - disb_fee
            )
            debt = max(0, debt + disb_p - rep_p)
            inv_val = sum(sk["stock"] * sk["cost_paise"] for sk in sku_states)
            gross_profit = day_rev - day_cogs
            net_profit = gross_profit - opex_today - rep_i - disb_fee

            all_snapshots.append(
                {
                    "id": f"{m_id}_snap_{ds}",
                    "merchant_id": m_id,
                    "snapshot_date": ds,
                    "opening_cash_paise": opening_cash,
                    "collected_sales_paise": day_rev,
                    "loan_disbursements_paise": disb_p,
                    "supplier_payments_paise": supplier_paid_today,
                    "paid_operating_expenses_paise": opex_today,
                    "principal_repayments_paise": rep_p,
                    "interest_paid_paise": rep_i,
                    "paid_fees_paise": disb_fee,
                    "closing_cash_paise": closing_cash,
                    "revenue_paise": day_rev,
                    "cogs_paise": day_cogs,
                    "gross_profit_paise": gross_profit,
                    "net_profit_paise": net_profit,
                    "inventory_value_paise": inv_val,
                    "outstanding_debt_paise": debt,
                    "provenance": "synthetic",
                }
            )
            cash = closing_cash

        for sk in sku_states:
            all_products.append(
                {
                    "id": sk["id"],
                    "merchant_id": m_id,
                    "sku_code": sk["sku_code"],
                    "name": sk["name"],
                    "category": sk["category"],
                    "unit_price_paise": sk["price_paise"],
                    "unit_cost_paise": sk["cost_paise"],
                    "current_stock_units": sk["stock"],
                    "reorder_point_units": sk["reorder_pt"],
                    "safety_stock_units": sk["safety_stock"],
                    "lead_time_days": sk["lead_days"],
                    "provenance": "synthetic",
                    "created_at": now_ts,
                }
            )

        monthly_fixed = spec["rent_paise"] + spec["wages_paise"] + spec["utilities_paise"]
        all_merchants.append(
            {
                "id": m_id,
                "slug": spec["slug"],
                "name": spec["name"],
                "category": cat,
                "city": spec["city"],
                "currency": "INR",
                "timezone": "Asia/Kolkata",
                "operating_reserve_paise": spec["reserve_paise"],
                "monthly_fixed_cost_paise": monthly_fixed,
                "opening_cash_paise": spec["opening_cash_paise"],
                "consent_version": 1,
                "is_seeded_demo": 1 if m_idx < 4 else 0,
                "is_deleted": 0,
                "last_synced_date": as_of_date,
                "owner": spec["owner"],
                "created_at": now_ts,
                "updated_at": now_ts,
            }
        )

    return GeneratedDataset(
        merchants=all_merchants,
        products=all_products,
        inventory_lots=all_lots,
        daily_sales=all_sales,
        expenses=all_expenses,
        purchases=all_purchases,
        loans=all_loans,
        loan_repayments=all_repayments,
        snapshots=all_snapshots,
    )
