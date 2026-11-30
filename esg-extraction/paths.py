"""Where the ESG extraction scripts read and write files.

Reports (PDF/XLSX) are NOT stored in git. Point the scripts at your local copy:
    Windows (Command Prompt):  set GREENLENS_REPORTS=C:\path\to\reports
    Windows (PowerShell):      $env:GREENLENS_REPORTS = "C:\path\to\reports"
    macOS / Linux:             export GREENLENS_REPORTS=/path/to/reports
The folder must contain one sub-folder per company (reports/Holcim/*.pdf).
Defaults: reports in data/raw/reports/, caches and packs in data/interim/esg-extraction/ (both ignored by git).
"""
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS = os.environ.get("GREENLENS_REPORTS", os.path.join(REPO, "data", "raw", "reports"))
WORK = os.environ.get("GREENLENS_WORK", os.path.join(REPO, "data", "interim", "esg-extraction"))
SOURCES = os.path.join(REPO, "esg-extraction", "ingest", "sources")
