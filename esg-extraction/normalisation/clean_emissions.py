"""Clean the GreenLens long-format ESG extract for forecasting. Nothing is deleted: every
row is kept and gets flags, so each exclusion stays traceable (NFR02/NFR03).

Usage: python esg-extraction/normalisation/clean_emissions.py <long.csv> [--out data/interim/long_clean_v1.csv]

Added columns
  missing_reason   reported | no_source_report | not_found_in_pack | not_disclosed
  label_caveat     notes say the number is not a true value of this indicator
  break_note       notes mention a restatement / scope or method change / spin-off
  boundary_change  boundary label differs from the company's previous reported value
  big_jump         |log change| per year > 0.35 vs previous reported value (context only)
  quality_tier     A clean | B needs review / restated comparative | C caveat or break | X unusable
  series_id        company#n, n increases after each boundary_change or break_note year,
                   so a forecast never uses history from before a structural break
  use_for_forecast reported, positive, tier A or B
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

CAVEAT = re.compile(r"labelled gwp|not scope 1|not labelled scope|not full scope|fossil-fuel co2 only|"
                    r"check unit|over 5x|not the same as|excluding tertiary", re.I)
BREAK = re.compile(r"scope change|method change|spun off|spin-off|merger|divest|"
                   r"estimation methods reviewed", re.I)
JUMP = 0.35
KNOWN = set()  # (company, fiscal_year) pairs from known_breaks.csv; a new series starts in that year


def missing_reason(r):
    if r.disclosure_status == "reported":
        return "reported"
    if r.disclosure_status == "not_reported":
        return "not_disclosed"
    return "no_source_report" if "No report text" in str(r.notes) else "not_found_in_pack"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--out", default="data/interim/long_clean_v1.csv")
    a = ap.parse_args()

    global KNOWN
    kb = pd.read_csv(Path(__file__).with_name("known_breaks.csv"))
    KNOWN = set(zip(kb.company, kb.fiscal_year))  # corporate events the boundary label doesn't show

    df = pd.read_csv(a.csv, encoding="utf-8-sig")
    df["known_break"] = False
    df["missing_reason"] = df.apply(missing_reason, axis=1)
    rep = df.missing_reason.eq("reported")
    notes = df.notes.fillna("")
    df["label_caveat"] = rep & notes.str.contains(CAVEAT)
    df["break_note"] = rep & notes.str.contains(BREAK)

    df = df.sort_values(["company", "indicator_code", "fiscal_year"]).reset_index(drop=True)
    rep = df.missing_reason.eq("reported")  # recompute: the sort above reordered the rows
    df["boundary_change"] = False
    df["big_jump"] = False
    df["series_id"] = ""
    for (co, code), g in df[rep & df.normalised_value.gt(0)].groupby(["company", "indicator_code"]):
        b = g.boundary.fillna("<none>")
        chg = (b != b.shift()) & b.shift().notna()
        gap = g.fiscal_year.diff().clip(lower=1)
        dl = np.log(g.normalised_value).diff().abs() / gap
        df.loc[g.index, "boundary_change"] = chg
        df.loc[g.index, "big_jump"] = (dl > JUMP).fillna(False)
        known = g.fiscal_year.map(lambda y: (co, y) in KNOWN)
        df.loc[g.index, "known_break"] = known
        seg = (chg | g.break_note | known).cumsum()
        df.loc[g.index, "series_id"] = [f"{co}|{code}#{n}" for n in seg]

    tier = np.where(~rep, "X", np.where(df.label_caveat | df.break_note | df.boundary_change, "C",
                    np.where((df.needs_review == 1) | (df.from_later_report == "yes"), "B", "A")))
    df["quality_tier"] = tier
    df["use_for_forecast"] = rep & df.normalised_value.gt(0) & df.quality_tier.isin(["A", "B"])

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, encoding="utf-8")
    print(f"wrote {out}: {len(df)} rows")
    print("\nmissing_reason:", df.missing_reason.value_counts().to_dict())
    print("quality_tier  :", df.quality_tier.value_counts().to_dict())
    s1 = df[df.indicator_code == "GHG_S1"]
    print("\nGHG_S1 tiers  :", s1.quality_tier.value_counts().to_dict(), "| use_for_forecast:", int(s1.use_for_forecast.sum()))
    print("GHG_S1 segments:", s1[s1.series_id != ""].series_id.nunique(), "series from", s1.company.nunique(), "companies")


if __name__ == "__main__":
    main()
