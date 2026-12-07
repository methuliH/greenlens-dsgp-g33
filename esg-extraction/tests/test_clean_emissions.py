"""Tests for esg-extraction/normalisation/clean_emissions.py on a tiny made-up table."""
import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "normalisation" / "clean_emissions.py"


def run_cleaning(rows, tmp_path, monkeypatch):
    base = dict(country="X", indicator="Scope 1", disclosure_status="reported", needs_review=0.0,
                from_later_report="no", boundary="Group", notes="")
    df = pd.DataFrame([{**base, **r} for r in rows])
    src, out = tmp_path / "in.csv", tmp_path / "out.csv"
    df.to_csv(src, index=False)
    spec = importlib.util.spec_from_file_location("clean_emissions", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(sys, "argv", ["clean_emissions.py", str(src), "--out", str(out)])
    mod.main()
    return pd.read_csv(out).set_index(["company", "fiscal_year"])


def row(company, year, value=100.0, **kw):
    return dict(company=company, fiscal_year=year, indicator_code="GHG_S1", normalised_value=value, **kw)


def test_every_row_is_kept_and_tiers_are_assigned(tmp_path, monkeypatch):
    rows = [
        row("A", 2020),                                             # clean
        row("A", 2021, needs_review=1.0),                           # needs review
        row("A", 2022, notes="Labelled GWP, not Scope 1."),         # caveat
        row("A", 2023, value=None, disclosure_status="unclear", notes="Not found in pack"),
        row("A", 2024, value=None, disclosure_status="not_reported", notes="Not disclosed"),
        row("A", 2025, value=None, disclosure_status="unclear", notes="No report text for this year"),
    ]
    out = run_cleaning(rows, tmp_path, monkeypatch)
    assert len(out) == 6, "no row may be deleted"
    assert out.loc[("A", 2020), "quality_tier"] == "A"
    assert out.loc[("A", 2021), "quality_tier"] == "B"
    assert out.loc[("A", 2022), "quality_tier"] == "C"
    assert out.loc[("A", 2023), "missing_reason"] == "not_found_in_pack"
    assert out.loc[("A", 2024), "missing_reason"] == "not_disclosed"
    assert out.loc[("A", 2025), "missing_reason"] == "no_source_report"
    assert out.loc[("A", 2023), "quality_tier"] == "X"
    assert list(out.use_for_forecast) == [True, True, False, False, False, False]


def test_boundary_change_starts_a_new_series(tmp_path, monkeypatch):
    rows = [row("B", 2018, boundary="Group"), row("B", 2019, boundary="Group"),
            row("B", 2020, boundary="Group after spin-off"), row("B", 2021, boundary="Group after spin-off")]
    out = run_cleaning(rows, tmp_path, monkeypatch)
    ids = out.series_id.tolist()
    assert ids[0] == ids[1] and ids[2] == ids[3] and ids[1] != ids[2]
    assert bool(out.loc[("B", 2020), "boundary_change"]) and out.loc[("B", 2020), "quality_tier"] == "C"


def test_known_break_from_csv_starts_a_new_series(tmp_path, monkeypatch):
    kb = pd.read_csv(SCRIPT.with_name("known_breaks.csv"))
    company, year = kb.iloc[0].company, int(kb.iloc[0].fiscal_year)
    rows = [row(company, y) for y in (year - 1, year, year + 1)]
    out = run_cleaning(rows, tmp_path, monkeypatch)
    assert bool(out.loc[(company, year), "known_break"])
    assert out.loc[(company, year - 1), "series_id"] != out.loc[(company, year), "series_id"]


def test_later_report_comparatives_are_tier_b(tmp_path, monkeypatch):
    out = run_cleaning([row("C", 2020, from_later_report="yes")], tmp_path, monkeypatch)
    assert out.loc[("C", 2020), "quality_tier"] == "B"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__]))
