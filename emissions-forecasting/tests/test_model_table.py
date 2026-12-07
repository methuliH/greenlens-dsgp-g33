"""Tests for emissions-forecasting/features/model_table.py on made-up installations."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "features" / "model_table.py"
spec = importlib.util.spec_from_file_location("model_table", SCRIPT)
mt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mt)


def inst(name, years, base=100_000.0):
    return pd.DataFrame({"inst_id": name, "year": list(years),
                         "emissions_tco2e": [base + 10 * i for i in range(len(list(years)))],
                         "country_code": "XX", "activity_code": "20"})


def table(*frames, **cfg):
    c = {**mt.CONFIG, **cfg}
    t, f = mt.build_model_table(pd.concat(frames, ignore_index=True), c)
    return t, f


def test_needs_min_history_before_first_forecast():
    t, _ = table(inst("A", range(2010, 2018)))            # 8 observed years
    assert t.origin_year.min() == 2014                      # 5th observed year (2010..2014)
    assert (t.n_obs >= 5).all()


def test_installation_with_short_history_gets_no_rows():
    t, _ = table(inst("A", range(2010, 2018)), inst("B", range(2010, 2014)))  # B has 4 years
    assert "B" not in set(t.inst_id)


def test_closed_installation_has_no_forecast_past_its_last_year():
    t, _ = table(inst("A", range(2005, 2013)))             # stops reporting after 2012
    assert t.target_year.max() <= 2012
    assert t.loc[t.origin_year == 2012].empty              # nothing to forecast from its last year


def test_gap_in_target_year_drops_only_that_horizon():
    d = inst("A", range(2005, 2016))
    d = d[d.year != 2012]                                   # 2012 missing
    t, _ = table(d)
    from2010 = t[t.origin_year == 2010]
    assert 2 not in set(from2010.horizon)                   # 2010 -> 2012 has no target
    assert {1, 3} <= set(from2010.horizon)


def test_features_use_only_years_up_to_origin():
    """Changing any value after the origin must not change that row's features."""
    a = inst("A", range(2005, 2016))
    b = a.copy()
    b.loc[b.year > 2010, "emissions_tco2e"] = 9_999_999.0
    ta, _ = table(a)
    tb, _ = table(b)
    cols = ["y_origin", "y_lag1", "y_lag2", "avg3", "n_obs", "years_since_first"]
    ka = ta[ta.origin_year <= 2010].set_index(["inst_id", "origin_year", "horizon"])[cols]
    kb = tb[tb.origin_year <= 2010].set_index(["inst_id", "origin_year", "horizon"])[cols]
    pd.testing.assert_frame_equal(ka.sort_index(), kb.sort_index())


def test_split_is_decided_by_target_year():
    t, _ = table(inst("A", range(2005, 2026)))
    mt.check_no_leakage(t)
    assert set(t.split) == {"train", "val", "test"}
    assert t[t.target_year <= 2020].split.eq("train").all()
    assert t[t.target_year.between(2021, 2022)].split.eq("val").all()
    assert t[t.target_year >= 2023].split.eq("test").all()


def test_leakage_check_catches_a_target_in_the_wrong_split():
    t, _ = table(inst("A", range(2005, 2026)))
    mt.check_no_leakage(t)                                  # a correct table passes
    bad = t.copy()
    bad.loc[bad.target_year == 2012, "split"] = "test"      # a 2012 target labelled as test data
    with pytest.raises(AssertionError):
        mt.check_no_leakage(bad)
    bad2 = t.copy()
    bad2.loc[bad2.target_year == 2024, "split"] = "train"   # a 2024 target labelled as training data
    with pytest.raises(AssertionError):
        mt.check_no_leakage(bad2)


def test_funnel_adds_up():
    t, f = table(inst("A", range(2005, 2020)), inst("B", range(2010, 2014)))
    assert f["questions_possible"] - f["questions_no_target"] == f["rows"] == len(t)
    assert f["origins_observed"] == 15 + 4


def test_size_band_follows_origin_value():
    small = inst("S", range(2005, 2016), base=1_000.0)
    big = inst("B", range(2005, 2016), base=2_000_000.0)
    t, _ = table(small, big)
    assert set(t[t.inst_id == "S"].size_band.astype(str)) == {"<25kt"}
    assert set(t[t.inst_id == "B"].size_band.astype(str)) == {">=500kt"}
    assert not t.y_origin.isna().any() and not np.isinf(t.y_origin).any()
