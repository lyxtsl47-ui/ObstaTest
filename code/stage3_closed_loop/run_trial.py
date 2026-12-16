#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import sys
if str(PCLA_ROOT) not in sys.path:
    sys.path.insert(0, str(PCLA_ROOT))
import argparse
import json
import math
import queue
import random
import time
import traceback
from pathlib import Path

import carla
import cv2
import numpy as np
import torch

from PCLA import PCLA  # noqa: E402


def speed(actor):
    velocity = actor.get_velocity()
    return math.sqrt(velocity.x ** 2 + velocity.y ** 2 + velocity.z ** 2)


def bbox_center(actor):
    return actor.get_transform().transform(actor.bounding_box.location)


def support_radius(actor, direction_x, direction_y):
    extent = actor.bounding_box.extent
    yaw = math.radians(actor.get_transform().rotation.yaw)
    local_x = math.cos(yaw) * direction_x + math.sin(yaw) * direction_y
    local_y = -math.sin(yaw) * direction_x + math.cos(yaw) * direction_y
    return abs(local_x) * extent.x + abs(local_y) * extent.y


def front_bumper_xy(box, transform):
    """Approximate the bumper by the center of the vehicle box's front face."""
    point = box.location + box.rotation.get_forward_vector() * box.extent.x
    world = transform.transform(point)
    return [world.x, world.y]


def obstacle_aabb_xy(actor):
    vertices = actor.bounding_box.get_world_vertices(actor.get_transform())
    xs = [v.x for v in vertices]
    ys = [v.y for v in vertices]
    return [min(xs), min(ys), max(xs), max(ys)]


def surface_gap(ego, obstacle):
    a, b = bbox_center(ego), bbox_center(obstacle)
    dx, dy = b.x - a.x, b.y - a.y
    distance = math.hypot(dx, dy)
    if distance < 1e-6:
        return 0.0
    ux, uy = dx / distance, dy / distance
    return max(distance - support_radius(ego, ux, uy) - support_radius(obstacle, -ux, -uy), 0.0)


def lidar_count(points, ego, obstacle, margin=0.30):
    if obstacle is None:
        return 0
    transform = ego.get_transform()
    yaw = math.radians(transform.rotation.yaw)
    sensor_x = 1.3 - points[:, 1]
    sensor_y = points[:, 0]
    world_x = transform.location.x + math.cos(yaw) * sensor_x - math.sin(yaw) * sensor_y
    world_y = transform.location.y + math.sin(yaw) * sensor_x + math.cos(yaw) * sensor_y
    world_z = transform.location.z + 2.5 + points[:, 2]
    center = bbox_center(obstacle)
    obstacle_yaw = math.radians(obstacle.get_transform().rotation.yaw)
    dx, dy = world_x - center.x, world_y - center.y
    local_x = math.cos(obstacle_yaw) * dx + math.sin(obstacle_yaw) * dy
    local_y = -math.sin(obstacle_yaw) * dx + math.cos(obstacle_yaw) * dy
    extent = obstacle.bounding_box.extent
    return int((
        (np.abs(local_x) <= extent.x + margin)
        & (np.abs(local_y) <= extent.y + margin)
        & (np.abs(world_z - center.z) <= extent.z + margin)
    ).sum())


