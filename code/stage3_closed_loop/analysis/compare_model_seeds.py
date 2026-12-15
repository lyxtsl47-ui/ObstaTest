#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[2] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
"""Pair seed-1 and seed-2 primary analyses at run and scenario granularity."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def read_csv(path):
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def run_key(row):
    return (row["route_id"], row["condition_id"], row["trial_seed"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed1-run-summary", type=Path, required=True)
    parser.add_argument("--seed2-run-summary", type=Path, required=True)
    parser.add_argument("--seed1-scenario-summary", type=Path, required=True)
    parser.add_argument("--seed2-scenario-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    s1_runs = {run_key(r): r for r in read_csv(args.seed1_run_summary)}
    s2_runs = {run_key(r): r for r in read_csv(args.seed2_run_summary)}
    keys = sorted(set(s1_runs) | set(s2_runs))
    paired_runs = []
    for key in keys:
        r1, r2 = s1_runs.get(key), s2_runs.get(key)
        paired_runs.append({
            "route_id": key[0],
            "condition_id": key[1],
            "trial_seed": key[2],
            "category": (r1 or r2)["category"],
            "behavior_seed1": r1["behavior"] if r1 else "",
            "behavior_seed2": r2["behavior"] if r2 else "",
            "same_behavior": r1 and r2 and r1["behavior"] == r2["behavior"],
            "collision_seed1": r1["behavior"] == "collision" if r1 else "",
            "collision_seed2": r2["behavior"] == "collision" if r2 else "",
        })

    s1_sc = {(r["route_id"], r["condition_id"]): r for r in read_csv(args.seed1_scenario_summary)}
    s2_sc = {(r["route_id"], r["condition_id"]): r for r in read_csv(args.seed2_scenario_summary)}
    sc_keys = sorted(set(s1_sc) | set(s2_sc))
    paired_scenarios = []
    for key in sc_keys:
        a, b = s1_sc.get(key), s2_sc.get(key)
        paired_scenarios.append({
            "route_id": key[0],
            "condition_id": key[1],
            "category": (a or b)["category"],
            "collision_repeats_seed1": int(a["collision_repeats"]) if a else "",
            "collision_repeats_seed2": int(b["collision_repeats"]) if b else "",
            "reproducible_collision_3of3_seed1": a["reproducible_collision_3of3"] if a else "",
            "reproducible_collision_3of3_seed2": b["reproducible_collision_3of3"] if b else "",
            "bypass_repeats_seed1": int(a["bypass_repeats"]) if a else "",
            "bypass_repeats_seed2": int(b["bypass_repeats"]) if b else "",
            "route_completed_repeats_seed1": int(a["route_completed_repeats"]) if a else "",
            "route_completed_repeats_seed2": int(b["route_completed_repeats"]) if b else "",
            "stagnation_repeats_seed1": int(a["stagnation_repeats"]) if a else "",
            "stagnation_repeats_seed2": int(b["stagnation_repeats"]) if b else "",
            "timeout_repeats_seed1": int(a["timeout_repeats"]) if a else "",
            "timeout_repeats_seed2": int(b["timeout_repeats"]) if b else "",
        })

    by_route = defaultdict(lambda: {"collision_s1": 0, "collision_s2": 0})
    for row in paired_scenarios:
        if row["condition_id"] == "B0":
            continue
        slot = by_route[row["route_id"]]
        slot["collision_s1"] += row["collision_repeats_seed1"] or 0
        slot["collision_s2"] += row["collision_repeats_seed2"] or 0

    args.output.mkdir(parents=True, exist_ok=True)
    for name, rows in (
        ("run-paired.csv", paired_runs),
        ("scenario-paired.csv", paired_scenarios),
    ):
        with (args.output / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    run_pairs = [r for r in paired_runs if r["behavior_seed1"] and r["behavior_seed2"]]
    summary = {
        "paired_runs": len(run_pairs),
        "same_behavior_runs": sum(r["same_behavior"] for r in run_pairs),
        "collision_both": sum(
            r["collision_seed1"] is True and r["collision_seed2"] is True for r in run_pairs
        ),
        "collision_seed1_only": sum(
            r["collision_seed1"] is True and r["collision_seed2"] is False for r in run_pairs
        ),
        "collision_seed2_only": sum(
            r["collision_seed1"] is False and r["collision_seed2"] is True for r in run_pairs
        ),
        "scenarios_with_asset": sum(1 for r in paired_scenarios if r["condition_id"] != "B0"),
        "reproducible_collision_3of3_seed1": sum(
            r["reproducible_collision_3of3_seed1"] == "True" for r in paired_scenarios if r["condition_id"] != "B0"
        ),
        "reproducible_collision_3of3_seed2": sum(
            r["reproducible_collision_3of3_seed2"] == "True" for r in paired_scenarios if r["condition_id"] != "B0"
        ),
        "reproducible_both_models": sum(
            r["reproducible_collision_3of3_seed1"] == "True" and r["reproducible_collision_3of3_seed2"] == "True"
            for r in paired_scenarios
            if r["condition_id"] != "B0"
        ),
        "by_route_collision_repeats": dict(by_route),
    }
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()