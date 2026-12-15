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
LOGS = PHASE / "logs" / "paint-accepted"
LOGS.mkdir(parents=True, exist_ok=True)
with MANIFEST.open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))
env = os.environ.copy(); env["CUDA_VISIBLE_DEVICES"] = "1"
for row in rows:
    if row["status"] not in ("shape_accepted", "paint_running"):
        continue
    attempt_id = row["attempt_id"]
    work_dir = PHASE / "generated-assets" / attempt_id
    record = json.loads((work_dir / "generation-record.json").read_text(encoding="utf-8"))
    output = work_dir / "generated" / "textured_raw.obj"
    log_path = LOGS / f"{attempt_id}-paint.log"
    if output.is_file() and output.stat().st_size > 0:
        row["status"], row["reason"] = "paint_complete", row["reason"] + "; existing textured output reused"
        continue
    command = [str(HUNYUAN_PYTHON), str(HUNYUAN_PIPELINE_PY), "paint",
        "--asset-id", attempt_id, "--input", record["input"]["path"], "--work-dir", str(work_dir),
        "--source-page", record["input"]["source_page"], "--license", record["input"]["license"],
        "--seed", str(record["parameters"]["seed"]), "--steps", "50", "--guidance", "5.0", "--octree", "384"]
    if record["parameters"].get("preprocessing") == "preserved_input_alpha": command.append("--preserve-alpha")
    row["status"], row["reason"] = "paint_running", row["reason"] + f"; paint_log={log_path}"
    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    started = time.time()
    with log_path.open("w", encoding="utf-8") as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env)
    elapsed = time.time() - started
    row["status"] = "paint_complete" if result.returncode == 0 and output.is_file() else "paint_failed"
    row["reason"] += f"; paint_exit={result.returncode}; paint_wall_seconds={elapsed:.1f}"
    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
print(json.dumps({"paint_complete": sum(row["status"] == "paint_complete" for row in rows), "paint_failed": sum(row["status"] == "paint_failed" for row in rows)}, indent=2))
