#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import csv
import json
import math
import sys
from pathlib import Path

import carla
import numpy as np


OUT = PHASE05_DIR / "routes-v1"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(CARLA_PYTHONAPI))
from agents.navigation.global_route_planner import GlobalRoutePlanner


def route_length(route):
    return sum(a[0].transform.location.distance(b[0].transform.location) for a, b in zip(route, route[1:]))


def heading_change(route):
    points = [row[0].transform.location for row in route]
    angles = []
    for a, b in zip(points, points[1:]):
        angles.append(math.atan2(b.y - a.y, b.x - a.x))
    return sum(abs(math.atan2(math.sin(b - a), math.cos(b - a))) for a, b in zip(angles, angles[1:]))


def choose(world, town):
    spawn_points = world.get_map().get_spawn_points()
    planner = GlobalRoutePlanner(world.get_map(), 1.0)
    candidates = []
    count = len(spawn_points)
    geometric_pairs = []
    for start_index, start in enumerate(spawn_points):
        for end_index, end in enumerate(spawn_points):
            if start_index == end_index:
                continue
            direct_distance = start.location.distance(end.location)
            if 30.0 <= direct_distance <= 80.0:
                geometric_pairs.append((start_index, end_index, direct_distance))
    geometric_pairs.sort(key=lambda row: (row[2], row[0], row[1]))
    sample_count = min(600, len(geometric_pairs))
    sample_indices = np.linspace(0, len(geometric_pairs) - 1, sample_count, dtype=int)
    pair_indices = [(geometric_pairs[index][0], geometric_pairs[index][1]) for index in sample_indices]
    for start_index, end_index in pair_indices:
        start, end = spawn_points[start_index], spawn_points[end_index]
        route = planner.trace_route(start.location, end.location)
        length = route_length(route)
        if 40.0 <= length <= 90.0:
            candidates.append({
                "start_index": start_index, "end_index": end_index,
                "route": route, "length": length,
                "turn": heading_change(route),
            })
    if not candidates:
        raise RuntimeError(f"No route candidates for {town}")
    candidates.sort(key=lambda row: (row["turn"], row["length"], row["start_index"], row["end_index"]))
    selected = [candidates[len(candidates) // 8], candidates[len(candidates) // 2], candidates[-max(1, len(candidates) // 8)]]
    unique = []
    for item in selected + candidates:
        key = (item["start_index"], item["end_index"])
        if key not in {(row["start_index"], row["end_index"]) for row in unique}:
            unique.append(item)
        if len(unique) == 3:
            break
    return unique


def main():
    client = carla.Client("127.0.0.1", 2030)
    client.set_timeout(60)
    rows = []
    route_number = 1
    for town in ("Town01", "Town02"):
        world = client.load_world(town)
        for index, candidate in enumerate(choose(world, town), 1):
            route_id = f"P5-R{route_number:02d}"
            route_number += 1
            start = candidate["route"][0][0].transform
            end = candidate["route"][-1][0].transform
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n<routes>\n'
                f'  <route id="0" town="{town}">\n'
                f'    <waypoint pitch="{start.rotation.pitch}" roll="{start.rotation.roll}" x="{start.location.x}" y="{start.location.y}" yaw="{start.rotation.yaw}" z="{start.location.z}"/>\n'
                f'    <waypoint pitch="{end.rotation.pitch}" roll="{end.rotation.roll}" x="{end.location.x}" y="{end.location.y}" yaw="{end.rotation.yaw}" z="{end.location.z}"/>\n'
                '  </route>\n</routes>\n'
            )
            (OUT / f"{route_id}.xml").write_text(xml, encoding="utf-8")
            rows.append({
                "route_id": route_id, "map": town,
                "start_spawn_index": candidate["start_index"], "end_spawn_index": candidate["end_index"],
                "start_x": start.location.x, "start_y": start.location.y,
                "end_x": end.location.x, "end_y": end.location.y,
                "route_length_m": candidate["length"], "heading_change_rad": candidate["turn"],
                "selection_basis": "deterministic geometry-only selection from 40-90m navigable routes",
                "signal_policy": "all map traffic lights frozen green",
                "time_budget_ticks": 600, "preflight_status": "pending",
            })
    with (PHASE05_DIR / "route-manifest-v3.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    (OUT / "selection-summary.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
