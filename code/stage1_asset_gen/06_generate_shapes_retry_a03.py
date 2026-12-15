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
LOGS = PHASE / "logs" / "generation-a03"
LOGS.mkdir(parents=True, exist_ok=True)
with MANIFEST.open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))
with (PHASE / "reference-manifest-frozen-v2.csv").open(newline="", encoding="utf-8") as handle:
    frozen = {row["target_id"]: row for row in csv.DictReader(handle)}
with (PHASE / "reference-pool-v2.csv").open(newline="", encoding="utf-8") as handle:
    pool = list(csv.DictReader(handle))
replacement = next(row for row in pool if row["category"] == "mattress" and row["rank"] == "11")
retry_targets = {row["target_id"] for row in rows if row["attempt_within_target"] == "2" and row["status"] == "shape_rejected"}
env = os.environ.copy(); env["CUDA_VISIBLE_DEVICES"] = "1"
for row in rows:
    if row["attempt_within_target"] != "3" or row["target_id"] not in retry_targets:
        continue
    attempt_id, target_id = row["attempt_id"], row["target_id"]
    if target_id == "C4-I02":
        input_path = replacement["local_path"]
        source_page, license_name = replacement["description_page"], replacement["license"]
        input_note, preserve = "reference amendment to unused licensed mattress-11 after foreground-contamination audit", False
    else:
        input_path = str(PHASE / "references-cleaned-a03" / f"{target_id}.png")
        source_page, license_name = frozen[target_id]["description_page"], frozen[target_id]["license"]
        input_note, preserve = "largest-connected-foreground cleanup from A01 RMBG output", True
    work_dir = PHASE / "generated-assets" / attempt_id
    output = work_dir / "generated" / "shape_raw.glb"
    log_path = LOGS / f"{attempt_id}-shape.log"
    seed = 20270000 + int(row["execution_order"])
    command = [str(HUNYUAN_PYTHON), str(HUNYUAN_PIPELINE_PY), "shape",
        "--asset-id", attempt_id, "--input", input_path, "--work-dir", str(work_dir),
        "--source-page", source_page, "--license", license_name, "--seed", str(seed),
        "--steps", "50", "--guidance", "5.0", "--octree", "384"]
    if preserve: command.append("--preserve-alpha")
    row["status"], row["reason"] = "shape_running", f"A03 recovery; {input_note}; seed={seed}; log={log_path}"
    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    started = time.time()
    with log_path.open("w", encoding="utf-8") as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env)
    elapsed = time.time() - started
    row["status"] = "shape_complete" if result.returncode == 0 and output.is_file() else "shape_failed"
    row["reason"] = f"A03 recovery; {input_note}; seed={seed}; exit={result.returncode}; elapsed_seconds={elapsed:.1f}; log={log_path}"
    with MANIFEST.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
print(json.dumps({"retry_targets": sorted(retry_targets)}, indent=2))
