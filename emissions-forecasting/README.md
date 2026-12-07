# Emissions Forecasting

Forecasts annual verified CO2 for each EU ETS installation up to three years ahead (SRS FR21 to FR26,
UC11, NFR13 to NFR18). Forecasts are always labelled **Modelled**, never Verified.

## Status

Built step by step in `notebooks/`. Only step 1 exists so far.

| Step | Notebook / script | State |
|---|---|---|
| 1. Load and check the installation data | `notebooks/01_ets_load_and_check.ipynb` | done |
| 2. Modelling table and chronological split | | not started |
| 3. Baselines ("last year", "3-year average") | | not started |
| 4. Metrics by sector and size band | | not started |
| 5. Model that tries to beat the baseline | | not started |
| 6. Prediction intervals and coverage | | not started |
| 7. Shock years 2020 and 2022 reported separately | | not started |
| 8. Save forecasts labelled Modelled | | not started |

`evaluation/backtest_company_scope1.py` is an earlier prototype that backtests simple forecasters on
company-reported Scope 1 (not on ETS installations). It is kept for the reported-vs-ETS comparison (FR12, FR25).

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
