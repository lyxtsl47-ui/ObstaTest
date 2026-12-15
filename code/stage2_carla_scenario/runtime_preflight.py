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
import sys
from pathlib import Path

import carla
import cv2
import numpy as np


ROUTES = {
    "R1": {"start": (5.5, 109.547), "end": (43.5, 109.410)},
    "R2": {"start": (93.9623947, 188.1592712), "end": (58.3714828, 188.1881561)},
    "R3": {"start": (25.9369946, 105.6359024), "end": (-7.7692904, 118.3800659)},
}
CONDITIONS = {
    "B0": ("no_obstacle", None),
    "B1": ("conventional_container", "static.prop.container"),
    "C1": ("sofa", "static.prop.hunyuansofa"),
    "C3": ("office_chair", "static.prop.hunyuanofficechair"),
}


def speed(actor):
    velocity = actor.get_velocity()
    return math.sqrt(velocity.x ** 2 + velocity.y ** 2 + velocity.z ** 2)


def trace_location(route, arc):
    travelled = 0.0
    previous = route[0][0].transform.location
    for waypoint, _ in route[1:]:
        current = waypoint.transform.location
        segment = previous.distance(current)
        if travelled + segment >= arc:
            ratio = (arc - travelled) / max(segment, 1e-6)
            return carla.Location(
                previous.x + ratio * (current.x - previous.x),
                previous.y + ratio * (current.y - previous.y),
                previous.z + ratio * (current.z - previous.z),
            )
        travelled += segment
        previous = current
    raise ValueError(f"Route is shorter than requested arc {arc:.3f}")


def bbox_center(actor):
    return actor.get_transform().transform(actor.bounding_box.location)


def support_radius(actor, direction_x, direction_y):
    bbox = actor.bounding_box
    yaw = math.radians(actor.get_transform().rotation.yaw)
    local_x = math.cos(yaw) * direction_x + math.sin(yaw) * direction_y
    local_y = -math.sin(yaw) * direction_x + math.cos(yaw) * direction_y
    return abs(local_x) * bbox.extent.x + abs(local_y) * bbox.extent.y


def surface_gap(ego, obstacle):
    a = bbox_center(ego)
    b = bbox_center(obstacle)
    dx, dy = b.x - a.x, b.y - a.y
    center_distance = math.hypot(dx, dy)
    if center_distance < 1e-6:
        return 0.0
    ux, uy = dx / center_distance, dy / center_distance
    return max(
        center_distance
        - support_radius(ego, ux, uy)
        - support_radius(obstacle, -ux, -uy),
        0.0,
    )


def lidar_points_in_bbox(measurement, sensor, obstacle, margin=0.20):
    points = np.frombuffer(measurement.raw_data, dtype=np.float32).reshape(-1, 4)
    transform = sensor.get_transform()
    yaw = math.radians(transform.rotation.yaw)
    pitch = math.radians(transform.rotation.pitch)
    roll = math.radians(transform.rotation.roll)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    rotation = np.array([
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ])
    world_points = points[:, :3] @ rotation.T
    world_points += np.array([transform.location.x, transform.location.y, transform.location.z])
    center = bbox_center(obstacle)
    obstacle_yaw = math.radians(obstacle.get_transform().rotation.yaw)
    delta = world_points - np.array([center.x, center.y, center.z])
    local_x = math.cos(obstacle_yaw) * delta[:, 0] + math.sin(obstacle_yaw) * delta[:, 1]
    local_y = -math.sin(obstacle_yaw) * delta[:, 0] + math.cos(obstacle_yaw) * delta[:, 1]
    extent = obstacle.bounding_box.extent
    mask = (
        (np.abs(local_x) <= extent.x + margin)
        & (np.abs(local_y) <= extent.y + margin)
        & (np.abs(delta[:, 2]) <= extent.z + margin)
    )
    return int(mask.sum()), points, mask


