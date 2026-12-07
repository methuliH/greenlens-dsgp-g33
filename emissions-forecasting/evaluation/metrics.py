"""Error measures for the ETS forecast. Step 3 uses the basic ones; step 4 adds grouping and weighting.

All functions take two aligned arrays/Series: `actual` (> 0) and `pred`.

  mae        mean absolute error, in tCO2e. Dominated by the few largest installations.
  mape       mean absolute percentage error. Dominated by the many tiny installations, where a few
             tonnes of difference is a huge percentage.
  median_ape the typical percentage error; not moved by outliers.
  bias_pct   mean signed percentage error: positive = forecasts too high on average.
  wape       emissions-weighted error: total absolute error divided by total actual emissions. Big
             installations count in proportion to their emissions, so one tonne is one tonne (SRS FR24).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _arrays(actual, pred):
    a = np.asarray(actual, dtype=float)
    p = np.asarray(pred, dtype=float)
    if a.shape != p.shape:
        raise ValueError("actual and pred must have the same length")
    if (a <= 0).any():
        raise ValueError("actual must be positive (percentage errors are undefined otherwise)")
    return a, p


def mae(actual, pred) -> float:
    a, p = _arrays(actual, pred)
    return float(np.mean(np.abs(p - a)))


def mape(actual, pred) -> float:
    a, p = _arrays(actual, pred)
    return float(np.mean(np.abs(p - a) / a))


def median_ape(actual, pred) -> float:
    a, p = _arrays(actual, pred)
    return float(np.median(np.abs(p - a) / a))


def bias_pct(actual, pred) -> float:
    a, p = _arrays(actual, pred)
    return float(np.mean((p - a) / a))


def wape(actual, pred) -> float:
    a, p = _arrays(actual, pred)
    return float(np.sum(np.abs(p - a)) / np.sum(a))


def summarise(actual, pred) -> dict:
    return {"n": int(len(np.asarray(actual))), "MAE_t": mae(actual, pred), "WAPE": wape(actual, pred),
            "MAPE": mape(actual, pred), "median_APE": median_ape(actual, pred), "bias": bias_pct(actual, pred)}


def score_table(df: pd.DataFrame, pred_cols, by=None) -> pd.DataFrame:
    """Score several prediction columns against df['y_target'], optionally grouped by column(s) `by`."""
    groups = [(None, df)] if by is None else df.groupby(by, observed=True)
    rows = []
    for key, g in groups:
        for col in pred_cols:
            row = {"model": col.replace("pred_", "")}
            if by is not None:
                row.update(dict(zip([by] if isinstance(by, str) else by, key if isinstance(key, tuple) else (key,))))
            row.update(summarise(g.y_target, g[col]))
            rows.append(row)
    return pd.DataFrame(rows)


def flag_collapse(df: pd.DataFrame, frac: float = 0.01) -> pd.Series:
    """True where the answer is under `frac` of the installation's highest value in the 3 years up to the origin.

    These are mostly shutdowns or placeholder entries that no forecaster can foresee; they wreck MAPE.
    """
    peak = df[["y_origin", "y_lag1", "y_lag2"]].max(axis=1)
    return df.y_target < frac * peak


def score_groups(df: pd.DataFrame, pred_cols, by, min_n: int = 100) -> pd.DataFrame:
    """Like score_table, plus each group's share of the actual emissions, and a flag for groups under `min_n` rows.

    Small groups give noisy scores, so they are marked rather than hidden.
    """
    out = score_table(df, pred_cols, by=by)
    keys = [by] if isinstance(by, str) else list(by)
    total = df.y_target.sum()
    share = df.groupby(keys, observed=True).y_target.sum().div(total).rename("share_of_emissions")
    out = out.join(share, on=keys)
    out["small_group"] = out.n < min_n
    return out


def paired_mae_difference(df: pd.DataFrame, base_col: str, model_col: str, cluster: str = "inst_id",
                          n_boot: int = 1000, seed: int = 0) -> dict:
    """MAE(model) minus MAE(baseline), with a 95% interval from resampling whole installations.

    Rows of one installation are related (same plant, several horizons), so we resample installations, not rows.
    Negative = the model is better. If the interval contains 0 the difference could be chance.
    """
    err = (df[model_col] - df.y_target).abs() - (df[base_col] - df.y_target).abs()
    g = pd.DataFrame({"c": df[cluster].to_numpy(), "d": err.to_numpy()}).groupby("c").d.agg(["sum", "count"])
    sums, counts = g["sum"].to_numpy(), g["count"].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(n_boot, len(g)))
    boot = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    return {"diff_t": float(sums.sum() / counts.sum()), "lo": float(np.percentile(boot, 2.5)),
            "hi": float(np.percentile(boot, 97.5)), "model_better": bool(sums.sum() < 0)}
