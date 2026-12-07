import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import sector_trend as st


def _table():
    # sector 20 halves, sector 29 is flat; 150 rows each
    return pd.DataFrame({"activity_code": [20] * 150 + [29] * 150, "horizon": 1, "y_origin": 100.0,
                         "y_target": [50.0] * 150 + [100.0] * 150})


def test_damp_zero_is_the_last_year_baseline():
    t = _table()
    assert (st.SectorTrend(damp=0).fit(t).predict(t) == t.y_origin).all()


def test_half_of_the_sector_change_is_applied():
    t = _table()
    p = st.SectorTrend(damp=0.5).fit(t).predict(t)
    assert p.iloc[0] == pytest.approx(75.0)      # sector falls 50%, we apply 25%
    assert p.iloc[-1] == pytest.approx(100.0)    # flat sector stays flat


def test_small_or_unknown_sector_uses_the_all_sector_median():
    t = _table()
    model = st.SectorTrend(damp=1.0, min_n=100).fit(t)
    new = t.head(1).assign(activity_code=99)
    assert model.predict(new).iloc[0] == pytest.approx(75.0)   # median of all ratios (0.5 and 1.0)


def test_prediction_does_not_read_the_target():
    t = _table()
    model = st.SectorTrend().fit(t)
    pd.testing.assert_series_equal(model.predict(t), model.predict(t.drop(columns="y_target")))


def test_bad_input_is_rejected():
    with pytest.raises(ValueError):
        st.SectorTrend(damp=2)
    t = _table()
    with pytest.raises(ValueError):
        st.SectorTrend().fit(t).predict(t.head(1).assign(horizon=3))
