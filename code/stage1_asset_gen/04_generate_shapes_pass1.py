#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import csv
import json
import os
import subprocess
import time
from pathlib import Path

PHASE = PHASE05_DIR
MANIFEST = PHASE / "generation-attempt-manifest-v1.csv"
REFS = PHASE / "reference-manifest-frozen-v2.csv"
LOGS = PHASE / "logs" / "generation-a01"
LOGS.mkdir(parents=True, exist_ok=True)

with REFS.open(newline="", encoding="utf-8") as handle:
    references = {row["target_id"]: row for row in csv.DictReader(handle)}
with MANIFEST.open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))

env = os.environ.copy()
env["CUDA_VISIBLE_DEVICES"] = "1"

for row in rows:
    if row["attempt_within_target"] != "1":
        continue
    attempt_id = row["attempt_id"]
    target_id = row["target_id"]
    reference = references[target_id]
    work_dir = PHASE / "generated-assets" / attempt_id
    output = work_dir / "generated" / "shape_raw.glb"
    log_path = LOGS / f"{attempt_id}-shape.log"
    exit_path = LOGS / f"{attempt_id}-shape.exit"
    if output.is_file() and output.stat().st_size > 0:
        row["status"] = "shape_complete"
        row["reason"] = "existing nonempty shape output reused"
        continue
    seed = 20270000 + int(row["execution_order"])
    command = [
        str(HUNYUAN_PYTHON), str(HUNYUAN_PIPELINE_PY), "shape",
        "--asset-id", attempt_id, "--input", reference["frozen_path"],
        "--work-dir", str(work_dir), "--source-page", reference["description_page"],
        "--license", reference["license"], "--seed", str(seed),
        "--steps", "50", "--guidance", "5.0", "--octree", "384",
    ]
    started = time.time()
    row["status"] = "shape_running"
    row["reason"] = f"seed={seed}; log={log_path}"
    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    with log_path.open("w", encoding="utf-8") as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env)
    exit_path.write_text(f"{result.returncode}\n", encoding="utf-8")
    elapsed = time.time() - started
    row["status"] = "shape_complete" if result.returncode == 0 and output.is_file() else "shape_failed"
    row["reason"] = f"seed={seed}; exit={result.returncode}; elapsed_seconds={elapsed:.1f}; log={log_path}"
    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)

summary = {status: sum(row["status"] == status for row in rows) for status in sorted({r["status"] for r in rows})}
(PHASE / "generation-a01-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, indent=2))
