"""Write the OpenAPI contract to docs/openapi.json (committed for reviewers)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Allow running as `python scripts/export_openapi.py` from anywhere.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "openapi.json")
OUT = os.path.abspath(OUT)
os.makedirs(os.path.dirname(OUT), exist_ok=True)

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(app.openapi(), fh, indent=2)
    fh.write("\n")

print(f"Wrote {OUT}")
