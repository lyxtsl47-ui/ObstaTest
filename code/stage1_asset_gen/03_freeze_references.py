#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import csv
import shutil
from pathlib import Path

POOL = PHASE05_DIR / "reference-pool-v2.csv"
OUT = PHASE05_DIR / "references-frozen-v2"
OUT.mkdir(parents=True, exist_ok=True)
SELECTED = {
    ("sofa", 1): "C1-I02", ("sofa", 2): "C1-I03",
    ("office_chair", 1): "C3-I02", ("office_chair", 6): "C3-I03",
    ("mattress", 1): "C4-I01", ("mattress", 7): "C4-I02", ("mattress", 10): "C4-I03",
    ("shopping_cart", 1): "C5-I01", ("shopping_cart", 2): "C5-I02", ("shopping_cart", 3): "C5-I03",
}

with POOL.open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))

frozen = []
for row in rows:
    key = (row["category"], int(row["rank"]))
    if key in SELECTED:
        row["screening_status"] = "accepted_reference"
        row["rejection_reason"] = ""
        target_id = SELECTED[key]
        source = Path(row["local_path"])
        destination = OUT / f"{target_id}{source.suffix.lower()}"
        shutil.copy2(source, destination)
        frozen.append({**row, "target_id": target_id, "frozen_path": str(destination)})
    else:
        row["screening_status"] = "rejected_reference"
        row["rejection_reason"] = "failed pre-generation single-subject/full-contour/low-occlusion selection"

with POOL.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader(); writer.writerows(rows)
with (PHASE05_DIR / "reference-manifest-frozen-v2.csv").open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(frozen[0]))
    writer.writeheader(); writer.writerows(sorted(frozen, key=lambda row: row["target_id"]))
print(f"frozen={len(frozen)} rejected={len(rows)-len(frozen)}")
