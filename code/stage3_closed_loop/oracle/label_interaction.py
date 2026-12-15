#!/usr/bin/env python3
"""Paper Table~\\ref{tab:oracle_rules}: target collision + XY AABB overlap → verdict."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def target_collision(events: list[dict], blueprint_id: str | None) -> bool:
    if not blueprint_id:
        return False
    return any(ev.get("other_actor") == blueprint_id for ev in events)


def overlap_proxy_xy(records: list[dict], obstacle: dict) -> bool:
    """Axis-aligned world XY proxy using logged ego location vs obstacle OBB extent."""
    if not records or not obstacle:
        return False
    t = obstacle.get("transform") or {}
    loc = t.get("location") or [0, 0, 0]
    size = obstacle.get("bounding_box_size") or [1, 1, 1]
    ox, oy = float(loc[0]), float(loc[1])
    ex, ey = float(size[0]) / 2, float(size[1]) / 2
    for row in records:
        ego = row.get("location")
        if not ego:
            continue
        if abs(float(ego[0]) - ox) < ex and abs(float(ego[1]) - oy) < ey:
            return True
    return False


def classify_oracle(collision: bool, overlap: bool, status: str, behavior: str) -> str:
    if status != "completed":
        return "execution_anomaly"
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
    bp = data.get("obstacle", {}).get("blueprint_id") or data.get("blueprint_id_requested")
    events = data.get("collision_events") or []
    records = data.get("records") or []
    collision = target_collision(events, bp)
    overlap = overlap_proxy_xy(records, data.get("obstacle"))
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
