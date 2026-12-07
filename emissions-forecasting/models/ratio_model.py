"""A gradient-boosted model that forecasts the *change* from the origin year (SRS FR21).

Instead of predicting tonnes directly, it predicts the ratio  y_target / y_origin  ("how much will it change?"), then
multiplies back:  forecast = y_origin * predicted_ratio.  This keeps a 5 t installation and a 5 Mt one on the same scale.

Features use only what is known at the origin year (the same rule as the baselines). Calendar year is deliberately not a
feature: the model is trained on years up to 2020 and must work in 2021 and later, so it must not learn year-specific effects.

Loss: absolute error, with each row weighted by y_origin. Since |forecast - actual| = y_origin * |ratio_hat - ratio|, this
minimises the mean absolute error in *tonnes*, which is the measure NFR13 uses. With weight_by_size=False every installation
counts equally instead (closer to a typical percentage error).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

NUMERIC = ["log_y_origin", "log_lag1_ratio", "log_lag2_ratio", "log_avg3_ratio", "horizon", "n_obs", "years_since_first"]
CATEGORICAL = ["activity_code", "country_code"]
FEATURES = NUMERIC + CATEGORICAL
PARAMS = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=100, l2_regularization=1.0,
              early_stopping=False, random_state=0)


def make_features(table: pd.DataFrame, categories: dict | None = None):
    """Build the feature matrix from origin-side columns only. Returns (X, categories)."""
    o = table.y_origin.to_numpy(dtype=float)
    X = pd.DataFrame({
        "log_y_origin": np.log(o),
        "log_lag1_ratio": np.log(table.y_lag1.to_numpy(dtype=float) / o),
        "log_lag2_ratio": np.log(table.y_lag2.to_numpy(dtype=float) / o),
        "log_avg3_ratio": np.log(table.avg3.to_numpy(dtype=float) / o),
        "horizon": table.horizon.to_numpy(),
        "n_obs": table.n_obs.to_numpy(),
        "years_since_first": table.years_since_first.to_numpy(),
    }, index=table.index)
    if categories is None:
        categories = {c: sorted(table[c].astype(str).unique()) for c in CATEGORICAL}
    for c in CATEGORICAL:                       # a value never seen in training becomes "missing", not an error
        X[c] = pd.Categorical(table[c].astype(str), categories=categories[c])
    return X, categories


class RatioModel:
    def __init__(self, weight_by_size: bool = True, **params):
        self.weight_by_size = weight_by_size
        self.params = {**PARAMS, **params}

    def fit(self, table: pd.DataFrame):
        X, self.categories_ = make_features(table)
        ratio = table.y_target.to_numpy(dtype=float) / table.y_origin.to_numpy(dtype=float)
        w = table.y_origin.to_numpy(dtype=float) if self.weight_by_size else None
        self.model_ = HistGradientBoostingRegressor(loss="absolute_error", categorical_features="from_dtype", **self.params)
        self.model_.fit(X, ratio, sample_weight=w)
        return self

    def predict(self, table: pd.DataFrame) -> np.ndarray:
        X, _ = make_features(table, self.categories_)
        ratio = np.clip(self.model_.predict(X), 0.0, None)   # emissions cannot be negative
        return table.y_origin.to_numpy(dtype=float) * ratio
