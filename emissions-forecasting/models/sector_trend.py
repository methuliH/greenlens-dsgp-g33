"""Forecast = last year's value, adjusted by part of the sector's usual change (SRS FR21, NFR13).

For each sector and horizon, take the median of  y_target / y_origin  in the training rows (how much a typical
installation of that sector changed over that many years). Then apply only a share of it:

    forecast = y_origin * (1 + damp * (median_ratio - 1))

damp = 0 is exactly the "last year" baseline; damp = 1 applies the full sector trend. A group with fewer than
`min_n` training rows uses the all-sector median for that horizon.
"""
from __future__ import annotations

import pandas as pd


class SectorTrend:
    def __init__(self, damp: float = 0.5, min_n: int = 100):
        if not 0 <= damp <= 1:
            raise ValueError("damp must be between 0 and 1")
        self.damp, self.min_n = damp, min_n

    def fit(self, table: pd.DataFrame):
        ratio = table.y_target / table.y_origin
        self.fallback_ = ratio.groupby(table.horizon).median()
        g = ratio.groupby([table.activity_code, table.horizon])
        self.groups_ = g.median()[g.size() >= self.min_n].rename("ratio")
        return self

    def predict(self, table: pd.DataFrame) -> pd.Series:
        general = table.horizon.map(self.fallback_)
        if general.isna().any():
            raise ValueError("a horizon was not present in the training rows")
        own = table[["activity_code", "horizon"]].join(self.groups_, on=["activity_code", "horizon"]).ratio
        ratio = own.fillna(general)
        return table.y_origin * (1 + self.damp * (ratio - 1))
