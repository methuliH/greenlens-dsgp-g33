import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

for sub in ("models", "evaluation"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / sub))
import intervals as iv
import metrics as m


def _table(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    o = rng.uniform(1_000, 100_000, n)
    size = rng.choice(["small", "big"], n)
    spread = np.where(size == "small", 0.4, 0.1)          # small installations move more
    return pd.DataFrame({"y_origin": o, "horizon": rng.integers(1, 4, n), "size_band": size,
                         "y_target": o * np.exp(rng.normal(0, spread))})


def test_coverage_matches_the_level_on_new_data_from_the_same_process():
    model = iv.RatioIntervals(level=0.8).fit(_table(seed=0))
    new = _table(seed=1)
    got = m.interval_coverage(new.join(model.predict(new))).iloc[0]
    assert got.coverage == pytest.approx(0.8, abs=0.03)
    assert got.coverage + got.below + got.above == pytest.approx(1.0)


def test_noisier_group_gets_a_wider_interval():
    t = _table()
    p = t.join(iv.RatioIntervals().fit(t).predict(t))
    w = m.interval_coverage(p, by="size_band").set_index("size_band").median_width
    assert w["small"] > 2 * w["big"]


def test_unknown_or_tiny_group_falls_back_to_horizon():
    t = _table()
    model = iv.RatioIntervals(min_n=100).fit(t)
    new = t.head(3).assign(size_band="never seen")
    out = model.predict(new)
    assert out.notna().all().all() and (out.low <= out.high).all()
    assert len(iv.RatioIntervals(min_n=10**6).fit(t).groups_) == 0


def test_bad_level_and_unknown_horizon_are_rejected():
    with pytest.raises(ValueError):
        iv.RatioIntervals(level=1.5)
    t = _table()
    with pytest.raises(ValueError):
        iv.RatioIntervals().fit(t).predict(t.head(2).assign(horizon=9))
