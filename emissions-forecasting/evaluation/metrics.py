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
