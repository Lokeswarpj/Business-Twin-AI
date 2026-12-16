"""Train HistGradientBoosting point & quantile models with chronological backtesting.

Run from backend/: python -m app.ml.train
"""

from __future__ import annotations

import json
import os
import time
import uuid

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
from datetime import date, datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sqlalchemy import delete, func, select

from app.config import get_settings
from app.data.generator import generate_synthetic_dataset
from app.db import SessionLocal
from app.migrate import apply_migrations
from app.ml.features import (
    CATEGORY_MAP,
    FEATURE_COLUMNS,
    build_single_step_row,
    build_training_dataframe,
)
from app.models import DailyCashSnapshot, DailySale, Merchant, ModelMetadata


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, y_lo: np.ndarray | None = None, y_hi: np.ndarray | None = None) -> dict[str, float | None]:
    if len(y_true) == 0:
        return {"mae_inr": 0.0, "wape_pct": 0.0, "coverage_80_pct": None, "n": 0}
    abs_err = np.abs(y_true - y_pred)
    mae = float(np.mean(abs_err))
    denom = float(np.sum(np.abs(y_true)))
    wape = float((np.sum(abs_err) / denom) * 100.0) if denom > 1e-9 else 0.0
    cov = None
    if y_lo is not None and y_hi is not None:
        cov = float(np.mean((y_true >= y_lo) & (y_true <= y_hi)) * 100.0)
        cov = round(cov, 2)
    return {"mae_inr": round(mae, 2), "wape_pct": round(wape, 2), "coverage_80_pct": cov, "n": int(len(y_true))}


def _load_daily_merchant_series_from_db() -> pd.DataFrame:
    """Load daily revenue + stockout series from seeded SQLite DB, falling back to generator if empty."""
    apply_migrations()
    with SessionLocal() as db:
        snap_count = db.scalar(select(func.count(DailyCashSnapshot.id))) or 0
        if snap_count >= 60 * 300:
            rows = db.execute(
                select(
                    DailyCashSnapshot.merchant_id,
                    Merchant.category,
                    DailyCashSnapshot.snapshot_date,
                    DailyCashSnapshot.revenue_paise,
                )
                .join(Merchant, Merchant.id == DailyCashSnapshot.merchant_id)
                .where(Merchant.is_deleted == 0)
                .order_by(DailyCashSnapshot.merchant_id, DailyCashSnapshot.snapshot_date)
            ).all()
            stockout_rows = db.execute(
                select(
                    DailySale.merchant_id,
                    DailySale.sale_date,
                    func.sum(DailySale.stockout_units),
                )
                .group_by(DailySale.merchant_id, DailySale.sale_date)
            ).all()
            so_map = {(m, d): int(u or 0) for m, d, u in stockout_rows}
            data = [
                {
                    "merchant_id": m_id,
                    "category": cat,
                    "date": dt,
                    "revenue_inr": round(rev_p / 100.0, 2),
                    "stockout_units": so_map.get((m_id, dt), 0),
                }
                for m_id, cat, dt, rev_p in rows
            ]
            return pd.DataFrame(data)

    settings = get_settings()
    ds = generate_synthetic_dataset(
        seed=settings.demo_seed, as_of_date=settings.demo_as_of_date, total_merchants=60, days=400
    )
    cat_map = {m["id"]: m["category"] for m in ds.merchants}
    so_map: dict[tuple[str, str], int] = {}
    for s in ds.daily_sales:
        k = (s["merchant_id"], s["sale_date"])
        so_map[k] = so_map.get(k, 0) + int(s["stockout_units"])
    return pd.DataFrame(
        [
            {
                "merchant_id": sn["merchant_id"],
                "category": cat_map[sn["merchant_id"]],
                "date": sn["snapshot_date"],
                "revenue_inr": round(sn["revenue_paise"] / 100.0, 2),
                "stockout_units": so_map.get((sn["merchant_id"], sn["snapshot_date"]), 0),
            }
            for sn in ds.snapshots
        ]
    )


