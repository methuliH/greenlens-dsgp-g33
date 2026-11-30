# ESG Extraction

Turns company annual and sustainability reports (PDF/XLSX) into a table of **19 ESG indicators per company per year
(2010–2025)**. Every value is traceable to its report, page and a short verbatim quote (SRS FR02–FR04, NFR02).

**Status:** 31 companies done. The final dataset has 3,930 values. They are LLM-extracted and not yet human-checked.

## Folder layout

| Folder | What is in it |
|---|---|
| `ingest/` | Getting reports and their text: `download_all.py`, `fetch_sources.py`, `extract_pages.py`, plus `sources/` (the list of report links) |
| `llm_pipeline/` | Choosing the pages the LLM reads (token reduction): `page_select.py`, `build_packs.py`, `followup19.py`, `pass2_packs.py`, `packs11.py`, `page_dump.py` |
| `normalisation/` | Checking and merging the results into the team format: `validate19.py`, `build_final.py` |
| `evaluation/` | Rule-based baseline and accuracy scoring: `candidates.py`, `rule_extract.py`, `score.py`, `coverage.py` |
| `paths.py` | Where reports, caches and results live (shared by all scripts) |
| `CODE_GUIDE.md` | What every script does and why, in detail |
| `PROGRESS_LOG.md` | Dated record of the work, including what was done before the repo existed |

Related files elsewhere in the repo:
- `docs/design/esg_indicators_spec.md`: the 19 indicators, units and extraction rules
- `docs/findings/esg_extraction_results.md`: method comparison, token reduction, coverage and comparability warnings
- `data/processed/esg-extraction/`: all results (see below)

## Setup

```bash
pip install -r esg-extraction/requirements.txt
set GREENLENS_REPORTS=C:\path\to\reports      # one sub-folder per company; reports are not stored in git
```

Without the variable, reports are expected in `data/raw/reports/`. Caches and reading packs go to
`data/interim/esg-extraction/`. Both folders are ignored by git.

## Running the pipeline

```bash
cd esg-extraction/ingest
python download_all.py [Company ...]          # download missing reports
python extract_pages.py <Company> ...         # cache page text
cd ../llm_pipeline
python -c "import build_packs as b; b.build('<Company>')"   # pass-1 reading pack
python pass2_packs.py [Company ...]           # pass-2 packs for indicators still missing
#   -> an LLM reads each pack and fills the 19-indicator CSV (see the spec)
cd ../normalisation
python validate19.py <folder of CSVs> <combined.csv>        # checks and coverage report
cd ../evaluation
python score.py <Company> <method>            # precision / recall vs a manual extraction
```

## Results (`data/processed/esg-extraction/`)

| File | Contents |
|---|---|
| `GreenLens_Nelum_31companies_ESG_long_2010-2025.csv` | **Main output.** One row per company, year and indicator, with value, normalised value, status, origin, source file, page and quote |
| `GreenLens_Nelum_31companies_ESG_panel_2010-2025.csv` | One row per company and year, with indicators as columns. Ready for forecasting and the dashboard |
| `llm19_pass1/`, `llm19_pass2/`, `llm11_friend_companies/` | Per-company outputs of each extraction pass |
| `pilot/` | EVN and A2A method comparison (LLM vs rule-based) |

## Key results

- **Accuracy:** LLM extraction reached 89–93% precision and 75–81% recall against the team's manual reference. The rule-based baseline reached 5–15% precision.
- **Token reduction:** page selection cuts the text per report from about 700 KB to about 6 KB.
- **Coverage across 20 companies:** pass 2 more than doubled it, for example Scope 1 from 27% to 55% of company-years and revenue from 23% to 58%.

Before modelling, read the comparability warnings in `docs/findings/esg_extraction_results.md`. Mergers, spin-offs and
method changes break several series.
