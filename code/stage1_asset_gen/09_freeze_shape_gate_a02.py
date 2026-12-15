#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import csv
from pathlib import Path

MANIFEST = PHASE05_DIR / "generation-attempt-manifest-v1.csv"
REASONS = {
    "C1-I03-A02": "seed-only retry repeated large ground-plane artifact",
    "C4-I01-A02": "seed-only retry produced an unstructured planar cuboid rather than mattress geometry",
    "C4-I02-A02": "seed-only retry repeated chair-like semantic mismatch",
    "C5-I01-A02": "seed-only retry repeated large ground-plane artifact",
}
with MANIFEST.open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))
for row in rows:
    if row["attempt_id"] in REASONS:
        row["status"] = "shape_rejected"
        row["reason"] += "; " + REASONS[row["attempt_id"]]
with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
print(f"rejected={len(REASONS)}")
