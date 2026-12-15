#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import csv
import json
import subprocess
from pathlib import Path

PHASE = PHASE05_DIR
with (PHASE / "generation-attempt-manifest-v1.csv").open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))
props = []
for row in rows:
    if row["status"] not in ("paint_complete", "prepared"):
        continue
    attempt, category = row["attempt_id"], row["category"]
    report = PHASE / "generated-assets" / attempt / "prepared" / "asset-preparation.json"
    if not report.is_file():
        subprocess.run([str(BLENDER_BIN), "-b", "--python",
            str(PREPARE_BLENDER_PY), "--", attempt, category], check=True)
    data = json.loads(report.read_text(encoding="utf-8"))
    props.append({"name": data["asset_name"], "source": f"./Props/{data['asset_name']}/{data['asset_name']}.fbx", "size": "medium", "tag": "Static"})
    row["status"] = "prepared"; row["reason"] += f"; preparation_report={report}"
package = PHASE / "carla-package" / "Phase05Generated"
(package / "Phase05Generated.json").write_text(json.dumps({"maps": [], "props": props}, indent=2) + "\n", encoding="utf-8")
with (PHASE / "generation-attempt-manifest-v1.csv").open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
print(json.dumps({"prepared": len(props), "manifest": str(package / "Phase05Generated.json")}, indent=2))