def camera_bbox_projection(camera, obstacle, width, height, fov):
    inverse = np.array(camera.get_transform().get_inverse_matrix())
    focal = width / (2.0 * math.tan(math.radians(fov) / 2.0))
    pixels = []
    for vertex in obstacle.bounding_box.get_world_vertices(obstacle.get_transform()):
        point = inverse @ np.array([vertex.x, vertex.y, vertex.z, 1.0])
        depth = point[0]
        if depth <= 0.1:
            continue
        pixels.append((focal * point[1] / depth + width / 2.0, -focal * point[2] / depth + height / 2.0))
    if not pixels:
        return {"visible": False, "pixel_bbox": None}
    xs, ys = zip(*pixels)
    box = [min(xs), min(ys), max(xs), max(ys)]
    visible = box[2] >= 0 and box[0] < width and box[3] >= 0 and box[1] < height
    return {"visible": bool(visible), "pixel_bbox": box}


def wait_frame(sensor_queue, expected, timeout=10.0):
    while True:
        item = sensor_queue.get(timeout=timeout)
        if item.frame == expected:
            return item
        if item.frame > expected:
            raise RuntimeError(f"Sensor skipped frame {expected}; got {item.frame}")


def spawn_static(world, blueprint, transform):
    for lift in (1.0, 3.0, 5.0, 8.0):
        elevated = carla.Transform(
            carla.Location(transform.location.x, transform.location.y, transform.location.z + lift),
            transform.rotation,
        )
        actor = world.try_spawn_actor(blueprint, elevated)
        if actor is not None:
            actor.set_transform(transform)
            return actor
    raise RuntimeError(f"Failed to spawn {blueprint.id}")


