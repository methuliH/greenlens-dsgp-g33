"""Prediction intervals for the installation forecast (SRS FR22, NFR14).

Idea: look at how much installations like this one actually changed in the past. For each group (for example size band
and horizon) take the quantiles of  y_target / y_origin  in the training rows, then scale by the installation's own
origin value:

    low  = y_origin * q_low        high = y_origin * q_high

For an 80% interval q_low and q_high are the 10th and 90th percentiles. No distribution is assumed, and the interval is
centred on what really happened after "last year", so it can sit mostly below the point forecast when emissions
usually fall.

Groups are always split by horizon. A group with fewer than `min_n` training rows falls back to the horizon-only quantiles.
"""
from __future__ import annotations

import pandas as pd


class RatioIntervals:
    def __init__(self, level: float = 0.80, by=("size_band",), min_n: int = 500):
        if not 0 < level < 1:
            raise ValueError("level must be between 0 and 1")
        self.level, self.by, self.min_n = level, list(by), min_n

    def _keys(self, table):
        return table[self.by + ["horizon"]].astype({c: str for c in self.by})

    def fit(self, table: pd.DataFrame):
        tail = (1 - self.level) / 2
        d = self._keys(table).assign(ratio=(table.y_target / table.y_origin).to_numpy())

        def quantiles(cols):
            g = d.groupby(cols).ratio
            return pd.DataFrame({"q_low": g.quantile(tail), "q_high": g.quantile(1 - tail), "n": g.size()})

        self.fallback_ = quantiles(["horizon"])
        q = quantiles(self.by + ["horizon"])
        self.groups_ = q[q.n >= self.min_n]
        return self

    def predict(self, table: pd.DataFrame) -> pd.DataFrame:
        """Return low and high (tonnes), aligned with `table`."""
        keys = self._keys(table)
        own = keys.join(self.groups_, on=self.by + ["horizon"])
        general = keys.join(self.fallback_, on="horizon")
        if general.q_low.isna().any():
            raise ValueError("a horizon was not present in the training rows")
        q_low = own.q_low.fillna(general.q_low)
        q_high = own.q_high.fillna(general.q_high)
        return pd.DataFrame({"low": table.y_origin * q_low, "high": table.y_origin * q_high}, index=table.index)
