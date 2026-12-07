"""Tests for emissions-forecasting/evaluation/backtest_company_scope1.py on synthetic series."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve().parents[1] / "evaluation" / "backtest_company_scope1.py"
spec = importlib.util.spec_from_file_location("backtest_company_scope1", SCRIPT)
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)


def make(values, company="A", start=2010):
    return pd.DataFrame({"company": company, "fiscal_year": range(start, start + len(values)),
                         "normalised_value": values, "ly": np.log(values)})


def test_test_points_need_enough_history():
    d = make([100.0] * 6)
    out = bt.backtest(d, damp=0.8)
    assert len(out) == 6 - bt.MIN_HIST
    assert out.n_hist.min() == bt.MIN_HIST


def test_flat_series_is_forecast_exactly_by_every_model():
    out = bt.backtest(make([100.0] * 8), damp=0.8)
    for m in ["naive", "drift", "trend5", "pooled"]:
        assert np.allclose(out[m], out.actual)


def test_no_future_leakage():
    """Changing the last value must not change any forecast made for an earlier year."""
    a = make([100, 98, 97, 95, 94, 92, 90, 89.0])
    b = a.copy()
    b.loc[b.index[-1], ["normalised_value", "ly"]] = [500.0, np.log(500.0)]
    fa, fb = bt.backtest(a, 0.8), bt.backtest(b, 0.8)
    earlier = fa.year < a.fiscal_year.max()
    for m in ["naive", "drift", "trend5", "pooled"]:
        assert np.allclose(fa.loc[earlier, m], fb.loc[fb.year < a.fiscal_year.max(), m])


def test_gap_is_counted_in_horizon():
    d = make([100, 99, 98, 97.0]).iloc[[0, 1, 2, 3]].copy()
    d.loc[d.index[3], "fiscal_year"] = 2015  # last value reported after a two-year gap
    out = bt.backtest(d, 0.8)
    assert out.h.iloc[0] == 3  # 2015 - 2012


def test_score_skill_is_zero_for_the_naive_model_itself():
    out = bt.backtest(make([100, 104, 99, 103, 98, 102, 97, 101.0]), 0.8)
    s = bt.score(out, ["naive", "trend5"])
    assert s.loc["naive", "skill_vs_naive"] == 0
