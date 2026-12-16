# Paytm Business Twin AI — Team Melonwave

*Simulate before you borrow. Predict before you invest.*

**Hackathon:** Paytm Build for India AI Hackathon — Bengaluru Edition (Theme 3: Credit)  
**Team Melonwave:** Lokeswar PJ, Sumanth M, Sushma N  
**Disclaimer:** *Independent hackathon prototype • Synthetic demo data only.* Not affiliated with or endorsed by Paytm, not RBI-approved, not a credit score, and not a licensed lender or loan offer.

---

## What It Does
Paytm Business Twin AI is a local-first, privacy-by-design financial digital twin for Indian kirana stores and small retailers. Instead of showing only historical balances or a loan eligibility limit, it lets merchants:
1. **Forecast uncertain demand & cash flows** (`HistGradientBoostingRegressor` point + P10/P50/P90 quantiles, with chronological holdout metrics and **AI-Off Ablation** comparison).
2. **Simulate working-capital & stock decisions** using a paired common-path **Monte Carlo accounting simulator** (strict integer-paise cash/profit/inventory separation).
3. **Compare funding options including Zero Borrowing** via a transparent grid-search optimizer (`No Action`, `Self-Funded`, `Smaller Loan`, `Requested Loan`, `Optimized Plan`) + **Mock KFS / XIRR APR** summary.
4. **Enforce DPDP Act 2023 / Rules 2025 Consent Server-Side** (multilingual `en`/`hi`/`kn` notices, OFF-by-default unbundled scopes, immediate revocation invalidating derived caches & running jobs, AES-256-GCM payload encryption, scrubbed audit logs, and separate `partner_share` handoff preview/receipt with zero network calls).

## Architecture

```mermaid
flowchart LR
  UI["React 19 + TypeScript + Vite\n(11 Routes, Recharts, EN/HI/KN)"] -->|"/api (HttpOnly Cookie + CSRF)"| API["FastAPI Backend\n(127.0.0.1:8000)"]
  API --> AUTH["Argon2id Auth + Rate Limit"]
  API --> POL["Single Policy Gate (DPDP Consent)"]
  POL --> FIN["Accounting Twin + Monte Carlo + Grid Optimizer"]
  POL --> ML["HistGradientBoosting (P10/P50/P90)"]
  POL --> ASST["Deterministic EN/HI/KN Assistant"]
  POL --> LEND["MockLendingOfferProvider (0 Network Calls)"]
  FIN & ML & POL --> DB[("SQLite WAL DB\n+ External AES-256-GCM Key")]
```

## Prerequisites (Windows 10/11 x64 or macOS/Linux)
- **Python:** 3.12+ (verified on Python `3.14.5`) — https://www.python.org/downloads/windows/
- **Node.js + npm:** Node 24 LTS (verified on `v24.15.0` / `npm 11.12.1`) — https://nodejs.org/en/download/
- **Git:** https://git-scm.com/download/win
- **Browser:** Chrome or Edge (plus Playwright Chromium installed locally during setup)

## Quick Start (Reproducible Local Commands)

### 1. Setup (installs `.venv`, npm packages, Playwright Chromium, migrates DB, seeds 60 merchants, trains ML)
```powershell
.\scripts\setup.ps1
```
*(macOS/Linux: `./scripts/setup.sh`)*

### 2. Launch Backend & Frontend
```powershell
.\scripts\run.ps1
```
- **Frontend UI:** `http://127.0.0.1:5173`
- **Backend API & OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/api/health`

### Manual Two-Terminal Fallback
Terminal 1 (Backend):
```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Terminal 2 (Frontend):
```powershell
Set-Location frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

## Seeded Demo Accounts (Local Loopback Demo Mode Only)
- **Judge Flow Owner (3 Demo Stores):** `demo_owner` / `MelonwaveDemo!2026` (Lakshmi Kirana, Namma Meals, City Threads — all optional consents start **OFF**)
- **Isolation Account:** `demo_isolated` / `IsolatedDemo!2026` (Kaveri Groceries only)

## Common Maintenance & Test Commands
- **Reset Synthetic Demo DB:** `.\scripts\reset-demo.ps1`
- **Retrain ML Model:** `.\scripts\train.ps1`
- **Backend Tests & Lint:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest backend\tests -v
  .\.venv\Scripts\python.exe -m ruff check backend
  ```
- **Frontend Tests & Production Build:**
  ```powershell
  Set-Location frontend
  npm.cmd run test
  npm.cmd run build
  ```
- **Playwright E2E & Screenshots:**
  ```powershell
  Set-Location frontend
  npx.cmd playwright test
  ```

## Troubleshooting
- **PowerShell blocks `npm.ps1`:** Always invoke `npm.cmd` and `npx.cmd` instead of `npm`/`npx`.
- **Port 8000 or 5173 busy:** Stop existing Python/Node processes listening on those ports before running `.\scripts\run.ps1`.
- **Missing ML model (`model_ready: false`):** Run `.\scripts\train.ps1` from repo root.
- **Encryption key path in sandboxed environments:** Configured via `ENCRYPTION_KEY_PATH`; automatically falls back to OS temp directory outside DB/repo if `%LOCALAPPDATA%` is restricted.

## Documentation Index
- [BUILD_STATUS.md](BUILD_STATUS.md) — Milestone checklist, test results, and handoff log
- [docs/case-study.md](docs/case-study.md) — Hackathon case study, market/capture arithmetic, pilot design & interview guide
- [docs/regulatory-matrix.md](docs/regulatory-matrix.md) — DPDP Act 2023 / Rules 2025 & RBI Digital Lending 2025 matrix, STRIDE threat model & production checklist
- [docs/architecture.md](docs/architecture.md) — Component & data-flow architecture
- [docs/model-card.md](docs/model-card.md) — `hgb-demand-v1.0` chronological metrics, baseline & limitations
- [docs/financial-assumptions.md](docs/financial-assumptions.md) — Accounting equations, EMI/XIRR formulas & assumptions
- [docs/api.md](docs/api.md) — Endpoint reference & consent requirements
- [docs/demo-script.md](docs/demo-script.md) — 3–5 minute live judge walkthrough
- [docs/pilot.md](docs/pilot.md) — 60-day 100-merchant RCT pilot proposal
- [docs/limitations.md](docs/limitations.md) — Honest prototype & synthetic data limitations
