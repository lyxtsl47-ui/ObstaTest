#!/usr/bin/env python3
"""Combine target collisions with front-bumper point inclusion in the world XY AABB."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def target_collision(events: list[dict], blueprint_id: str | None) -> bool:
    if not blueprint_id:
        return False
    return any(ev.get("other_actor") == blueprint_id for ev in events)


def overlap_proxy_xy(records: list[dict], obstacle: dict | None) -> bool | None:
    """Return None when a negative result cannot be established from the log."""
    if obstacle is None:
        return False
    complete = bool(records)
    for row in records:
        try:
            x, y = row["front_bumper_xy"]
            left, bottom, right, top = row["obstacle_aabb_xy"]
            if not all(map(math.isfinite, (x, y, left, bottom, right, top))) or left >= right or bottom >= top:
                complete = False
                continue
        except (KeyError, TypeError, ValueError):
            complete = False
            continue
        if left <= x <= right and bottom <= y <= top:
            return True
    return False if complete else None


def classify_oracle(collision: bool, overlap: bool | None, status: str, behavior: str) -> str:
    if status != "completed":
        return "execution_anomaly"
    if overlap is None:
        return "inconclusive"
    if collision and overlap:
        return "fail"
    if collision and not overlap:
        return "inconclusive"
    if not collision and overlap:
        return "inconclusive"
    if behavior in {"stagnation", "timeout", "collision"}:
        return "fail"
    return "pass"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("result_json", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    data = json.loads(args.result_json.read_text(encoding="utf-8"))
    bp = (data.get("obstacle") or {}).get("blueprint_id") or data.get("blueprint_id_requested")
    events = data.get("collision_events") or []
    records = data.get("records") or []
    collision = target_collision(events, bp)
    overlap = overlap_proxy_xy(records, data.get("obstacle")) if not bp or data.get("obstacle") else None
    verdict = classify_oracle(collision, overlap, data.get("status", ""), data.get("behavior", ""))
    payload = {
        "run_id": data.get("run_id"),
        "collision_target": collision,
        "overlap_proxy_xy": overlap,
        "behavior": data.get("behavior"),
        "oracle_verdict": verdict,
    }
    text = json.dumps(payload, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
