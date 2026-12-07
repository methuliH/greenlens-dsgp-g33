import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import ratio_model as rm


def _table(n=400, seed=0):
    rng = np.random.default_rng(seed)
    o = rng.uniform(1_000, 100_000, n)
    return pd.DataFrame({
        "y_origin": o, "y_lag1": o * rng.uniform(.9, 1.1, n), "y_lag2": o * rng.uniform(.9, 1.1, n),
        "avg3": o * rng.uniform(.9, 1.1, n), "horizon": rng.integers(1, 4, n), "n_obs": rng.integers(5, 15, n),
        "years_since_first": rng.integers(4, 14, n), "activity_code": rng.choice([20, 29, 24], n),
        "country_code": rng.choice(["DE", "FR"], n), "y_target": o * 0.9})


def test_features_ignore_the_target():
    t = _table()
    X1, _ = rm.make_features(t)
    t2 = t.assign(y_target=t.y_target * 7)
    X2, _ = rm.make_features(t2)
    pd.testing.assert_frame_equal(X1, X2)
    assert "y_target" not in X1.columns and "target_year" not in X1.columns and "origin_year" not in X1.columns


def test_model_learns_a_constant_decline_and_predicts_non_negative():
    t = _table()
    m = rm.RatioModel(max_iter=50).fit(t)
    p = m.predict(t)
    assert (p >= 0).all() and len(p) == len(t)
    assert np.abs(p / t.y_origin - 0.9).max() < 0.02          # every row fell 10%: the model finds it


def test_unseen_category_does_not_crash():
    t = _table()
    m = rm.RatioModel(max_iter=20).fit(t)
    new = t.head(5).assign(country_code="ZZ", activity_code=99)
    assert np.isfinite(m.predict(new)).all()


def test_prediction_is_deterministic():
    t = _table()
    a = rm.RatioModel(max_iter=30).fit(t).predict(t)
    b = rm.RatioModel(max_iter=30).fit(t).predict(t)
    assert np.allclose(a, b)
