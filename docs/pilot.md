# Proposed First Pilot Design — 60-Day Supervised Field Trial

**Status:** Proposed future field evaluation (NOT yet executed).

## 1. Objective & Primary Prove-or-Kill Metric
- **Population:** 100 consenting kirana/small-retail merchants (who maintain both digital/UPI receipts and basic cash/stock logs).
- **Design:** 60-day randomized 50/50 split:
  - **Treatment (n=50):** Standard merchant tools + Business Twin AI (forecasting, Monte Carlo reserve alerts, zero-loan vs loan comparison).
  - **Control (n=50):** Standard historical transaction insights only.
- **Primary Metric:** `reserve_breach_merchant_day_rate` = `(observed eligible merchant-days with closing cash < pre-agreed operating reserve) / (all observed eligible merchant-days)`.
- **Target:** **>= 20% relative reduction** in `reserve_breach_merchant_day_rate` in Treatment vs Control.
- **Kill / Revise Rule:** Do not scale if the 20% relative reduction target is missed or if repayment stress / forecast error guardrails breach thresholds.

## 2. Guardrails & Statistical Validation Requirements
- **Secondary Guardrails:** Forecast WAPE vs naive baseline, missed/delayed EMI rate, merchant-reported unnecessary borrowing, data completeness rate (missing days & unrecorded cash sales).
- **Statistical Plan (pre-launch requirement):** Account for repeated daily measures within merchants (cluster-robust standard errors / mixed-effects logistic or beta-binomial model), baseline reserve-breach balance, missing-day attrition, and formal sample power calculation on pilot baseline variance before enrollment.

## 3. Proposed Budget (INR 3.0 Lakh — Proposed, Not Committed)
- Engineering & local/India-hosted evaluation infra: ₹1.2 Lakh
- Merchant onboarding & vernacular training materials: ₹1.0 Lakh
- Independent evaluation, security audit & DPDP review: ₹0.8 Lakh
