# Model Card — `hgb-demand-v1.0`

## 1. Overview
- **Model Name / Version:** `hgb-demand-v1.0`
- **Algorithm:** Three `sklearn.ensemble.HistGradientBoostingRegressor` models trained jointly:
  - Point forecast (`loss="squared_error"`, `max_iter=160`, `max_depth=5`, `min_samples_leaf=20`)
  - 10th percentile lower bound (`loss="quantile"`, `quantile=0.10`, `max_iter=150`)
  - 90th percentile upper bound (`loss="quantile"`, `quantile=0.90`, `max_iter=150`)
- **Purpose:** Predict conditional daily merchant revenue (INR) over 7, 30, 60, and 90-day horizons as the baseline demand input to the Business Twin accounting simulator.
- **Non-Goals:** Does **not** predict loan approval, creditworthiness, or causal impact of borrowing on sales.

## 2. Training Data & Chronological Splits
- **Source:** Reproducible synthetic dataset (`seed=20261215`, `as_of_date=2026-12-15`) covering **60 fictional merchants** across `kirana`, `restaurant`, and `clothing` categories over **400 daily observations** (`2025-11-11` to `2026-12-15`).
- **Leakage Prevention:** All lag (`1, 7, 14, 28`) and rolling statistics (`mean_7, std_7, mean_14, mean_28`) are shifted strictly by at least 1 day. Chronological splits per merchant after 28-day warmup:
  - **Train:** `2025-12-09` to `2026-08-17` (15,120 rows)
  - **Validation:** `2026-08-18` to `2026-10-16` (3,600 rows; used for validation residuals & block bootstrap)
  - **Test (Holdout):** `2026-10-17` to `2026-12-15` (3,600 rows; includes Dussehra and Diwali demand windows)

## 3. Held-Out Evaluation Metrics (Actual Computed Numbers)

### One-Step Holdout (`2026-10-17` to `2026-12-15`, n = 3,600)
| Cohort | ML MAE (INR) | ML WAPE (%) | Seasonal-Naive MAE (INR) | Seasonal-Naive WAPE (%) | Observed 80% PI Coverage |
|---|---:|---:|---:|---:|---:|
| **Overall** | **2,833.91** | **23.95%** | 4,052.24 | 34.24% | 69.67% |
| Kirana (n=1,200) | 1,932.48 | 25.72% | 2,654.94 | 35.33% | 54.50% |
| Restaurant (n=1,200) | 1,449.27 | 21.53% | 2,085.91 | 30.99% | 77.33% |
| Clothing (n=1,200) | 5,119.98 | 24.09% | 7,415.86 | 34.89% | 77.17% |

### Recursive 30-Day Multi-Step Backtest (n = 1,800)
| Cohort | ML MAE (INR) | ML WAPE (%) | Seasonal-Naive MAE (INR) | Seasonal-Naive WAPE (%) | Observed 80% PI Coverage |
|---|---:|---:|---:|---:|---:|
| **Overall** | **3,625.46** | **30.68%** | 4,062.99 | 34.39% | 62.72% |
| Kirana (n=600) | 3,563.14 | 47.45% | 2,988.65 | 39.80% | 47.33% |
| Restaurant (n=600) | 1,647.33 | 24.41% | 2,022.58 | 29.97% | 69.33% |
| Clothing (n=600) | 5,665.93 | 26.74% | 7,177.75 | 33.88% | 71.50% |

*Honest Disclosure:* On multi-step recursive 30-day kirana horizons during the Diwali spike window, ML WAPE (47.45%) trails Seasonal-Naive (39.80%) and 80% quantile coverage is under-covered (54.5% one-step, 47.33% 30-day) because uncalibrated recursive errors compound across festival spikes. Conformal interval calibration and category-specific models are clear next steps for a real pilot.

## 4. Cold-Start, Ablation & Drift Monitoring
- **Cold-start (<28 days):** Automatically falls back to `seasonal-naive-fallback` with widened empirical spread; abstains entirely below 7 days.
- **AI-Off Ablation:** Toggling `AI-Off Ablation` (`ai_enabled=false`) disables all ML predictions and personalized optimization, returning only a simple 7-day rolling mean baseline (`ai-off-simple-baseline`).
- **Drift Monitor:** Compares the most recent 7 observed days against the prior 7 days (`recent_7d_vs_prior_7d_wape_pct`) and flags `elevated_variance` above 30%.
