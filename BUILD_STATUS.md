# BUILD_STATUS.md — Paytm Business Twin AI (Team Melonwave)

**Last Updated:** 2026-12-16 (Modern Indian FinTech Precision + Instrument Serif UI)  
**Workspace:** `c:\Users\lokes\OneDrive\Desktop\paytm`  
**Specs:** `c:\Users\lokes\OneDrive\Desktop\Business-Twin-AI\Business_Twin_AI_Final_Antigravity_Prompt.md` & `references/`

## Milestone Checklist
- [x] **Milestone A:** Environment bootstrap, scaffolding, backend `/api/health` & frontend build verified
- [x] **Milestone B:** DB schema (`001_initial.sql`), Argon2id auth, CSRF, merchant isolation, server-enforced consent, AES-256-GCM crypto, accounting & EMI/XIRR engines, 60-merchant x 400-day synthetic dataset, unit tests, core UI
- [x] **Milestone C:** Real ML training (`hgb-demand-v1.0` `HistGradientBoostingRegressor` + P10/P90 quantiles), chronological evaluation, AI-off ablation, `/forecast` & `/model/metrics`, Cash Flow UI
- [x] **Milestone D:** Deterministic paired Monte Carlo simulator, grid-search optimizer, stress tests, `MockLendingOfferProvider` + Mock KFS/APR + Partner Handoff, What-If / Smart Credit / Stress Tests UI
- [x] **Milestone E:** Inventory, manual entry, CSV import/export, ReportLab PDF & sanitized CSV reports, EN/HI/KN deterministic assistant, full negative security/privacy tests
- [x] **Milestone F:** Responsive/a11y polish, Modern Indian FinTech Precision UI (`#F8FAFC`/`#FFFFFF`/`#0F172A`/`#0D9488`, `Instrument Serif` + `Inter` `tabular-nums` + `JetBrains Mono`, above-the-fold Landing Page & 240px left sidebar workspace), Vitest frontend unit tests, Playwright E2E + 12 screenshots, cross-platform scripts, `README.md`, `docs/case-study.md`, `docs/regulatory-matrix.md`, and supporting docs
- [x] **Milestone G:** Clean reproducibility verification (`reset-demo.ps1`, `pytest`, `ruff`, `vitest`, `tsc -b && vite build`, Playwright E2E) & Definition of Done sign-off

## Verified Test, Lint & Build Evidence (Observed Outputs)
| Check | Command | Result |
|---|---|---|
| Backend Tests *(prior backend phase, unchanged in UI pass)* | `.\.venv\Scripts\python.exe -m pytest backend\tests -v` | **18 passed** in 130.90s (`test_api_security.py`, `test_finance.py`, `test_ml.py`, `test_simulation.py`) |
| Backend Lint *(prior backend phase, unchanged in UI pass)* | `.\.venv\Scripts\python.exe -m ruff check backend` | **All checks passed!** (0 errors) |
| Frontend Unit Tests *(after final UI edit)* | `Set-Location frontend; npm.cmd run test` | **4 passed** (`src/App.test.tsx`, 1 test file) |
| Frontend Typecheck & Build *(after final UI edit)* | `Set-Location frontend; npm.cmd run build` | `tsc -b && vite build` succeeded (`dist/assets/index-BYyeLcQn.js` 852.02 kB, `dist/assets/index-DhZaJEHU.css` 30.23 kB, built in 12.40s) |
| Playwright E2E *(after final UI edit)* | `Set-Location frontend; npx.cmd playwright test` | **1 passed** (`30.5s`, test runtime `19.2s`, 12-screenshot flow + consent enforce/revoke + CSV import + EN/KN assistant + 375px mobile overflow check) |
| Live Health Probe | `GET http://127.0.0.1:8000/api/health` | `200 OK`, `db_ready: true`, `model_ready: true`, `model_version: "hgb-demand-v1.0"`, `external_ai_calls: false` |
| Demo Reset *(after final UI edit)* | `.\scripts\reset-demo.ps1` | Exited 0 (`merchants: 60, products: 300, daily_sales: 290005, snapshots: 24000`, all optional scopes OFF) |