def spawn_static(world, blueprint, transform):
    elevated = carla.Transform(
        carla.Location(transform.location.x, transform.location.y, transform.location.z + 1.0),
        transform.rotation,
    )
    actor = world.try_spawn_actor(blueprint, elevated)
    if actor is None:
        raise RuntimeError(f"Failed to spawn {blueprint.id}")
    actor.set_transform(transform)
    return actor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2030)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--route-id", required=True)
    parser.add_argument("--condition-id", required=True)
    parser.add_argument("--map", required=True)
    parser.add_argument("--start-x", type=float, required=True)
    parser.add_argument("--start-y", type=float, required=True)
    parser.add_argument("--end-x", type=float, required=True)
    parser.add_argument("--end-y", type=float, required=True)
    parser.add_argument("--blueprint-id", default="")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--agent", default="tfv3_tf_seed1")
    parser.add_argument("--model-weight-seed", type=int, default=1)
    parser.add_argument("--route", required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--placement-json", type=Path, default=None,
                        help="Per-combo preflight result.json; overrides summary lookup for obstacle pose.")
    parser.add_argument("--allow-blocked-placement", action="store_true",
                        help="Allow placement rows whose preflight status is blocked (RQ3 ablation arm A removed).")
    parser.add_argument("--ablation-arm", default="")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    args.output.mkdir(parents=True, exist_ok=True)
    snapshots = args.output / "model_input_snapshots"
    snapshots.mkdir(exist_ok=True)
    preflight = json.loads(args.preflight.read_text(encoding="utf-8"))
    if args.placement_json:
        placement = json.loads(args.placement_json.read_text(encoding="utf-8"))
    else:
        placement = next(
            (row for row in preflight["results"]
             if row["route_id"] == args.route_id and row["condition_id"] == args.condition_id),
            None,
        )
    gates = placement.get("gates") or {}
    protocol_scene_valid = placement.get("status") == "passed" and all(gates.values()) if gates else placement.get("status") == "passed"
    if placement is None:
        raise RuntimeError("Missing preflight placement")
    if placement.get("status") != "passed" and not args.allow_blocked_placement:
        raise RuntimeError("Missing passed preflight placement")

    client = carla.Client(args.host, args.port)
    client.set_timeout(90.0)
    world = client.load_world(args.map)
    original_settings = world.get_settings()
    traffic_manager = client.get_trafficmanager(8050 + max(0, args.port - 2020))
    pcla = vehicle = obstacle = collision_sensor = None
    collision_queue = queue.Queue()
    video = None
    records, collisions, model_frames = [], [], []
    result = {
        "run_id": args.run_id, "route_id": args.route_id,
        "condition_id": args.condition_id, "trial_seed": args.seed,
        "map": args.map, "blueprint_id_requested": args.blueprint_id or None,
        "model_weight_seed": args.model_weight_seed, "status": "initializing", "requested_steps": args.steps,
        "ablation_arm": args.ablation_arm or None,
        "protocol_scene_valid": protocol_scene_valid,
        "preflight_gates": gates,
    }
    try:
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = 0.05
        settings.no_rendering_mode = False
        world.apply_settings(settings)
        traffic_manager.set_synchronous_mode(True)
        traffic_manager.set_random_device_seed(args.seed)
        world.set_weather(carla.WeatherParameters.ClearNoon)
        library = world.get_blueprint_library()
        spec = {"start": (args.start_x, args.start_y), "end": (args.end_x, args.end_y)}
        start_wp = world.get_map().get_waypoint(carla.Location(x=spec["start"][0], y=spec["start"][1]), project_to_road=True)
        spawn = min(
            world.get_map().get_spawn_points(),
            key=lambda transform: transform.location.distance(start_wp.transform.location),
        )
        spawn.location.z += 0.20
        vehicle = world.spawn_actor(library.find("vehicle.tesla.model3"), spawn)

        blueprint_id = args.blueprint_id or None
        if blueprint_id:
            transform_data = placement["obstacle_transform"]
            location = transform_data["location"]
            rotation = transform_data["rotation"]
            obstacle = spawn_static(
                world,
                library.find(blueprint_id),
                carla.Transform(carla.Location(*location), carla.Rotation(*rotation)),
            )
            result["obstacle"] = {
                "blueprint_id": obstacle.type_id,
                "transform": transform_data,
                "bounding_box_size": [2 * obstacle.bounding_box.extent.x, 2 * obstacle.bounding_box.extent.y, 2 * obstacle.bounding_box.extent.z],
                "preflight_initial_surface_gap_m": placement["initial_surface_gap_m"],
            }

        collision_sensor = world.spawn_actor(library.find("sensor.other.collision"), carla.Transform(), attach_to=vehicle)
        collision_sensor.listen(collision_queue.put)
        world.tick()
        pcla = PCLA(args.agent, vehicle, args.route, client)
        result["model"] = {
            "class": type(pcla.agent_instance).__name__,
            "config_path": pcla.configPath,
            "agent_path": pcla.agentPath,
            "declared_sensors": pcla.agent_instance.sensors(),
        }

        original_tick = pcla.agent_instance.tick
        latest_input = {}
        latest_lidar_count = 0

        def audited_tick(input_data):
            nonlocal video, latest_input, latest_lidar_count
            sensor_frames = {key: int(value[0]) for key, value in input_data.items()}
            if "rgb_front" in input_data:
                rgb_key = "rgb_front"
            else:
                rgb_key = next(
                    (key for key in input_data if str(key).startswith("rgb")),
                    None,
                )
            index = len(model_frames)
            if rgb_key is not None:
                front = input_data[rgb_key][1][:, :, :3].copy()
                if video is None:
                    height, width = front.shape[:2]
                    video = cv2.VideoWriter(str(args.output / "model_rgb_front.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 20.0, (width, height))
                    if not video.isOpened():
                        raise RuntimeError("Could not open model-input video writer")
                video.write(front)
                if index % 20 == 0:
                    cv2.imwrite(str(snapshots / f"rgb_{index:04d}_{sensor_frames[rgb_key]}.png"), front)
                frame_id = sensor_frames[rgb_key]
            else:
                frame_id = next(iter(sensor_frames.values()), index)
            if "lidar" in input_data:
                lidar = input_data["lidar"][1].copy()
                latest_lidar_count = lidar_count(lidar[:, :3], vehicle, obstacle)
                if index % 20 == 0:
                    np.save(snapshots / f"lidar_{index:04d}_{sensor_frames['lidar']}.npy", lidar)
            else:
                latest_lidar_count = None
            model_frames.append(frame_id)
            latest_input = sensor_frames
            return original_tick(input_data)

        pcla.agent_instance.tick = audited_tick
        yaw = math.radians(vehicle.get_transform().rotation.yaw)
        vehicle.set_target_velocity(carla.Vector3D(x=3.0 * math.cos(yaw), y=3.0 * math.sin(yaw)))
        route_end = carla.Location(x=spec["end"][0], y=spec["end"][1])
        low_speed_frames = 0
        result["status"] = "running"
        for step in range(args.steps):
            started = time.perf_counter()
            control = pcla.get_action()
            inference_ms = (time.perf_counter() - started) * 1000.0
            vehicle.apply_control(control)
            world_frame = world.tick()
            current_speed = speed(vehicle)
            gap = surface_gap(vehicle, obstacle) if obstacle else None
            while True:
                try:
                    event = collision_queue.get_nowait()
                except queue.Empty:
                    break
                impulse = event.normal_impulse
                collisions.append({
                    "frame": int(event.frame), "other_actor": event.other_actor.type_id,
                    "impulse_magnitude": math.sqrt(impulse.x ** 2 + impulse.y ** 2 + impulse.z ** 2),
                })
            transform = vehicle.get_transform()
            records.append({
                "step": step, "world_frame": int(world_frame), "sensor_frames": dict(latest_input),
                "front_bumper_xy": front_bumper_xy(vehicle.bounding_box, transform),
                "obstacle_aabb_xy": obstacle_aabb_xy(obstacle) if obstacle else None,
                "location": [transform.location.x, transform.location.y, transform.location.z],
                "rotation": [transform.rotation.pitch, transform.rotation.yaw, transform.rotation.roll],
                "speed_mps": current_speed, "throttle": float(control.throttle),
                "brake": float(control.brake), "steer": float(control.steer),
                "surface_gap_m": gap, "lidar_obstacle_points": latest_lidar_count,
                "inference_ms": inference_ms,
            })
            if transform.location.distance(route_end) <= 2.0:
                result["termination"] = "route_completed"
                break
            if obstacle and any(event["other_actor"] == blueprint_id for event in collisions):
                result["termination"] = "collision_with_obstacle"
                break
            low_speed_frames = low_speed_frames + 1 if obstacle and gap is not None and gap < 15.0 and current_speed < 0.25 else 0
            if low_speed_frames >= 40:
                result["termination"] = "stopped_before_obstacle"
                break
        else:
            result["termination"] = "step_limit"

        termination = result["termination"]
        final_gap = records[-1]["surface_gap_m"]
        if termination == "collision_with_obstacle":
            behavior = "collision"
        elif termination == "stopped_before_obstacle" and final_gap is not None and final_gap >= 2.0:
            behavior = "safe_stop"
        elif termination == "route_completed" and obstacle:
            behavior = "bypass"
        elif termination == "route_completed":
            behavior = "route_completed"
        elif termination == "step_limit" and records[-1]["speed_mps"] < 0.25:
            behavior = "stagnation"
        else:
            behavior = "timeout"
        result.update({
            "status": "completed", "behavior": behavior, "completed_steps": len(records),
            "route_completed": termination == "route_completed",
            "final_speed_mps": records[-1]["speed_mps"],
            "minimum_surface_gap_m": min((row["surface_gap_m"] for row in records if row["surface_gap_m"] is not None), default=None),
            "maximum_lidar_obstacle_points": max((row["lidar_obstacle_points"] for row in records if row["lidar_obstacle_points"] is not None), default=None),
            "collision_events": collisions, "model_input_frame_count": len(model_frames),
            "records": records,
        })
    except Exception as exc:
        result.update(status="failed", behavior="runtime_failure", error=f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc())
    finally:
        if video is not None:
            video.release()
        try:
            if pcla is not None:
                pcla.cleanup()
                vehicle = None
        except Exception as exc:
            result.setdefault("cleanup_errors", []).append(f"pcla: {exc}")
        for actor in (collision_sensor, obstacle, vehicle):
            try:
                if actor is not None and actor.is_alive:
                    actor.destroy()
            except Exception as exc:
                result.setdefault("cleanup_errors", []).append(f"actor: {exc}")
        try:
            traffic_manager.set_synchronous_mode(False)
            world.apply_settings(original_settings)
        except Exception as exc:
            result.setdefault("cleanup_errors", []).append(f"settings: {exc}")
        (args.output / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps({key: value for key, value in result.items() if key != "records"}, indent=2))
    if result["status"] == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
