#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import argparse
import csv
import json
from pathlib import Path


# Minimal runnable example subset; the full evaluation uses 31 integrated assets across 7 categories.
ASSETS = [
    ("C1-A01", "existing_sofa", "static.prop.hunyuansofa"),
    ("C3-A02", "existing_office_chair", "static.prop.hunyuanofficechair"),
    ("C1-I02-A01", "sofa", "static.prop.p5_c1_i02_a01"),
    ("C1-I03-A03", "sofa", "static.prop.p5_c1_i03_a03"),
    ("C3-I02-A01", "office_chair", "static.prop.p5_c3_i02_a01"),
    ("C3-I03-A01", "office_chair", "static.prop.p5_c3_i03_a01"),
    ("C4-I01-A03", "mattress", "static.prop.p5_c4_i01_a03"),
    ("C4-I03-A01", "mattress", "static.prop.p5_c4_i03_a01"),
    ("C5-I02-A01", "shopping_cart", "static.prop.p5_c5_i02_a01"),
    ("C5-I03-A01", "shopping_cart", "static.prop.p5_c5_i03_a01"),
]
SEEDS = (3101, 3102, 3103)


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--routes", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    preflight = json.loads(args.preflight.read_text(encoding="utf-8"))
    if not preflight.get("all_passed"):
        raise RuntimeError("Canonical preflight is not fully passed")
    routes = list(csv.DictReader(args.routes.open(encoding="utf-8")))
    rows = []
    conditions = [("B0", "no_obstacle", "")] + ASSETS
    for route in routes:
        for condition_id, category, blueprint_id in conditions:
            for seed in SEEDS:
                run_id = f"TFV3-S1_{route['route_id']}_{condition_id}_T{seed}"
                rows.append({
                    "run_id": run_id, "model_id": "tfv3_seed1",
                    "route_id": route["route_id"], "map": route["map"],
                    "condition_id": condition_id, "category": category,
                    "blueprint_id": blueprint_id, "trial_seed": seed,
                    "start_x": route["start_x"], "start_y": route["start_y"],
                    "end_x": route["end_x"], "end_y": route["end_y"],
                    "route_xml": str(PHASE05_DIR / "routes-v1" / f"{route['route_id']}.xml"),
                    "max_ticks": route["time_budget_ticks"],
                    "protocol_version": "phase05-primary-v1",
                })
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "run-manifest-primary-v1.csv", rows)
    sanity_keys = {
        ("P5-R01", "B0", 3101), ("P5-R01", "C1-I02-A01", 3101),
        ("P5-R04", "B0", 3101), ("P5-R04", "C5-I02-A01", 3101),
    }
    sanity = [row for row in rows if (row["route_id"], row["condition_id"], int(row["trial_seed"])) in sanity_keys]
    write_csv(args.output / "run-manifest-sanity-v1.csv", sanity)
    print(json.dumps({"primary_rows": len(rows), "sanity_rows": len(sanity), "assets": len(ASSETS), "routes": len(routes)}, indent=2))


if __name__ == "__main__":
    main()