def _recursive_backtest(
    raw_df: pd.DataFrame,
    point_model: HistGradientBoostingRegressor,
    q10_model: HistGradientBoostingRegressor,
    q90_model: HistGradientBoostingRegressor,
    test_start_date: str,
    horizons: tuple[int, ...] = (7, 30, 60),
) -> dict[str, object]:
    """Run leakage-free batched recursive multi-step evaluation from test_start_date."""
    merchant_states = []
    for _, grp in raw_df.groupby("merchant_id", sort=False):
        g = grp.sort_values("date").reset_index(drop=True)
        idx_list = g.index[g["date"] >= test_start_date].tolist()
        if not idx_list:
            continue
        origin_idx = idx_list[0]
        if origin_idx < 28 or origin_idx + max(horizons) > len(g):
            continue
        merchant_states.append(
            {
                "cat": str(g["category"].iloc[0]),
                "dates": g["date"].tolist(),
                "revs": g["revenue_inr"].astype(float).tolist(),
                "stockouts": g["stockout_units"].astype(int).tolist(),
                "origin_idx": origin_idx,
            }
        )

    horizon_results: dict[str, dict] = {}
    for h in horizons:
        y_true_all: list[float] = []
        y_ml_all: list[float] = []
        y_lo_all: list[float] = []
        y_hi_all: list[float] = []
        y_base_all: list[float] = []
        cats_all: list[str] = []

        histories_ml = [st["revs"][: st["origin_idx"]] for st in merchant_states]
        histories_base = [list(h_ml) for h_ml in histories_ml]

        for step in range(h):
            batch_rows = []
            step_actuals = []
            step_cats = []
            step_naive = []
            for m_i, st in enumerate(merchant_states):
                row_idx = st["origin_idx"] + step
                target_dt = date.fromisoformat(str(st["dates"][row_idx]))
                prev_so = st["stockouts"][st["origin_idx"] - 1] if step == 0 else 0
                feats = build_single_step_row(histories_ml[m_i], target_dt, st["cat"], prev_so)
                batch_rows.append([feats[c] for c in FEATURE_COLUMNS])
                step_actuals.append(st["revs"][row_idx])
                step_cats.append(st["cat"])
                step_naive.append(max(0.0, float(histories_base[m_i][-7])))

            x_batch = np.asarray(batch_rows, dtype=np.float64)
            p50_arr = np.maximum(0.0, point_model.predict(x_batch))
            p10_arr = np.maximum(0.0, np.minimum(p50_arr, q10_model.predict(x_batch)))
            p90_arr = np.maximum(p50_arr, q90_model.predict(x_batch))

            for m_i in range(len(merchant_states)):
                p50 = float(p50_arr[m_i])
                naive_pred = step_naive[m_i]
                histories_ml[m_i].append(p50)
                histories_base[m_i].append(naive_pred)

                y_true_all.append(step_actuals[m_i])
                y_ml_all.append(p50)
                y_lo_all.append(float(p10_arr[m_i]))
                y_hi_all.append(float(p90_arr[m_i]))
                y_base_all.append(naive_pred)
                cats_all.append(step_cats[m_i])

        yt = np.array(y_true_all)
        yml = np.array(y_ml_all)
        ylo = np.array(y_lo_all)
        yhi = np.array(y_hi_all)
        yb = np.array(y_base_all)
        cat_arr = np.array(cats_all)

        by_cat = {}
        for c_name in CATEGORY_MAP:
            mask = cat_arr == c_name
            by_cat[c_name] = {
                "ml": _compute_metrics(yt[mask], yml[mask], ylo[mask], yhi[mask]),
                "seasonal_naive": _compute_metrics(yt[mask], yb[mask]),
            }

        horizon_results[f"{h}d"] = {
            "ml": _compute_metrics(yt, yml, ylo, yhi),
            "seasonal_naive": _compute_metrics(yt, yb),
            "by_category": by_cat,
        }

    return horizon_results


