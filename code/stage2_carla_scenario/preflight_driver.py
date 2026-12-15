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
import sys
from pathlib import Path

import carla

import runtime_preflight as base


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


def route_spec(row):
    return {
        "start": (float(row["start_x"]), float(row["start_y"])),
        "end": (float(row["end_x"]), float(row["end_y"])),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2060)
    parser.add_argument("--routes", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--route-id", action="append")
    parser.add_argument("--asset-id", action="append")
    args = parser.parse_args()

    routes = list(csv.DictReader(args.routes.open(encoding="utf-8")))
    if args.route_id:
        routes = [row for row in routes if row["route_id"] in args.route_id]
    assets = [row for row in ASSETS if not args.asset_id or row[0] in args.asset_id]
    if not routes or not assets:
        raise RuntimeError("Route or asset selection is empty")

    args.output.mkdir(parents=True, exist_ok=True)
    agents_root = CARLA_PYTHONAPI
    sys.path.insert(0, str(agents_root))
    from agents.navigation.global_route_planner import GlobalRoutePlanner

    client = carla.Client(args.host, args.port)
    client.set_timeout(90.0)
    summary = []
    for map_name in sorted({row["map"] for row in routes}):
        map_routes = [row for row in routes if row["map"] == map_name]
        world = client.load_world(map_name)
        original = world.get_settings()
        try:
            settings = world.get_settings()
            settings.synchronous_mode = True
            settings.fixed_delta_seconds = 0.05
            settings.no_rendering_mode = False
            world.apply_settings(settings)
            world.set_weather(carla.WeatherParameters.ClearNoon)
            planner = GlobalRoutePlanner(world.get_map(), 0.5)
            for route in map_routes:
                route_id = route["route_id"]
                base.ROUTES = {route_id: route_spec(route)}
                conditions = [("B0", "no_obstacle", None)] + [
                    (asset_id, category, blueprint) for asset_id, category, blueprint in assets
                ]
                for condition_id, category, blueprint_id in conditions:
                    base.CONDITIONS = {condition_id: (category, blueprint_id)}
                    target = args.output / route_id / condition_id
                    target.mkdir(parents=True, exist_ok=True)
                    result = base.run_combination(world, planner, route_id, condition_id, target)
                    result.update({
                        "protocol_version": "phase05-runtime-preflight-v1",
                        "map": map_name,
                        "asset_id": None if condition_id == "B0" else condition_id,
                        "blueprint_id_requested": blueprint_id,
                    })
                    (target / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
                    summary.append({key: value for key, value in result.items() if key != "records"})
                    print(route_id, condition_id, result["status"], flush=True)
        finally:
            world.apply_settings(original)

    payload = {
        "protocol_version": "phase05-runtime-preflight-v1",
        "route_count": len(routes),
        "asset_count": len(assets),
        "combination_count": len(summary),
        "results": summary,
        "all_passed": all(row["status"] == "passed" for row in summary),
    }
    (args.output / "summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in payload.items() if key != "results"}, indent=2))
    if not payload["all_passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
