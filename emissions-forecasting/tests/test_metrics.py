"""Tests for emissions-forecasting/evaluation/metrics.py with numbers checked by hand."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "evaluation" / "metrics.py"
spec = importlib.util.spec_from_file_location("metrics", SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

ACTUAL = [100.0, 200.0, 400.0]
PRED = [110.0, 180.0, 400.0]        # errors +10, -20, 0 -> % errors +10%, -10%, 0%


def test_mae():
    assert m.mae(ACTUAL, PRED) == pytest.approx(10.0)                    # (10 + 20 + 0) / 3


def test_mape_and_median_ape():
    assert m.mape(ACTUAL, PRED) == pytest.approx((0.10 + 0.10 + 0.0) / 3)
    assert m.median_ape(ACTUAL, PRED) == pytest.approx(0.10)


def test_wape_weights_by_emissions():
    assert m.wape(ACTUAL, PRED) == pytest.approx(30.0 / 700.0)               # total miss / total actual
    # a big miss on a tiny installation barely moves WAPE but dominates MAPE
    a, p = [1.0, 1000.0], [10.0, 1000.0]
    assert m.wape(a, p) == pytest.approx(9.0 / 1001.0)
    assert m.mape(a, p) == pytest.approx(4.5)


def test_bias_sign():
    assert m.bias_pct(ACTUAL, PRED) == pytest.approx(0.0)                # +10% and -10% cancel
    assert m.bias_pct([100.0], [150.0]) > 0                              # too high is positive
    assert m.bias_pct([100.0], [50.0]) < 0


def test_perfect_forecast_scores_zero():
    s = m.summarise(ACTUAL, ACTUAL)
    assert s["MAE_t"] == 0 and s["WAPE"] == 0 and s["MAPE"] == 0 and s["bias"] == 0 and s["n"] == 3


def test_rejects_zero_actuals_and_length_mismatch():
    with pytest.raises(ValueError):
        m.mape([0.0, 1.0], [1.0, 1.0])
    with pytest.raises(ValueError):
        m.mae([1.0, 2.0], [1.0])


def test_score_table_groups_correctly():
    df = pd.DataFrame({"y_target": [100.0, 100.0, 200.0, 200.0], "horizon": [1, 1, 2, 2],
                       "pred_a": [110.0, 90.0, 200.0, 200.0], "pred_b": [100.0, 100.0, 220.0, 180.0]})
    out = m.score_table(df, ["pred_a", "pred_b"], by="horizon").set_index(["horizon", "model"])
    assert out.loc[(1, "a"), "MAE_t"] == pytest.approx(10.0)
    assert out.loc[(2, "a"), "MAE_t"] == pytest.approx(0.0)
    assert out.loc[(2, "b"), "MAE_t"] == pytest.approx(20.0)
    assert np.isclose(out.loc[(1, "b"), "MAPE"], 0.0)


def _frame():
    import pandas as pd
    return pd.DataFrame({
        "y_origin": [100.0, 100.0, 50.0, 50.0], "y_lag1": [90.0, 100.0, 50.0, 50.0], "y_lag2": [100.0, 100.0, 50.0, 50.0],
        "y_target": [0.5, 1.5, 55.0, 45.0], "pred_a": [100.0, 100.0, 50.0, 50.0],
        "g": ["x", "x", "y", "y"]})


def test_flag_collapse_uses_three_year_peak():
    f = _frame()
    assert m.flag_collapse(f).tolist() == [True, False, False, False]      # 0.5 < 1% of 100; 1.5 is not
    f.loc[1, ["y_origin", "y_lag1", "y_lag2"]] = [0.1, 0.1, 150.0]          # origin tiny but peak 150: 1.5 is 1% of 150
    assert m.flag_collapse(f).tolist() == [True, False, False, False]
    assert not m.flag_collapse(f, frac=0.005).iloc[1]


def test_score_groups_shares_and_small_flag():
    f = _frame()
    r = m.score_groups(f, ["pred_a"], by="g", min_n=3)
    assert r.share_of_emissions.sum() == pytest.approx(1.0)
    assert r.small_group.all()                                             # both groups have 2 rows
    assert not m.score_groups(f, ["pred_a"], by="g", min_n=2).small_group.any()
    assert set(r.g) == {"x", "y"}


def test_paired_difference_sign_and_interval():
    import pandas as pd
    n = 200
    f = pd.DataFrame({"inst_id": [f"i{k // 2}" for k in range(n)], "y_target": [100.0] * n,
                      "base": [110.0] * n, "good": [104.0] * n, "bad": [130.0] * n})
    g = m.paired_mae_difference(f, "base", "good", n_boot=200)
    assert g["diff_t"] == pytest.approx(-6.0) and g["model_better"] and g["hi"] < 0
    b = m.paired_mae_difference(f, "base", "bad", n_boot=200)
    assert b["diff_t"] == pytest.approx(20.0) and not b["model_better"] and b["lo"] > 0
    same = m.paired_mae_difference(f, "base", "base", n_boot=50)
    assert same["diff_t"] == 0 and not same["model_better"]
