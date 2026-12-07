"""Fail if a committed notebook is invalid, has an error output, or leaks a local path or token."""
import json
import re
import sys
from pathlib import Path

import nbformat

PATTERNS = {
    "Windows user path": r"[A-Za-z]:\\?Users\\?",
    "Unix home path": r"/(?:home|Users)/[A-Za-z0-9_.-]+/",
    "Jupyter token": r"\?token=[0-9a-f]{16,}",
}

bad = []
for p in sorted(Path(".").rglob("*.ipynb")):
    if ".ipynb_checkpoints" in p.parts:
        continue
    nb = nbformat.read(p, 4)
    try:
        nbformat.validate(nb)
    except Exception as e:  # noqa: BLE001
        bad.append(f"{p}: not a valid notebook ({e})")
        continue
    for i, c in enumerate(nb.cells):
        if c.cell_type == "code" and any(o.output_type == "error" for o in c.get("outputs", [])):
            bad.append(f"{p}: cell {i} has an error output")
    text = json.dumps(nb)
    for name, pat in PATTERNS.items():
        if re.search(pat, text):
            bad.append(f"{p}: contains a {name}")
    print("checked", p)

if bad:
    print("\n".join(["FAILED:"] + bad))
    sys.exit(1)
print("all notebooks ok")
