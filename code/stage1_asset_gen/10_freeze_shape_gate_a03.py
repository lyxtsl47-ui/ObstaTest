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
ACCEPTED = {"C1-I03-A03", "C4-I01-A03"}
REJECTED = {
    "C4-I02-A03": "A03 replacement reference generated a bench/bed-frame object rather than a standalone mattress",
    "C5-I01-A03": "A03 cleaned foreground still generated a large connected ground-plane artifact",
}
with MANIFEST.open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))
for row in rows:
    if row["attempt_id"] in ACCEPTED:
        row["status"] = "shape_accepted"; row["reason"] += "; passed four-view category/geometry/artifact gate"
    elif row["attempt_id"] in REJECTED:
        row["status"] = "shape_rejected"; row["reason"] += "; " + REJECTED[row["attempt_id"]]
with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
print(f"accepted={len(ACCEPTED)} rejected={len(REJECTED)}")
