# Emissions Forecasting

Forecasts annual verified CO2 for each EU ETS installation up to three years ahead (SRS FR21 to FR26,
UC11, NFR13 to NFR18). Forecasts are always labelled **Modelled**, never Verified.

## Status

Built step by step in `notebooks/`. Steps 1 to 6 are done.

| Step | Notebook / script | State |
|---|---|---|
| 1. Load and check the installation data | `notebooks/01_ets_load_and_check.ipynb` | done |
| 2. Modelling table and chronological split | `notebooks/02_ets_model_table.ipynb`, `features/model_table.py` | done |
| 3. Baselines ("last year", "3-year average") | `notebooks/03_ets_baselines.ipynb`, `models/baselines.py`, `evaluation/metrics.py` | done |
| 4. Metrics by sector and size band | `notebooks/04_ets_metrics_by_group.ipynb` | done |
| 5. Model that tries to beat the baseline | `notebooks/05_ets_model_vs_baseline.ipynb`, `models/ratio_model.py` | done: model does not beat "last year" |
| 5b. Sector-trend adjustment | `notebooks/05b_ets_sector_trend.ipynb`, `models/sector_trend.py` | done: current point forecast |
| 6. Prediction intervals and coverage | `notebooks/06_ets_prediction_intervals.ipynb`, `models/intervals.py` | done |
| 7. Shock years 2020 and 2022 reported separately | | not started |
| 8. Save forecasts labelled Modelled | | not started |

`evaluation/backtest_company_scope1.py` is an earlier prototype that backtests simple forecasters on
company-reported Scope 1 (not on ETS installations). It is kept for the reported-vs-ETS comparison (FR12, FR25).

## Decisions fixed in step 2

| Setting | Value |
|---|---|
| Minimum history | 5 observed years up to the year we forecast from |
| Horizons | 1, 2 and 3 years ahead |
| Split (by target year) | train up to 2020, validation 2021 to 2022, test 2023 to 2025 |
| Size bands | under 25 kt, 25 to 100 kt, 100 to 500 kt, 500 kt and over (at the forecast origin) |

The settings live in `features/model_table.py` (`CONFIG`) and are saved with the table as
`data/processed/ets_model_table_v1.json` (git-ignored) so a run can be reproduced. Installations that are too new
to meet the history rule are shown as "Insufficient history", not forecast. Validation contains the 2022 shock year,
so validation scores should be read with that in mind.

## Baseline result (step 3, validation 2021 to 2022 only)

| Baseline | WAPE | Median error | MAE (t) |
|---|---|---|---|
| Last year | 0.220 | 15.4% | 37,431 |
| 3-year average | 0.235 | 15.5% | 39,975 |

"Last year" is the baseline a model must beat (NFR13). Plain MAPE is dominated by 407 rows where the installation
collapsed to under 1% of its recent peak, so WAPE and median error are the headline measures. The test years
2023 to 2025 have not been scored.

## Where the baselines are weak (step 4, validation only)

Small installations (under 25 kt) are hardest (WAPE 0.338 vs 0.207 to 0.223 for larger bands) but hold only 3% of emissions.
Combustion of fuels holds 61% of emissions with WAPE 0.257; combustion at 500 kt and over alone is 48% of emissions with
WAPE 0.244 and forecasts about 62% too high on average, so it is the main target for step 5. Error grows with horizon in
every size band. "Last year" beats the 3-year average in every size band, so one baseline is enough.

## Model vs baseline (step 5, validation only)

A gradient-boosted model of the year-on-year ratio does **not** beat "last year" on MAE in 2021 to 2022 (36,827 t for last
year, 40,370 t for the equal-weight model, 42,929 t for the tonnes-weighted one; both gaps are outside the bootstrap
interval). By NFR13 the baseline is used for now. In a calm period (train to 2016, score 2017 to 2019) the tonnes-weighted
model does win by about 5%, so the signal is small and shocks wipe it out. The test years have not been scored.

## Sector-trend adjustment (step 5b)

Forecast = last year, plus 0.75 of the sector's usual change over that horizon. The share was chosen on 2014-2016 and
2017-2019 (about 3% better than "last year"). On validation 2021 to 2022 the gain is 1.1% on MAE (36,430 vs 36,827 t),
all of it from three years ahead; one and two years ahead are slightly worse and the median error is unchanged. It is
the chosen point forecast under NFR13, subject to the final test on 2023 to 2025.

## Prediction intervals (step 6, validation only)

80% intervals from past year-on-year ratios, grouped by sector, size band and horizon. Observed coverage is 79.4%
(78.9% weighted by emissions) and every size band is within 77.9% to 83.0%, which meets NFR14. By sector 17 of 24 are
within 70% to 90%; the other 7 are over-covered (ranges wider than needed). The ranges are wide: the median width is
0.96 of the installation's own emissions. The grouping was chosen on validation, so the test years remain the
independent check.

## Data

Raw data is not committed (`data/raw/` is git-ignored). Put these files in `data/raw/eu_ets/`:

| File | Source | Licence |
|---|---|---|
| `emissions-geo.parquet` | [data.gouv.fr: EU ETS installation emissions](https://www.data.gouv.fr/datasets/emissions-de-gaz-a-effet-de-serre-des-installations-soumises-a-quota-de-lue), resource "Emissions 2005-2025 geolocalisees, format GeoParquet" | CC-BY (credit the dataset and the EU Union Registry) |
| `eu-ets-sector-emissions.csv` | [datahub.io: EU ETS data](https://datahub.io/core/eu-emissions-trading-system) | public domain (PDDL) |

Direct link for the Parquet file (snapshot of 2026-06-21, 2,579,736 bytes):
`https://static.data.gouv.fr/resources/emissions-de-gaz-a-effet-de-serre-des-installations-soumises-a-quota-de-lue/20260621-120812/emissions-geo.parquet`

SHA-1 of the file the notebook was developed against: `0638a706a2135d2b60a4b2c84dc679105d9d8d97`.
The portal lists a different checksum for this resource. The size matches and repeated downloads give
the same hash, so the listed value looks stale; the notebook prints the hash of whatever file it reads.

## Known data issues (found in step 1)

- 11,568 installation-years appear twice, with identical emissions and slightly different coordinates
  (almost all British installations). The notebook keeps one row per installation-year.
- Installation sums are typically 3% to 13% below the published sector totals (median per sector) in the early years
  and up to 9% above in 2025; single sector-years are further out (bulk chemicals is 36% below in its worst year).
  The cause is not yet established.
- Histories are uneven: 1,248 of 15,991 installations have only 1 to 2 years of data.

## Running the notebook

```
pip install pandas numpy matplotlib pyarrow jupyterlab
jupyter lab emissions-forecasting/notebooks/01_ets_load_and_check.ipynb
```
