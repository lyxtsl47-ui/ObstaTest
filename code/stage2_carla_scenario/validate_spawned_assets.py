#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import argparse
import json
import math
import queue
import time
from pathlib import Path

import carla
import numpy as np

ASSETS = [
    "static.prop.p5_c1_i02_a01", "static.prop.p5_c1_i03_a03",
    "static.prop.p5_c3_i02_a01", "static.prop.p5_c3_i03_a01",
    "static.prop.p5_c4_i01_a03", "static.prop.p5_c4_i03_a01",
    "static.prop.p5_c5_i02_a01", "static.prop.p5_c5_i03_a01",
]


def ahead(transform, distance):
    yaw = math.radians(transform.rotation.yaw)
    return carla.Location(x=transform.location.x + distance * math.cos(yaw), y=transform.location.y + distance * math.sin(yaw), z=transform.location.z)


def look_at(source, target):
    delta = target - source
    return carla.Rotation(
        pitch=math.degrees(math.atan2(delta.z, math.hypot(delta.x, delta.y))),
        yaw=math.degrees(math.atan2(delta.y, delta.x)),
    )


def wait_frame(items, expected, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        item = items.get(timeout=max(0.1, deadline - time.monotonic()))
        if item.frame == expected: return item
        if item.frame > expected: raise RuntimeError(f"sensor skipped {expected}, received {item.frame}")
    raise TimeoutError(expected)


def local_lidar_count(lidar_frame, sensor_transform, actor_transform, bbox, margin=0.12):
    points = np.frombuffer(lidar_frame.raw_data, dtype=np.float32).reshape(-1, 4)[:, :3]
    homogeneous = np.concatenate([points, np.ones((len(points), 1), dtype=np.float32)], axis=1)
    sensor_matrix = np.asarray(sensor_transform.get_matrix(), dtype=np.float64)
    actor_inverse = np.asarray(actor_transform.get_inverse_matrix(), dtype=np.float64)
    world = homogeneous @ sensor_matrix.T
    local = world @ actor_inverse.T
    local[:, 0] -= bbox.location.x; local[:, 1] -= bbox.location.y; local[:, 2] -= bbox.location.z
    ext = bbox.extent
    mask = ((np.abs(local[:, 0]) <= ext.x + margin) & (np.abs(local[:, 1]) <= ext.y + margin) & (np.abs(local[:, 2]) <= ext.z + margin))
    return int(mask.sum())


def camera_bp(library, sensor_id):
    bp = library.find(sensor_id)
    bp.set_attribute("image_size_x", "320"); bp.set_attribute("image_size_y", "180")
    bp.set_attribute("fov", "90"); bp.set_attribute("sensor_tick", "0.0")
    return bp


def validate_one(world, blueprint_id, frames, root):
    library = world.get_blueprint_library(); actors = []; collisions = []; records = []
    output = root / blueprint_id.replace("static.prop.", "")
    for name in ("rgb_front", "rgb_side", "depth_front", "lidar"):
        (output / name).mkdir(parents=True, exist_ok=True)
    try:
        matches = library.filter(blueprint_id)
        if len(matches) != 1: raise RuntimeError(f"blueprint {blueprint_id}: matches={[b.id for b in matches]}")
        vehicle_transform = world.get_map().get_spawn_points()[0]; vehicle_transform.location.z += 0.2
        vehicle = world.try_spawn_actor(library.filter("vehicle.tesla.model3")[0], vehicle_transform)
        if vehicle is None: raise RuntimeError("vehicle spawn failed")
        actors.append(vehicle)
        object_location = ahead(vehicle_transform, 13.0)
        waypoint = world.get_map().get_waypoint(object_location, project_to_road=True, lane_type=carla.LaneType.Driving)
        object_location.z = waypoint.transform.location.z + 0.02
        object_transform = carla.Transform(object_location, carla.Rotation(yaw=vehicle_transform.rotation.yaw + 90.0))
        elevated = carla.Transform(carla.Location(object_location.x, object_location.y, object_location.z + 5.0), object_transform.rotation)
        obstacle = world.try_spawn_actor(matches[0], elevated)
        if obstacle is None: raise RuntimeError(f"spawn failed: {blueprint_id}")
        obstacle.set_transform(object_transform); actors.append(obstacle)
        front_tf = carla.Transform(carla.Location(x=1.4, z=1.5))
        rgb = world.spawn_actor(camera_bp(library, "sensor.camera.rgb"), front_tf, attach_to=vehicle)
        depth = world.spawn_actor(camera_bp(library, "sensor.camera.depth"), front_tf, attach_to=vehicle)
        side_loc = carla.Location(x=object_location.x - 5.0 * math.sin(math.radians(vehicle_transform.rotation.yaw)), y=object_location.y + 5.0 * math.cos(math.radians(vehicle_transform.rotation.yaw)), z=2.0)
        side = world.spawn_actor(camera_bp(library, "sensor.camera.rgb"), carla.Transform(side_loc, look_at(side_loc, object_location)))
        lidar_bp = library.find("sensor.lidar.ray_cast")
        for key, value in (("channels", "64"), ("range", "50"), ("points_per_second", "640000"), ("rotation_frequency", "20"), ("sensor_tick", "0.0")): lidar_bp.set_attribute(key, value)
        lidar = world.spawn_actor(lidar_bp, carla.Transform(carla.Location(z=2.0)), attach_to=vehicle)
        collision = world.spawn_actor(library.find("sensor.other.collision"), carla.Transform(), attach_to=vehicle)
        actors.extend([rgb, depth, side, lidar, collision])
        queues = [queue.Queue() for _ in range(5)]
        rgb.listen(queues[0].put); depth.listen(queues[1].put); side.listen(queues[2].put); lidar.listen(queues[3].put); collision.listen(queues[4].put)
        initial = obstacle.get_location()
        initial_obstacle_location = carla.Location(x=initial.x, y=initial.y, z=initial.z)
        for index in range(frames):
            vehicle.apply_control(carla.VehicleControl(throttle=0.22))
            frame = world.tick()
            rgb_frame, depth_frame, side_frame, lidar_frame = [wait_frame(q, frame) for q in queues[:4]]
            rgb_frame.save_to_disk(str(output / "rgb_front" / f"{index:04d}_{frame}.png"), carla.ColorConverter.Raw)
            side_frame.save_to_disk(str(output / "rgb_side" / f"{index:04d}_{frame}.png"), carla.ColorConverter.Raw)
            depth_frame.save_to_disk(str(output / "depth_front" / f"{index:04d}_{frame}.png"), carla.ColorConverter.LogarithmicDepth)
            (output / "lidar" / f"{index:04d}_{frame}.bin").write_bytes(lidar_frame.raw_data)
            while True:
                try: event = queues[4].get_nowait()
                except queue.Empty: break
                collisions.append({"frame": event.frame, "other_actor": event.other_actor.type_id,
                    "impulse": [event.normal_impulse.x, event.normal_impulse.y, event.normal_impulse.z]})
            vt, ot = vehicle.get_transform(), obstacle.get_transform(); velocity = vehicle.get_velocity()
            records.append({"index": index, "world_frame": frame, "rgb_frame": rgb_frame.frame, "depth_frame": depth_frame.frame,
                "side_frame": side_frame.frame, "lidar_frame": lidar_frame.frame, "lidar_points": len(lidar_frame.raw_data) // 16,
                "object_local_lidar_points": local_lidar_count(lidar_frame, lidar.get_transform(), ot, obstacle.bounding_box),
                "speed_mps": math.sqrt(velocity.x**2 + velocity.y**2 + velocity.z**2),
                "vehicle_location": [vt.location.x, vt.location.y, vt.location.z], "object_location": [ot.location.x, ot.location.y, ot.location.z]})
        # The 100-frame sensor sequence ends before contact at this speed. Stop
        # high-bandwidth sensors, then continue a bounded low-speed collision test.
        for sensor in (rgb, depth, side, lidar):
            sensor.stop()
        collision_test_ticks = 0
        for collision_test_ticks in range(1, 201):
            vehicle.apply_control(carla.VehicleControl(throttle=0.22))
            world.tick()
            while True:
                try: event = queues[4].get_nowait()
                except queue.Empty: break
                collisions.append({"frame": event.frame, "other_actor": event.other_actor.type_id,
                    "impulse": [event.normal_impulse.x, event.normal_impulse.y, event.normal_impulse.z]})
            if any(event["other_actor"] == obstacle.type_id for event in collisions):
                break
        vehicle.apply_control(carla.VehicleControl(brake=1.0))
        bbox = obstacle.bounding_box
        current = obstacle.get_location()
        final = carla.Location(x=current.x, y=current.y, z=current.z)
        vehicle_to_object_center_m = vehicle.get_location().distance(final)
        target_collision = any(event["other_actor"] == obstacle.type_id for event in collisions)
        first_recorded_object = carla.Location(*records[0]["object_location"])
        last_recorded_object = carla.Location(*records[-1]["object_location"])
        result = {"blueprint_id": obstacle.type_id, "map": world.get_map().name, "saved_frames": len(records),
            "bounding_box_size": [bbox.extent.x * 2, bbox.extent.y * 2, bbox.extent.z * 2],
            "all_frame_ids_matched": all(r["world_frame"] == r["rgb_frame"] == r["depth_frame"] == r["side_frame"] == r["lidar_frame"] for r in records),
            "object_local_lidar_min": min(r["object_local_lidar_points"] for r in records),
            "object_local_lidar_max": max(r["object_local_lidar_points"] for r in records),
            "object_local_lidar_positive_frames": sum(r["object_local_lidar_points"] > 0 for r in records),
            "object_movement_m": first_recorded_object.distance(last_recorded_object),
            "vehicle_to_object_center_m_final": vehicle_to_object_center_m,
            "collision_test_ticks": collision_test_ticks,
            "target_collision": target_collision,
            "collisions": collisions, "frames": records}
        (output / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return {key: value for key, value in result.items() if key != "frames"}
    finally:
        for actor in reversed(actors):
            try:
                if actor.is_alive: actor.destroy()
            except RuntimeError: pass
        world.tick()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=2060)
    parser.add_argument("--frames", type=int, default=100)
    parser.add_argument("--output", required=True)
    parser.add_argument("--blueprint", action="append", help="Single or extra blueprint smoke (skips full inventory check)")
    args = parser.parse_args()
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    client = carla.Client("127.0.0.1", args.port)
    client.set_timeout(60)
    world = client.load_world("Town02")
    original = world.get_settings()
    settings = world.get_settings()
    settings.synchronous_mode = True
    settings.fixed_delta_seconds = 0.05
    settings.no_rendering_mode = False
    world.apply_settings(settings)
    targets = args.blueprint or ASSETS
    results = []
    try:
        if not args.blueprint:
            available = sorted(bp.id for bp in world.get_blueprint_library().filter("static.prop.p5_*"))
            if available != sorted(ASSETS):
                raise RuntimeError(f"blueprint inventory mismatch: {available}")
        for blueprint_id in targets:
            result = validate_one(world, blueprint_id, args.frames, root); results.append(result); print(json.dumps(result, indent=2), flush=True)
        (root / "summary.json").write_text(json.dumps({"client_version": client.get_client_version(), "server_version": client.get_server_version(), "results": results}, indent=2), encoding="utf-8")
    finally:
        world.apply_settings(original)


if __name__ == "__main__": main()
