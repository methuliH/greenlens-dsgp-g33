"""Tests for emissions-forecasting/models/baselines.py."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(rel, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bl = load("models/baselines.py", "baselines")
mt = load("features/model_table.py", "model_table_for_baselines")


def installation(years, base=100_000.0, step=10.0, name="A"):
    return pd.DataFrame({"inst_id": name, "year": list(years),
                         "emissions_tco2e": [base + step * i for i in range(len(list(years)))],
                         "country_code": "XX", "activity_code": "20"})


def test_last_year_is_the_origin_value():
    t, _ = mt.build_model_table(installation(range(2005, 2016)))
    out = bl.add_baselines(t)
    assert np.allclose(out.pred_last_year, out.y_origin)


def test_avg3_is_mean_of_three_calendar_years():
    d = installation(range(2005, 2016), base=100.0, step=3.0)       # 100, 103, 106, ...
    t, _ = mt.build_model_table(d)
    row = bl.add_baselines(t).query("origin_year == 2010 and horizon == 1").iloc[0]
    values = d.set_index("year").emissions_tco2e
    assert np.isclose(row.pred_avg3, values.loc[[2008, 2009, 2010]].mean())


def test_avg3_uses_available_years_when_one_is_missing():
    d = installation(range(2005, 2016), base=100.0, step=3.0)
    d = d[d.year != 2009]                                             # gap inside the window
    t, _ = mt.build_model_table(d)
    row = bl.add_baselines(t).query("origin_year == 2010 and horizon == 1").iloc[0]
    values = d.set_index("year").emissions_tco2e
    assert row.n_in_avg3 == 2
    assert np.isclose(row.pred_avg3, values.loc[[2008, 2010]].mean())


def test_baselines_never_read_the_answer():
    """Changing y_target must not change any baseline prediction."""
    t, _ = mt.build_model_table(installation(range(2005, 2020)))
    a = bl.add_baselines(t)
    b = t.copy()
    b["y_target"] = 1.0
    b = bl.add_baselines(b)
    for col in ("pred_last_year", "pred_avg3"):
        assert np.allclose(a[col], b[col])


def test_same_forecast_for_every_horizon():
    t, _ = mt.build_model_table(installation(range(2005, 2020)))
    out = bl.add_baselines(t)
    per_origin = out.groupby("origin_year").pred_last_year.nunique()
    assert (per_origin == 1).all()


def test_add_baselines_does_not_modify_its_input():
    t, _ = mt.build_model_table(installation(range(2005, 2016)))
    cols = list(t.columns)
    bl.add_baselines(t)
    assert list(t.columns) == cols


def test_loader_drops_duplicates_but_refuses_conflicting_ones(tmp_path):
    base = pd.DataFrame({"country_code": ["AA", "AA", "AA"], "eutl_id": ["1", "1", "2"], "year": [2010, 2010, 2010],
                         "emissions_tco2e": [50, 50, 70], "activity_code": ["20"] * 3, "geometry": [{"x": 1.0, "y": 2.0}] * 3})
    ok = tmp_path / "ok.parquet"
    base.to_parquet(ok)
    got = mt.load_installations(ok)
    assert len(got) == 2 and got.inst_id.tolist() == ["AA-1", "AA-2"]
    bad = base.copy()
    bad.loc[1, "emissions_tco2e"] = 51                                 # same key, different emissions
    badp = tmp_path / "bad.parquet"
    bad.to_parquet(badp)
    with pytest.raises(ValueError):
        mt.load_installations(badp)