## Real ML Evaluation Metrics (`hgb-demand-v1.0`, `seed=20261215`)
- **Training runtime:** `45.21s` CPU (`np.float64` feature matrix, uncompressed joblib)
- **One-step chronological holdout (`2026-10-17` to `2026-12-15`, `n=3,600`):**
  - ML: **MAE ₹2,833.91 | WAPE 23.95% | 80% PI coverage 69.67%**
  - Seasonal-Naive Baseline: MAE ₹4,052.24 | WAPE 34.24% (`ml_outperforms_baseline: true`)
- **Recursive 30-day multi-step backtest (`n=1,800`):**
  - ML: **MAE ₹3,625.46 | WAPE 30.68% | 80% PI coverage 62.72%**
  - Seasonal-Naive Baseline: MAE ₹4,062.99 | WAPE 34.39%
  - *Honest category note:* On recursive 30-day kirana (`n=600`), ML WAPE (47.45%) trails Seasonal-Naive (39.80%) around Diwali demand spikes; restaurant (24.41% vs 29.97%) and clothing (26.74% vs 33.88%) ML wins strongly.

## Captured Playwright Screenshots (`artifacts/screenshots/`)
- `00-landing-page.png` — Pre-login Landing Page (100% above-the-fold split hero, Live Credit Simulation Preview, 3 demo store cards)
- `01-consent-blocked.png` — Dashboard blocked (`403 CONSENT_REQUIRED`) before consent
- `02-privacy-centre.png` — Privacy Centre with granular scopes & EN/HI/KN DPDP notice
- `03-dashboard-desktop.png` — Lakshmi Kirana Dashboard KPIs, business health & next EMI
- `04-twin.png` — Financial Digital Twin 30-day reconciled cash bridge & channel coverage
- `05-whatif-simulation.png` — Monte Carlo What-if Lab (`₹50,000` loan) P10/P50/P90 fan chart
- `06-smart-credit-kfs.png` — Smart Credit 5-option comparison, EMI table & Mock KFS modal
- `07-stress-test.png` — 30% Demand Drop resilience comparison vs zero-loan
- `08-assistant-multilingual.png` — Deterministic Assistant in English and Kannada
- `09-csv-import.png` — Validated synthetic `expenses_template.csv` preview & atomic commit
- `10-reports-ml.png` — Saved scenario PDF/CSV report & chronological holdout evaluation chart
- `11-mobile-dashboard.png` — Responsive 375×812 mobile dashboard (post-CSV import, zero overflow)

## Definition of Done Verification
- [x] Required local dependencies installed and documented (`backend/requirements*.txt`, `frontend/package-lock.json`).
- [x] App starts locally; `/api/health` reports live DB and ML readiness.
- [x] Three hero demo merchants (Lakshmi Kirana, Namma Meals, City Threads) + 57 additional merchants have coherent 400-day histories and twin states.
- [x] Actual ML training (`hgb-demand-v1.0`) and held-out baseline/model metrics exist; uncertainty and kirana multi-step limitations disclosed.
- [x] Loan amortization, XIRR APR, inventory, cash, and profit reconcile in integer paise with no double counting.
- [x] What-if comparisons, grid-search optimizer, stress tests, and forecasts run real backend computations.
- [x] Zero-key deterministic assistant and EN/HI/KN core flows work, with explicit offline text fallback for voice.
- [x] CSV import/templates, manual entry, saved scenarios, and PDF/CSV report exports function.
- [x] UI verified on mobile (375px) and desktop (1440px) via Playwright E2E and screenshots.
- [x] Test outputs, setup/run scripts, `README.md`, `docs/case-study.md`, `docs/regulatory-matrix.md`, `docs/model-card.md`, `docs/demo-script.md`, and supporting docs complete.
- [x] Mandatory Section 0A implemented & negatively tested: Argon2id auth, merchant isolation, OFF-by-default unbundled consent, revocation + derived-data/in-flight-job invalidation, export/erasure, scrubbed audit, grievance tickets, Mock KFS/APR, and zero-network partner handoff.
- [x] AI-off ablation and baseline comparison implemented and documented.
- [x] Zero live lending, zero real credentials/PII, zero misleading official branding, zero fabricated claims.
