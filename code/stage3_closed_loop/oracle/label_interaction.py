#!/usr/bin/env python3
"""Combine target collisions with full vehicle and obstacle AABB intersection in world XY."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def target_collision(events: list[dict], blueprint_id: str | None) -> bool:
    if not blueprint_id:
        return False
    return any(ev.get("other_actor") == blueprint_id for ev in events)


def valid_aabb(box):
    return (isinstance(box, (list, tuple)) and len(box) == 4
            and all(type(v) in (float, int) and math.isfinite(v) for v in box)
            and box[0] < box[2] and box[1] < box[3])


def overlap_proxy_xy(records: list[dict], obstacle: dict | None) -> bool | None:
    """Intersect closed XY boxes at the same frame. Missing geometry is unknown."""
    if obstacle is None:
        return False
    complete = bool(records)
    for row in records:
        ego = row.get("ego_aabb_xy")
        obs = row.get("obstacle_aabb_xy")
        if not valid_aabb(ego) or not valid_aabb(obs):
            complete = False
            continue
        if (ego[0] <= obs[2] and obs[0] <= ego[2]
                and ego[1] <= obs[3] and obs[1] <= ego[3]):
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
