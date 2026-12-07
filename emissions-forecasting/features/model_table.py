"""Build the modelling table for the EU ETS installation forecast (SRS FR21, NFR15).

One row = one forecast question: "standing at the end of year `origin_year`, what will this
installation emit `horizon` years later?"  Every feature uses only years <= origin_year, and the split
is decided by the *target* year, so no row can see the future.

Rules (all recorded in CONFIG so a run can be reproduced):
  * an installation becomes forecastable once it has at least MIN_HISTORY observed years up to and
    including the origin year, and it has a value in the origin year;
  * a row exists only if the target year has an observed value (a closed installation has no target,
    so it gets no forecast, see UC11 E2);
  * split by target year: train <= TRAIN_END, validation <= VAL_END, test afterwards.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CONFIG = {
    "min_history": 5,          # observed years needed up to and including the origin year
    "horizons": (1, 2, 3),     # years ahead (SRS FR21)
    "train_end": 2020,         # last target year in train
    "val_end": 2022,           # last target year in validation (2021-2022)
    "test_years": (2023, 2025),  # target years held out for the final test
    "size_edges_t": (0, 25_000, 100_000, 500_000, np.inf),  # 25 kt = ETS small-emitter threshold
    "size_labels": ("<25kt", "25-100kt", "100-500kt", ">=500kt"),
}


def assign_split(target_year, cfg=CONFIG):
    """Split by target year only."""
    t = np.asarray(target_year)
    return np.where(t <= cfg["train_end"], "train", np.where(t <= cfg["val_end"], "val", "test"))


def build_model_table(df: pd.DataFrame, cfg: dict = CONFIG):
    """df needs: inst_id, year, emissions_tco2e, country_code, activity_code (one row per installation-year).

    Returns (table, funnel). `funnel` counts how many candidate origins are lost at each rule.
    """
    assert not df.duplicated(["inst_id", "year"]).any(), "one row per installation-year required"
    y = df.pivot(index="inst_id", columns="year", values="emissions_tco2e")
    years = list(range(int(y.columns.min()), int(y.columns.max()) + 1))
    y = y.reindex(columns=years)
    meta = df.drop_duplicates("inst_id").set_index("inst_id")[["country_code", "activity_code"]]

    n_obs = y.notna().cumsum(axis=1)                       # observed years up to and including each year
    first_year = y.notna().idxmax(axis=1)                   # first observed year per installation
    parts = []
    # origins = installation-years with a value; questions = (origin, horizon) pairs that fit inside the data
    funnel = dict(origins_observed=0, origins_short_history=0, questions_possible=0, questions_no_target=0, rows=0)

    for t in years:
        has_value = y[t].notna()
        enough = n_obs[t] >= cfg["min_history"]
        funnel["origins_observed"] += int(has_value.sum())
        funnel["origins_short_history"] += int((has_value & ~enough).sum())
        origin = has_value & enough
        win = [c for c in (t - 2, t - 1, t) if c in y.columns]
        avg3 = y.loc[:, win].mean(axis=1)
        n_avg3 = y.loc[:, win].notna().sum(axis=1)
        for h in cfg["horizons"]:
            if t + h not in y.columns:
                continue
            target = y[t + h]
            keep = origin & target.notna()
            funnel["questions_possible"] += int(origin.sum())
            funnel["questions_no_target"] += int((origin & target.isna()).sum())
            if not keep.any():
                continue
            k = y.index[keep]
            parts.append(pd.DataFrame({
                "inst_id": k,
                "origin_year": t,
                "horizon": h,
                "target_year": t + h,
                "y_origin": y.loc[k, t].to_numpy(),
                "y_lag1": y.loc[k, t - 1].to_numpy() if (t - 1) in y.columns else np.nan,
                "y_lag2": y.loc[k, t - 2].to_numpy() if (t - 2) in y.columns else np.nan,
                "avg3": avg3.loc[k].to_numpy(),
                "n_in_avg3": n_avg3.loc[k].to_numpy(),
                "n_obs": n_obs.loc[k, t].to_numpy(),
                "years_since_first": (t - first_year.loc[k]).to_numpy(),
                "y_target": target.loc[k].to_numpy(),
            }))

    table = pd.concat(parts, ignore_index=True).join(meta, on="inst_id")
    table["split"] = assign_split(table.target_year, cfg)
    table["size_band"] = pd.cut(table.y_origin, cfg["size_edges_t"], labels=cfg["size_labels"], right=False)
    funnel["rows"] = len(table)
    return table, funnel


def check_no_leakage(table: pd.DataFrame, cfg: dict = CONFIG) -> None:
    """Raise if any split rule is broken. Cheap enough to call every time the table is built."""
    assert (table.target_year > table.origin_year).all(), "target must come after the origin"
    assert (table.target_year - table.origin_year == table.horizon).all()
    assert (table.n_obs >= cfg["min_history"]).all(), "history rule broken"
    tr, va, te = (table[table.split == s] for s in ("train", "val", "test"))
    assert tr.target_year.max() <= cfg["train_end"]
    assert va.target_year.min() > cfg["train_end"] and va.target_year.max() <= cfg["val_end"]
    assert te.target_year.min() > cfg["val_end"]


def load_installations(path) -> pd.DataFrame:
    """Read the ETS Parquet file and return one row per installation-year.

    Duplicate installation-years exist in the source (identical emissions, two coordinates); we first prove the
    emissions agree, then keep one row. Raises if a duplicate has different emissions.
    """
    raw = pd.read_parquet(path)
    raw["inst_id"] = raw.country_code.astype(str) + "-" + raw.eutl_id.astype(str)
    key = ["inst_id", "year"]
    if not (raw.groupby(key).emissions_tco2e.nunique() == 1).all():
        raise ValueError("duplicate installation-years with different emissions: investigate")
    cols = ["inst_id", "year", "emissions_tco2e", "country_code", "activity_code"]
    return raw.sort_values(key).drop_duplicates(key)[cols].reset_index(drop=True)
