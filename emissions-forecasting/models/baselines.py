"""The two baselines the SRS asks every model to beat (FR24, NFR13).

  last_year  : predict that the installation emits what it emitted in the origin year.
  avg3       : predict the average of its last three calendar years (origin year and the two before it;
               if some of those years have no value, the average of the ones that exist).

Both use only columns that are known at the origin year (`y_origin`, `avg3`). They never read `y_target`,
and they give the same forecast for horizon 1, 2 and 3: a baseline has no idea how far ahead it is.
"""
from __future__ import annotations

import pandas as pd

BASELINES = {"last_year": "y_origin", "avg3": "avg3"}


def add_baselines(table: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the modelling table with one prediction column per baseline."""
    out = table.copy()
    for name, source in BASELINES.items():
        out[f"pred_{name}"] = out[source]
    return out
