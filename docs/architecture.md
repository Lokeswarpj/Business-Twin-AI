# Architecture — Paytm Business Twin AI

**Independent Hackathon Prototype • Team Melonwave • Synthetic Demo Data Only**

## System Architecture

```mermaid
flowchart LR
  UI["React + TypeScript + Vite UI\n(11 Routes, Recharts, EN/HI/KN i18n)"] -->|"/api (Cookie + X-CSRF-Token)"| API["FastAPI Backend\n(127.0.0.1:8000)"]
  API --> AUTH["Auth & Security\nArgon2id + SHA-256 Sessions + Rate Limit"]
  API --> POLICY["Single Policy Gate\nMembership + Effective Consent + Invalidation"]
  POLICY --> FIN["Financial Twin & Monte Carlo\nInteger Paise + EMI/XIRR + Grid Optimizer"]
  POLICY --> ML["ML Forecasting Engine\nHistGradientBoosting (P10/P50/P90)"]
  POLICY --> ASST["Deterministic Assistant\nEN/HI/KN Parser + Injection Guard"]
  POLICY --> MOCK["MockLendingOfferProvider\nZero Network Calls + Mock KFS"]
  FIN & ML & POLICY --> DB[("SQLite WAL DB\n+ External AES-256-GCM Key")]
```

## Key Components
- **Frontend (`frontend/src/`):** React 19 + TypeScript + Vite + Tailwind CSS v4 + Recharts + `i18next` (`en`, `hi`, `kn`).
- **Backend (`backend/app/`):** FastAPI + Pydantic v2 + SQLAlchemy 2 + SQLite WAL (`backend/migrations/001_initial.sql`).
- **Privacy & Security (`backend/app/services/`):** Argon2id password hashing, SHA-256 hashed opaque session cookies, `X-CSRF-Token` + `Origin` checks, external AES-256-GCM key encryption for sensitive text, scrubbed append-only `audit_events`, and centralized consent enforcement (`policy.py`) with immediate derived-data invalidation.
- **ML (`backend/app/ml/`):** Strictly causal lagged/rolling/calendar features (`features.py`), chronological split & rolling backtest (`train.py`), recursive multi-step forecast + AI-off ablation (`forecast.py`).
- **Finance & Simulation (`backend/app/finance/`):** Exact integer-paise daily state transitions (`accounting.py`), reducing-balance EMI & XIRR APR (`loans.py`), paired common-path Monte Carlo simulator (`simulation.py`), and transparent grid-search optimizer + stress presets (`optimizer.py`).
