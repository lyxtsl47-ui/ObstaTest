#!/usr/bin/env python3
"""k-of-N reproducible additional failures across paired reference/generated runs."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-status", type=Path, required=True)
    parser.add_argument("--pairs", type=Path, required=True, help="CSV: pair_id,ref_condition_id,gen_condition_id,route_id")
    parser.add_argument("--k", type=int, default=2)
    parser.add_argument("--fail-behaviors", default="collision,stagnation,timeout")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    fail_set = set(args.fail_behaviors.split(","))
    by_key: dict[tuple, list[str]] = defaultdict(list)
    for row in csv.DictReader(args.run_status.open(encoding="utf-8")):
        if row["status"] != "completed":
            continue
        key = (row["route_id"], row["condition_id"], row["trial_seed"])
        by_key[key].append(row["behavior"])
    pairs = list(csv.DictReader(args.pairs.open(encoding="utf-8")))
    added = []
    for pair in pairs:
        hits = 0
        seeds = sorted({k[2] for k in by_key if k[0] == pair["route_id"]})
        for seed in seeds:
            ref = (pair["route_id"], pair["ref_condition_id"], seed)
            gen = (pair["route_id"], pair["gen_condition_id"], seed)
            ref_ok = by_key.get(ref, [""])[0] not in fail_set if ref in by_key else False
            gen_behaviors = by_key.get(gen, [])
            if gen_behaviors and gen_behaviors[0] in fail_set and ref_ok:
                hits += 1
        if hits >= args.k:
            added.append({**pair, "reproducible_hits": hits})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"k": args.k, "pairs": added}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"reproducible_pairs": len(added)}, indent=2))


if __name__ == "__main__":
    main()