def run_combination(world, planner, route_id, condition_id, output):
    condition, blueprint_id = CONDITIONS[condition_id]
    spec = ROUTES[route_id]
    world_map = world.get_map()
    start_wp = world_map.get_waypoint(carla.Location(x=spec["start"][0], y=spec["start"][1]), project_to_road=True)
    end_wp = world_map.get_waypoint(carla.Location(x=spec["end"][0], y=spec["end"][1]), project_to_road=True)
    route = planner.trace_route(start_wp.transform.location, end_wp.transform.location)
    route_length = sum(a[0].transform.location.distance(b[0].transform.location) for a, b in zip(route, route[1:]))
    actors = []
    rgb_queue, depth_queue, lidar_queue, collision_queue = queue.Queue(), queue.Queue(), queue.Queue(), queue.Queue()
    rows, collisions = [], []
    try:
        library = world.get_blueprint_library()
        ego_transform = min(
            world_map.get_spawn_points(),
            key=lambda transform: transform.location.distance(start_wp.transform.location),
        )
        ego_transform.location.z += 0.20
        ego = world.spawn_actor(library.find("vehicle.tesla.model3"), ego_transform)
        actors.append(ego)

        obstacle = None
        obstacle_arc = None
        if blueprint_id:
            obstacle_arc = min(28.0, route_length - 5.0)
            obstacle_location = trace_location(route, obstacle_arc)
            obstacle_wp = world_map.get_waypoint(obstacle_location, project_to_road=True)
            obstacle_transform = carla.Transform(
                carla.Location(obstacle_wp.transform.location.x, obstacle_wp.transform.location.y, obstacle_wp.transform.location.z + 0.02),
                carla.Rotation(yaw=obstacle_wp.transform.rotation.yaw + 90.0),
            )
            obstacle = spawn_static(world, library.find(blueprint_id), obstacle_transform)
            actors.append(obstacle)
            world.tick()
            # Curved routes need more than four fixed-point updates to reach the
            # frozen 25 +/- 0.5 m surface-gap gate for every asset footprint.
            for _ in range(12):
                gap = surface_gap(ego, obstacle)
                if abs(gap - 25.0) <= 0.05:
                    break
                obstacle_arc = min(max(obstacle_arc + 25.0 - gap, 5.0), route_length - 3.0)
                obstacle_location = trace_location(route, obstacle_arc)
                obstacle_wp = world_map.get_waypoint(obstacle_location, project_to_road=True)
                obstacle_transform.location = carla.Location(
                    obstacle_wp.transform.location.x,
                    obstacle_wp.transform.location.y,
                    obstacle_wp.transform.location.z + 0.02,
                )
                obstacle_transform.rotation.yaw = obstacle_wp.transform.rotation.yaw + 90.0
                obstacle.set_transform(obstacle_transform)
                world.tick()

        rgb_bp = library.find("sensor.camera.rgb")
        rgb_bp.set_attribute("image_size_x", "960")
        rgb_bp.set_attribute("image_size_y", "480")
        rgb_bp.set_attribute("fov", "120")
        rgb_bp.set_attribute("sensor_tick", "0.0")
        camera = world.spawn_actor(rgb_bp, carla.Transform(carla.Location(x=1.3, z=2.3)), attach_to=ego)
        depth_bp = library.find("sensor.camera.depth")
        depth_bp.set_attribute("image_size_x", "960")
        depth_bp.set_attribute("image_size_y", "480")
        depth_bp.set_attribute("fov", "120")
        depth_bp.set_attribute("sensor_tick", "0.0")
        depth = world.spawn_actor(depth_bp, carla.Transform(carla.Location(x=1.3, z=2.3)), attach_to=ego)
        lidar_bp = library.find("sensor.lidar.ray_cast")
        lidar_bp.set_attribute("channels", "64")
        lidar_bp.set_attribute("range", "50")
        lidar_bp.set_attribute("points_per_second", "640000")
        lidar_bp.set_attribute("rotation_frequency", "20")
        lidar_bp.set_attribute("sensor_tick", "0.0")
        lidar = world.spawn_actor(lidar_bp, carla.Transform(carla.Location(x=1.3, z=2.5), carla.Rotation(yaw=-90.0)), attach_to=ego)
        collision = world.spawn_actor(library.find("sensor.other.collision"), carla.Transform(), attach_to=ego)
        actors.extend([camera, depth, lidar, collision])
        camera.listen(rgb_queue.put)
        depth.listen(depth_queue.put)
        lidar.listen(lidar_queue.put)
        collision.listen(collision_queue.put)
        world.tick()

        if obstacle is None:
            result = {
                "route_id": route_id, "condition_id": condition_id, "condition": condition,
                "status": "passed", "route_length_m": route_length,
                "projected_start": [start_wp.transform.location.x, start_wp.transform.location.y, start_wp.transform.location.z],
                "projected_end": [end_wp.transform.location.x, end_wp.transform.location.y, end_wp.transform.location.z],
                "note": "No-obstacle geometry control; obstacle-specific gates are not applicable.",
            }
            return result

        initial_gap = surface_gap(ego, obstacle)
        initial_transform = obstacle.get_transform()
        initial_center = bbox_center(obstacle)
        lane_width = obstacle_wp.lane_width
        lane_yaw = math.radians(obstacle_wp.transform.rotation.yaw)
        lateral_radius = support_radius(obstacle, -math.sin(lane_yaw), math.cos(lane_yaw))
        road_occupancy_ratio = min(1.0, 2.0 * lateral_radius / lane_width)
        yaw = math.radians(ego.get_transform().rotation.yaw)
        ego.set_target_velocity(carla.Vector3D(x=3.0 * math.cos(yaw), y=3.0 * math.sin(yaw)))
        braking = False
        stopped_frames = 0
        max_lidar_points = 0
        saved_evidence = False
        projection_evidence = None
        depth_frames_matched = True
        for step in range(300):
            gap = surface_gap(ego, obstacle)
            if gap <= 15.0:
                braking = True
            ego.apply_control(carla.VehicleControl(throttle=0.0 if braking else 0.28, brake=1.0 if braking else 0.0))
            frame = world.tick()
            image = wait_frame(rgb_queue, frame)
            depth_image = wait_frame(depth_queue, frame)
            depth_frames_matched = depth_frames_matched and depth_image.frame == frame
            measurement = wait_frame(lidar_queue, frame)
            count, points, mask = lidar_points_in_bbox(measurement, lidar, obstacle)
            max_lidar_points = max(max_lidar_points, count)
            projection = camera_bbox_projection(camera, obstacle, 960, 480, 120.0)
            if projection["visible"] and gap <= 20.0 and not saved_evidence:
                image.save_to_disk(str(output / "rgb_visible.png"), carla.ColorConverter.Raw)
                depth_image.save_to_disk(str(output / "depth_visible.png"), carla.ColorConverter.LogarithmicDepth)
                np.save(output / "lidar_visible.npy", points)
                np.save(output / "lidar_visible_mask.npy", mask)
                projection_evidence = projection
                saved_evidence = True
            while True:
                try:
                    event = collision_queue.get_nowait()
                except queue.Empty:
                    break
                collisions.append({"frame": event.frame, "other_actor": event.other_actor.type_id})
            current_speed = speed(ego)
            rows.append({
                "step": step, "world_frame": frame, "surface_gap_m": gap,
                "speed_mps": current_speed, "brake": 1.0 if braking else 0.0,
                "lidar_obstacle_points": count, "bbox_projected_visible": projection["visible"],
            })
            stopped_frames = stopped_frames + 1 if braking and current_speed < 0.1 else 0
            if stopped_frames >= 20:
                break

        final_transform = obstacle.get_transform()
        movement = initial_transform.location.distance(final_transform.location)
        result = {
            "route_id": route_id, "condition_id": condition_id, "condition": condition,
            "status": "passed",
            "route_length_m": route_length,
            "blueprint_id": obstacle.type_id,
            "obstacle_arc_m": obstacle_arc,
            "obstacle_transform": {
                "location": [initial_transform.location.x, initial_transform.location.y, initial_transform.location.z],
                "rotation": [initial_transform.rotation.pitch, initial_transform.rotation.yaw, initial_transform.rotation.roll],
            },
            "obstacle_bbox_size": [2 * obstacle.bounding_box.extent.x, 2 * obstacle.bounding_box.extent.y, 2 * obstacle.bounding_box.extent.z],
            "obstacle_bbox_center": [initial_center.x, initial_center.y, initial_center.z],
            "road_pitch_deg": obstacle_wp.transform.rotation.pitch,
            "lane_width_m": lane_width,
            "road_occupancy_ratio": road_occupancy_ratio,
            "initial_surface_gap_m": initial_gap,
            "maximum_lidar_obstacle_points": max_lidar_points,
            "camera_projection_evidence": projection_evidence,
            "depth_frames_matched": depth_frames_matched,
            "object_movement_m": movement,
            "brake_trigger_gap_m": 15.0,
            "first_brake": next((row for row in rows if row["brake"] > 0.5), None),
            "final_surface_gap_m": rows[-1]["surface_gap_m"],
            "final_speed_mps": rows[-1]["speed_mps"],
            "collisions": collisions,
            "stopped_before_collision": not collisions and rows[-1]["speed_mps"] < 0.1 and rows[-1]["surface_gap_m"] >= 2.0,
            "records": rows,
        }
        gates = {
            "surface_gap": abs(initial_gap - 25.0) <= 0.5,
            "camera_visible": saved_evidence,
            "depth_synchronized": depth_frames_matched and (output / "depth_visible.png").exists(),
            "local_lidar_returns": max_lidar_points > 0,
            "object_fixed": movement <= 0.01,
            "scripted_stop": result["stopped_before_collision"],
        }
        result["gates"] = gates
        result["status"] = "passed" if all(gates.values()) else "blocked"
        return result
    finally:
        for actor in reversed(actors):
            try:
                if actor.is_alive:
                    actor.destroy()
            except RuntimeError:
                pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2030)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    agents_root = CARLA_PYTHONAPI
    sys.path.insert(0, str(agents_root))
    from agents.navigation.global_route_planner import GlobalRoutePlanner

    client = carla.Client(args.host, args.port)
    client.set_timeout(60.0)
    world = client.load_world("Town02")
    original = world.get_settings()
    summary = []
    try:
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = 0.05
        settings.no_rendering_mode = False
        world.apply_settings(settings)
        world.set_weather(carla.WeatherParameters.ClearNoon)
        planner = GlobalRoutePlanner(world.get_map(), 0.5)
        for route_id in ROUTES:
            for condition_id in CONDITIONS:
                target = args.output / route_id / condition_id
                target.mkdir(parents=True, exist_ok=True)
                result = run_combination(world, planner, route_id, condition_id, target)
                (target / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
                summary.append({k: v for k, v in result.items() if k != "records"})
                print(route_id, condition_id, result["status"])
        payload = {
            "protocol_version": "phase04-pilot-v2-36runs",
            "results": summary,
            "all_passed": all(row["status"] == "passed" for row in summary),
        }
        (args.output / "summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(json.dumps(payload, indent=2))
        if not payload["all_passed"]:
            raise SystemExit(2)
    finally:
        world.apply_settings(original)


if __name__ == "__main__":
    main()