def train_and_evaluate() -> dict[str, object]:
    """Train demand models on chronological split, evaluate on holdout, persist artifacts."""
    t0 = time.perf_counter()
    settings = get_settings()
    seed = settings.demo_seed
    model_version = "hgb-demand-v1.0"

    raw_df = _load_daily_merchant_series_from_db()
    feat_df = build_training_dataframe(raw_df)
    all_dates = sorted(feat_df["date"].unique().tolist())
    if len(all_dates) < 180:
        raise RuntimeError(f"Insufficient history for chronological split: {len(all_dates)} dates")

    n_dates = len(all_dates)
    val_start_idx = max(90, n_dates - 120)
    test_start_idx = max(val_start_idx + 30, n_dates - 60)

    train_start, train_end = all_dates[0], all_dates[val_start_idx - 1]
    val_start, val_end = all_dates[val_start_idx], all_dates[test_start_idx - 1]
    test_start, test_end = all_dates[test_start_idx], all_dates[-1]

    train_df = feat_df[feat_df["date"] <= train_end]
    val_df = feat_df[(feat_df["date"] >= val_start) & (feat_df["date"] <= val_end)]
    test_df = feat_df[feat_df["date"] >= test_start]

    x_train = train_df[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
    y_train = train_df["target_revenue_inr"].to_numpy()
    x_val = val_df[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
    y_val = val_df["target_revenue_inr"].to_numpy()
    x_test = test_df[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
    y_test = test_df["target_revenue_inr"].to_numpy()

    point_model = HistGradientBoostingRegressor(
        loss="squared_error",
        learning_rate=0.06,
        max_iter=160,
        max_depth=5,
        min_samples_leaf=20,
        random_state=seed,
    )
    q10_model = HistGradientBoostingRegressor(
        loss="quantile",
        quantile=0.10,
        learning_rate=0.06,
        max_iter=150,
        max_depth=5,
        min_samples_leaf=20,
        random_state=seed + 1,
    )
    q90_model = HistGradientBoostingRegressor(
        loss="quantile",
        quantile=0.90,
        learning_rate=0.06,
        max_iter=150,
        max_depth=5,
        min_samples_leaf=20,
        random_state=seed + 2,
    )

    point_model.fit(x_train, y_train)
    q10_model.fit(x_train, y_train)
    q90_model.fit(x_train, y_train)

    # One-step holdout predictions & baseline
    test_p50 = np.maximum(0.0, point_model.predict(x_test))
    test_p10 = np.maximum(0.0, np.minimum(test_p50, q10_model.predict(x_test)))
    test_p90 = np.maximum(test_p50, q90_model.predict(x_test))
    test_naive = np.maximum(0.0, test_df["lag_7"].to_numpy())

    val_p50 = np.maximum(0.0, point_model.predict(x_val))
    val_rel_residuals = np.where(
        val_p50 > 1.0, (y_val - val_p50) / val_p50, 0.0
    ).tolist()
    # Keep bounded contiguous block of validation relative residuals for block bootstrap
    val_rel_residuals = [round(float(np.clip(r, -0.65, 0.65)), 5) for r in val_rel_residuals[:3000]]

    one_step_ml = _compute_metrics(y_test, test_p50, test_p10, test_p90)
    one_step_base = _compute_metrics(y_test, test_naive)

    by_category_1step = {}
    for c_name in CATEGORY_MAP:
        mask = (test_df["category"] == c_name).to_numpy()
        by_category_1step[c_name] = {
            "ml": _compute_metrics(y_test[mask], test_p50[mask], test_p10[mask], test_p90[mask]),
            "seasonal_naive": _compute_metrics(y_test[mask], test_naive[mask]),
        }

    recursive_horizons = _recursive_backtest(
        raw_df, point_model, q10_model, q90_model, test_start_date=test_start, horizons=(7, 30, 60)
    )

    perm = permutation_importance(
        point_model, x_test, y_test, n_repeats=5, random_state=seed, scoring="neg_mean_absolute_error"
    )
    feature_importance = sorted(
        [
            {"feature": col, "importance_mae_delta": round(float(val), 2)}
            for col, val in zip(FEATURE_COLUMNS, perm.importances_mean)
        ],
        key=lambda item: item["importance_mae_delta"],
        reverse=True,
    )

    ml_outperforms = float(one_step_ml["wape_pct"] or 999) < float(one_step_base["wape_pct"] or 999)
    runtime_sec = round(time.perf_counter() - t0, 2)

    artifact_path = Path(settings.model_artifact_path)
    metrics_path = Path(settings.model_metrics_path)
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)

    artifact_bundle = {
        "model_version": model_version,
        "algorithm": "HistGradientBoostingRegressor (point + P10/P90 quantile)",
        "seed": seed,
        "feature_columns": FEATURE_COLUMNS,
        "point_model": point_model,
        "q10_model": q10_model,
        "q90_model": q90_model,
        "val_rel_residuals": val_rel_residuals,
        "ml_outperforms_baseline": ml_outperforms,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(artifact_bundle, artifact_path, compress=0)

    metrics_payload = {
        "model_version": model_version,
        "algorithm": "HistGradientBoostingRegressor (point + P10/P90 quantile)",
        "data_source": "synthetic_60_merchants_400_days",
        "disclaimer": (
            "Metrics measured on chronological synthetic holdout only; synthetic evaluation "
            "does not prove real-world merchant accuracy or generalization."
        ),
        "seed": seed,
        "training_runtime_sec": runtime_sec,
        "splits": {
            "train": {"start": train_start, "end": train_end, "rows": int(len(train_df))},
            "validation": {"start": val_start, "end": val_end, "rows": int(len(val_df))},
            "test": {"start": test_start, "end": test_end, "rows": int(len(test_df))},
        },
        "one_step_holdout": {
            "ml": one_step_ml,
            "seasonal_naive": one_step_base,
            "ml_outperforms_baseline": ml_outperforms,
            "by_category": by_category_1step,
        },
        "recursive_horizons": recursive_horizons,
        "feature_importance": feature_importance[:10],
        "cold_start_policy": {
            "min_days_for_ml": 28,
            "fallback_behavior": "Use category/merchant rolling baseline with wide uncertainty or abstain if < 7 days.",
        },
        "trained_at": artifact_bundle["trained_at"],
    }
    metrics_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    # Record lineage in DB
    with SessionLocal() as db:
        db.execute(delete(ModelMetadata).where(ModelMetadata.model_version == model_version))
        db.add(
            ModelMetadata(
                id=str(uuid.uuid4()),
                model_version=model_version,
                algorithm=artifact_bundle["algorithm"],
                seed=seed,
                train_start=train_start,
                train_end=train_end,
                val_start=val_start,
                val_end=val_end,
                test_start=test_start,
                test_end=test_end,
                metrics_json=json.dumps(metrics_payload),
                feature_schema_json=json.dumps(FEATURE_COLUMNS),
                artifact_path=str(artifact_path),
                trained_at=artifact_bundle["trained_at"],
            )
        )
        db.commit()

    return metrics_payload


if __name__ == "__main__":
    result = train_and_evaluate()
    print(
        json.dumps(
            {
                "model_version": result["model_version"],
                "runtime_sec": result["training_runtime_sec"],
                "one_step_holdout": result["one_step_holdout"],
                "recursive_30d": result["recursive_horizons"].get("30d"),
            },
            indent=2,
        )
    )
