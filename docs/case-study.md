# Hackathon Case Study & Evidence Pack — Paytm Business Twin AI

**Team Melonwave:** Lokeswar PJ, Sumanth M, Sushma N  
**Hackathon:** Paytm Build for India AI Hackathon — Bengaluru Edition (Theme 3: Credit — *Credit for the merchant and the micro-enterprise*)  
**Tagline:** *Simulate before you borrow. Predict before you invest.*  
**Status:** Independent synthetic-data prototype • Proposed future pilot (NOT deployed, NOT RBI-approved, NOT an official Paytm product).

---

## 1. Customer Problem & Current Workarounds
- **Target Segment:** Indian kirana stores, small eateries, and neighbourhood retail micro-enterprises.
- **What is Broken Today:** Merchants currently manage stock and working capital using experience, paper *khata* ledgers, and pre-approved credit limits. Standard loan eligibility checks answer *"How much can I borrow?"*—they do **not** answer *"Will borrowing ₹50,000 for festive stock actually increase my net profit after EMI/interest, or will fixed EMIs push my daily cash below my operating reserve during a slow week?"*
- **Why AI Is Core:** Removing predictive demand/uncertainty modeling (`HistGradientBoostingRegressor` + quantile intervals) and paired Monte Carlo cash-flow optimization eliminates personalized risk estimation and zero-loan vs loan comparison, leaving only a static EMI calculator (demonstrated via the app's **AI-Off Ablation** mode).

## 2. Competitive Landscape (Structural Comparison — No Unverified Claims)
| Solution Category | Typical Capability | Gap Addressed by Business Twin AI |
|---|---|---|
| Digital Khata / Bookkeeping Apps | Historical credit/debit ledgers & payment reminders | Backward-looking; lacks probabilistic demand forecasting and loan-vs-self-funded cash simulation. |
| Standard Lender Eligibility / LOS Portals | Bureau/flow-based credit limit & EMI calculator | Optimizes loan approval/limit, not merchant post-EMI cash reserve safety or zero-loan alternatives. |
| Generic LLM Chatbots | Conversational Q&A | Unsuitable for auditable accounting state transitions, arithmetic, or deterministic reserve constraints. |
| **Business Twin AI (Prototype)** | **Merchant-specific digital twin + ML forecast + paired Monte Carlo + grid-search optimizer** | **Tests purpose-first borrowing vs zero-loan & self-funding under DPDP consent enforcement.** |

## 3. Market & Capture Arithmetic (Planning Assumptions)
*All capture figures are transparent planning assumptions requiring field validation of unique-merchant and data-readiness denominators; they are not proven forecasts.*

- **Broad Macro Proxy:** MoSPI ASUSE 2025 (PIB PRID `2244457`, Jan–Dec 2025) reported **7.92 crore** unincorporated non-agricultural establishments across India (broad proxy spanning all sectors, not only retail).
- **Paytm Distribution Base:** Paytm Q2 FY27 earnings takeaways (quarter ended Sept 2026) reported **1.64 crore** subscription-paying merchants (including Soundbox/POS devices).
- **Addressable Data-Ready Retail Assumption (10%):** `1.64 crore × 10% = 16.4 lakh` suitable retail/kirana/food merchants maintaining sufficient digital + stock/expense records.
- **12–24 Month Capture Target (1–3% of addressable):** `16,400 – 49,200` active merchants.

## 4. Paytm's Right to Win & Business Case
- **Distribution & Engagement (`ir.paytm.com/our-business`):** Paytm already reaches merchants daily via the Paytm for Business app, QR/Soundbox devices, and regulated lending partner relationships. Business Twin AI gives merchants a weekly operational reason to open the app—planning stock and cash safety—rather than only viewing settlement totals.
- **Revenue & Unit Economics Assumptions (Illustrative):**
  - Dual-sided model: optional merchant analytics tier for multi-SKU twin features + permitted Regulated Entity (RE) partner distribution fee paid strictly by the RE (zero borrower LSP fee, zero commission-biased ranking per RBI Digital Lending Directions 2025).
  - Unit economics depend on pilot CAC, retention after 60 days, and data-collection friction for cash/stock inputs (must be measured in the pilot).

## 5. Regulatory & Partner Route
- **Role Separation (RBI Digital Lending Directions 2025, `Id=12848` & NBFC Responsible Business Conduct `Id=12957`):**
  - **Merchant:** Owns consent, enters stock/cash assumptions, chooses business plan.
  - **Business Twin AI / Paytm LSP Interface (Proposed):** Decision support and unbiased comparison only (subject to RE contracts and CIMS DLA registration).
  - **Regulated Bank / NBFC (RE):** Owns KYC, underwriting, approval, KFS/APR issuance, direct disbursement, servicing, and grievance redressal.
- **Privacy-by-Design (DPDP Act 2023 & Rules 2025, PIB PRID `2190655`):** Implemented in code (`backend/app/services/policy.py`, `auth.py`, `privacy.py`) with multilingual `en`/`hi`/`kn` notices, unbundled OFF-by-default scopes, immediate revocation invalidating derived caches/jobs, PII upload rejection, scrubbed audit logs, and separate `partner_share` consent. See [regulatory-matrix.md](regulatory-matrix.md).

## 6. First Pilot Design (Proposed Future Study — Not Executed)
- **Design:** 60-day randomized 50/50 trial with **100 consenting kirana merchants** (50 Treatment with Business Twin AI vs 50 Control with standard insights).
- **Primary Prove-or-Kill Metric:** `reserve_breach_merchant_day_rate` = `(observed eligible merchant-days with closing cash < pre-agreed operating reserve) / (all observed eligible merchant-days)`.
- **Success Target:** `>= 20%` relative reduction in Treatment vs Control.
- **Guardrails & Statistical Plan:** Account for repeated daily measures per merchant (cluster-robust variance), missing days, attrition, and baseline imbalance; conduct formal power analysis prior to enrollment; monitor forecast WAPE, EMI stress, and unnecessary borrowing. Do **not** scale if primary target or safety guardrails fail.
- **Proposed Budget:** **₹3.0 Lakh** (Engineering/Cloud ₹1.2L; Merchant Onboarding ₹1.0L; Evaluation/Security ₹0.8L) — proposed, not committed.

## 7. Prototype Verification Summary (Real Observed Outputs)
- **Synthetic Dataset:** 60 merchants × 400 days (`seed=20261215`, 290,005 SKU-channel sales rows, 24,000 daily cash snapshots), including **Lakshmi Kirana**, **Namma Meals**, **City Threads**, and isolated **Kaveri Groceries**.
- **Trained ML (`hgb-demand-v1.0`, 3.48s CPU):** Chronological holdout (`2026-10-17` to `2026-12-15`, `n=3,600`) achieved **23.95% WAPE** (MAE ₹2,833.91) vs Seasonal-Naive **34.24% WAPE** (MAE ₹4,052.24). Honest limitation: recursive 30-day kirana WAPE (47.45%) trails seasonal-naive (39.80%) around festival spikes.
- **Automated Tests:** Backend `pytest` **18/18 passed**, `ruff check` **0 errors**, Frontend `vitest` **4/4 passed**, `tsc -b && vite build` succeeded.
- **Prototype Screenshots:** Captured in `artifacts/screenshots/` (consent gate, Privacy Centre, Dashboard, Cash Bridge, Monte Carlo What-if Lab, Smart Credit & Mock KFS, Stress Tests, Multilingual Assistant, CSV Import, Reports, Mobile 375px).

---

## 8. Merchant Discovery Interview Guide & Evidence Log

### Semi-Structured Interview Guide (For Pre-Pilot Field Validation)
1. How do you decide today how much stock to buy before a festival or month-start?
2. When you borrow from a supplier or digital lender, how do you check whether weekly sales will cover the EMI without draining daily cash?
3. Roughly what share of your sales comes via UPI/QR versus cash, and how do you track cash expenses?
4. What minimum daily cash buffer do you try never to fall below?
5. Would you trust a simulator that sometimes recommends *not* taking a loan or taking a smaller loan? Why or why not?

### Field Evidence Log (Empty — No Fabricated Interviews)
| Interview ID | Date | Store Type & City | Consent Recorded | Key Observed Findings |
|---|---|---|---|---|
| *(None recorded yet)* | — | — | — | *To be populated only from real consented merchant interviews prior to pilot launch.* |
