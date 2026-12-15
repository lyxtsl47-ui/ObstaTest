#!/usr/bin/env python3
"""Batch closed-loop runs from a run manifest (resumable)."""
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import argparse
import csv
import json
import os
import subprocess
import time
from pathlib import Path

TRIAL = OBSTATEST_ROOT / "stage3_closed_loop" / "run_trial.py"


def read_result(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def write_status(path: Path, rows: list[dict]) -> None:
    fields = [
        "run_id", "route_id", "condition_id", "trial_seed", "attempt",
        "status", "behavior", "termination", "result_path", "exit_code", "elapsed_seconds",
    ]
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--preflight-summary", type=Path, required=True)
    parser.add_argument("--placement-root", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--port", type=int, default=2060)
    parser.add_argument("--max-attempts", type=int, default=2)
    parser.add_argument("--carla-container", default="", help="optional docker name to restart on failure")
    parser.add_argument("--carla-restart-wait", type=float, default=20.0)
    args = parser.parse_args()
    summary = json.loads(args.preflight_summary.read_text(encoding="utf-8"))
    if not summary.get("all_passed"):
        raise RuntimeError("Preflight summary missing all_passed")
    manifest = list(csv.DictReader(args.manifest.open(encoding="utf-8")))
    args.output.mkdir(parents=True, exist_ok=True)
    status_path = args.output / "run-status.csv"
    status_rows = []
    if status_path.is_file():
        status_rows = list(csv.DictReader(status_path.open(encoding="utf-8")))
    env = os.environ.copy()
    py = str(TRIAL_PYTHON)
    for row in manifest:
        run_root = args.output / "runs" / row["run_id"]
        prior = [r for r in status_rows if r["run_id"] == row["run_id"]]
        if any(r["status"] == "completed" for r in prior):
            continue
        next_attempt = max((int(r["attempt"]) for r in prior), default=0) + 1
        for attempt in range(next_attempt, args.max_attempts + 1):
            attempt_dir = run_root / f"attempt-{attempt}"
            existing = read_result(attempt_dir / "result.json")
            if existing and existing.get("status") == "completed":
                break
            attempt_dir.mkdir(parents=True, exist_ok=True)
            placement = (
                summary.get("placement_root", "")
                / Path(row["route_id"]) / row["condition_id"] / "result.json"
                if summary.get("placement_root")
                else None
            )
            cmd = [
                py, str(TRIAL), "--port", str(args.port),
                "--run-id", row["run_id"], "--route-id", row["route_id"],
                "--condition-id", row["condition_id"], "--map", row["map"],
                "--start-x", row["start_x"], "--start-y", row["start_y"],
                "--end-x", row["end_x"], "--end-y", row["end_y"],
                "--blueprint-id", row.get("blueprint_id", ""),
                "--agent", row.get("agent", "tfv3_tf"),
                "--model-weight-seed", str(row.get("model_weight_seed", "1")),
                "--seed", row["trial_seed"], "--steps", row["max_ticks"],
                "--route", row["route_xml"], "--preflight", str(args.preflight_summary),
                "--output", str(attempt_dir),
            ]
            if placement and Path(placement).is_file():
                cmd.extend(["--placement-json", str(placement)])
            started = time.time()
            with (attempt_dir / "stdout.log").open("w", encoding="utf-8") as log:
                proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
            elapsed = time.time() - started
            result = read_result(attempt_dir / "result.json") or {}
            status_rows.append({
                "run_id": row["run_id"], "route_id": row["route_id"],
                "condition_id": row["condition_id"], "trial_seed": row["trial_seed"],
                "attempt": attempt, "status": result.get("status", "missing_result"),
                "behavior": result.get("behavior", "runtime_failure"),
                "termination": result.get("termination", ""),
                "result_path": str(attempt_dir / "result.json"),
                "exit_code": proc.returncode, "elapsed_seconds": f"{elapsed:.3f}",
            })
            write_status(status_path, status_rows)
            if proc.returncode == 0 and result.get("status") == "completed":
                break
            if args.carla_container:
                subprocess.run(["docker", "restart", args.carla_container], check=False)
                time.sleep(args.carla_restart_wait)
    print(json.dumps({"manifest_rows": len(manifest), "status_rows": len(status_rows)}, indent=2))


if __name__ == "__main__":
    main()
