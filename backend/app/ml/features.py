"""Strictly causal feature engineering for merchant daily revenue forecasting.

Zero future leakage: every lag and rolling feature at index t depends strictly on indices <= t-1.
"""

from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

from app.data.generator import FESTIVAL_DATES

CATEGORY_MAP = {"kirana": 0, "restaurant": 1, "clothing": 2}

FEATURE_COLUMNS: list[str] = [
    "category_code",
    "dow",
    "is_weekend",
    "day_of_month",
    "is_salary_week",
    "sin_doy",
    "cos_doy",
    "festival_mult",
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_28",
    "roll_mean_7",
    "roll_std_7",
    "roll_mean_14",
    "roll_mean_28",
    "stockout_lag_1",
]


def festival_multiplier_for_date(d: date) -> float:
    """Known future Indian calendar/festival demand multiplier."""
    return float(FESTIVAL_DATES.get(d.isoformat(), 1.0))


def build_training_dataframe(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Build causal feature matrix from sorted per-merchant daily revenue DataFrame.

    Required columns: merchant_id, category, date (YYYY-MM-DD), revenue_inr, stockout_units.
    """
    frames: list[pd.DataFrame] = []
    for _, grp in raw_df.groupby("merchant_id", sort=False):
        g = grp.sort_values("date").reset_index(drop=True).copy()
        dts = pd.to_datetime(g["date"])
        rev = g["revenue_inr"].astype(float)
        shifted = rev.shift(1)

        g["category_code"] = g["category"].map(CATEGORY_MAP).fillna(0).astype(int)
        g["dow"] = dts.dt.weekday
        g["is_weekend"] = (g["dow"] >= 5).astype(int)
        g["day_of_month"] = dts.dt.day
        g["is_salary_week"] = (g["day_of_month"] <= 7).astype(int)
        doy = dts.dt.dayofyear
        g["sin_doy"] = np.sin(2.0 * np.pi * doy / 365.25)
        g["cos_doy"] = np.cos(2.0 * np.pi * doy / 365.25)
        g["festival_mult"] = g["date"].map(lambda s: FESTIVAL_DATES.get(s, 1.0)).astype(float)

        g["lag_1"] = rev.shift(1)
        g["lag_7"] = rev.shift(7)
        g["lag_14"] = rev.shift(14)
        g["lag_28"] = rev.shift(28)
        g["roll_mean_7"] = shifted.rolling(7, min_periods=7).mean()
        g["roll_std_7"] = shifted.rolling(7, min_periods=7).std(ddof=0).fillna(0.0)
        g["roll_mean_14"] = shifted.rolling(14, min_periods=14).mean()
        g["roll_mean_28"] = shifted.rolling(28, min_periods=28).mean()
        g["stockout_lag_1"] = (g["stockout_units"].shift(1).fillna(0) > 0).astype(int)
        g["target_revenue_inr"] = rev

        frames.append(g.dropna(subset=["lag_28", "roll_mean_28"]).copy())

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def build_single_step_row(
    history_revs: list[float],
    target_day: date,
    category: str,
    prev_stockout: int = 0,
) -> dict[str, float]:
    """Build one causal feature row for recursive multi-step prediction."""
    n = len(history_revs)
    if n < 28:
        raise ValueError("At least 28 prior observations are required for lag_28 features.")

    dow = target_day.weekday()
    dom = target_day.day
    doy = target_day.timetuple().tm_yday
    w7 = history_revs[-7:]
    w14 = history_revs[-14:]
    w28 = history_revs[-28:]

    return {
        "category_code": float(CATEGORY_MAP.get(category, 0)),
        "dow": float(dow),
        "is_weekend": float(1 if dow >= 5 else 0),
        "day_of_month": float(dom),
        "is_salary_week": float(1 if dom <= 7 else 0),
        "sin_doy": math.sin(2.0 * math.pi * doy / 365.25),
        "cos_doy": math.cos(2.0 * math.pi * doy / 365.25),
        "festival_mult": festival_multiplier_for_date(target_day),
        "lag_1": float(history_revs[-1]),
        "lag_7": float(history_revs[-7]),
        "lag_14": float(history_revs[-14]),
        "lag_28": float(history_revs[-28]),
        "roll_mean_7": float(np.mean(w7)),
        "roll_std_7": float(np.std(w7, ddof=0)),
        "roll_mean_14": float(np.mean(w14)),
        "roll_mean_28": float(np.mean(w28)),
        "stockout_lag_1": float(1 if prev_stockout > 0 else 0),
    }
