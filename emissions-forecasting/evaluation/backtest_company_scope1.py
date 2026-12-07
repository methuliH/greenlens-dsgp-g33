"""Backtest simple, explainable emission forecasters on the GreenLens long-format panel.

Task: for a company, predict its next reported value of an indicator (e.g. GHG_S1)
from the values it reported earlier. Rolling origin: every reported (company, year)
is a test point; models only see strictly earlier years (no leakage).

Models (all work on log values, so errors are relative):
  naive     last observed value
  drift     last value x mean annual log-change over the history (damped by --damp)
  trend5    log-linear OLS trend over the last 5 observations, extrapolated, damped
  pooled    ridge on log-change with features shared across companies (trained only on
            targets from earlier years than the test year)

Usage: python emissions-forecasting/evaluation/backtest_company_scope1.py <long.csv> [--code GHG_S1] [--clean] [--out dir]
  <long.csv> is either the raw long extract or the output of esg-extraction/normalisation/clean_emissions.py
  --clean   keep only rows with needs_review == 0
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

MIN_HIST = 3  # observations needed before a company-year becomes a test point


def load(path, code, clean):
    df = pd.read_csv(path, encoding="utf-8-sig")
    d = df[(df.indicator_code == code) & (df.disclosure_status == "reported") & df.normalised_value.gt(0)]
    if "use_for_forecast" in df.columns:  # output of esg-extraction/normalisation/clean_emissions.py
        d = d[d.use_for_forecast].assign(company=lambda x: x.series_id)  # one series per structural segment
    if clean:
        d = d[d.needs_review == 0]
    d = d[["company", "fiscal_year", "normalised_value"]].drop_duplicates(["company", "fiscal_year"])
    d["ly"] = np.log(d.normalised_value)
    return d.sort_values(["company", "fiscal_year"]).reset_index(drop=True)


def damped_sum(g, h, damp):
    """Sum of g * damp^k for k=1..h (g per-year log change)."""
    return g * sum(damp**k for k in range(1, h + 1))


def f_naive(yrs, ly, h, damp):
    return ly[-1]


def f_drift(yrs, ly, h, damp):
    g = (ly[-1] - ly[0]) / (yrs[-1] - yrs[0])
    return ly[-1] + damped_sum(g, h, damp)


def f_trend5(yrs, ly, h, damp):
    y, l = yrs[-5:], ly[-5:]
    b = np.polyfit(y, l, 1)[0]
    return ly[-1] + damped_sum(b, h, damp)


def features(yrs, ly):
    g = np.diff(ly) / np.diff(yrs)
    return [g[-1], g[-3:].mean(), g.mean(), ly[-1] - ly[-3:].mean(), np.log(len(ly))]


def ridge_fit(X, y, lam=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    w = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
    return mu, sd, w, y.mean()


def backtest(d, damp):
    # test points
    pts = []
    for co, g in d.groupby("company"):
        yrs, ly = g.fiscal_year.to_numpy(), g.ly.to_numpy()
        for i in range(MIN_HIST, len(g)):
            pts.append((co, yrs[i], yrs[i] - yrs[i - 1], yrs[:i], ly[:i], ly[i]))
    rows = []
    for co, t, h, hy, hl, actual in pts:
        r = dict(company=co, year=t, h=h, actual=actual, n_hist=len(hy))
        r["naive"] = f_naive(hy, hl, h, damp)
        r["drift"] = f_drift(hy, hl, h, damp)
        r["trend5"] = f_trend5(hy, hl, h, damp)
        # pooled: train on all earlier-year targets (target year < t)
        Xs, ys = [], []
        for co2, t2, h2, hy2, hl2, a2 in pts:
            if t2 < t and len(hy2) >= 3:
                Xs.append(features(hy2, hl2))
                ys.append((a2 - hl2[-1]) / h2)
        if len(ys) >= 20:
            mu, sd, w, ym = ridge_fit(np.array(Xs), np.array(ys))
            x = (np.array(features(hy, hl)) - mu) / sd
            r["pooled"] = hl[-1] + damped_sum(float(x @ w + ym), h, damp)
        else:
            r["pooled"] = r["naive"]
        rows.append(r)
    return pd.DataFrame(rows)


def score(bt, models):
    out = []
    for m in models:
        e = bt[m] - bt.actual  # log error
        ape = np.expm1(e).abs()
        out.append(dict(model=m, n=len(e), median_APE=ape.median(), mean_APE=ape.mean(),
                        RMSE_log=np.sqrt((e**2).mean()), bias_log=e.mean(),
                        within10=(ape <= 0.10).mean(), within25=(ape <= 0.25).mean()))
    s = pd.DataFrame(out).set_index("model")
    s["skill_vs_naive"] = 1 - s.RMSE_log / s.loc["naive", "RMSE_log"]
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--code", default="GHG_S1")
    ap.add_argument("--clean", action="store_true")
    ap.add_argument("--damp", type=float, default=0.8)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    d = load(a.csv, a.code, a.clean)
    bt = backtest(d, a.damp)
    models = ["naive", "drift", "trend5", "pooled"]
    pd.set_option("display.width", 200)
    print(f"{a.code} clean={a.clean} damp={a.damp}: {d.company.nunique()} companies, {len(d)} obs, {len(bt)} test points")
    print("\nAll horizons\n", score(bt, models).round(3).to_string())
    h1 = bt[bt.h == 1]
    print(f"\nHorizon 1 year only (n={len(h1)})\n", score(h1, models).round(3).to_string())
    print("\nBy test year (RMSE_log):")
    print(bt.assign(**{m: (bt[m] - bt.actual) ** 2 for m in models}).groupby("year")[models].mean().pow(0.5).round(3).to_string())
    worst = bt.assign(err=(bt.trend5 - bt.actual).abs()).nlargest(8, "err")[["company", "year", "h", "actual", "naive", "trend5", "err"]]
    worst[["actual", "naive", "trend5"]] = np.exp(worst[["actual", "naive", "trend5"]]).round(-3)
    print("\nWorst trend5 misses (tCO2e):\n", worst.to_string(index=False))
    if a.out:
        p = Path(a.out)
        p.mkdir(parents=True, exist_ok=True)
        bt.to_csv(p / f"backtest_{a.code}{'_clean' if a.clean else ''}.csv", index=False)


if __name__ == "__main__":
    main()
