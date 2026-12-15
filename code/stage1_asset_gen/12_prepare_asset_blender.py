import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1 :]
attempt_id, category = argv[0], argv[1]
collision_mode = "ucx"
for index, token in enumerate(argv):
    if token == "--collision-mode" and index + 1 < len(argv):
        collision_mode = argv[index + 1]
if collision_mode not in ("ucx", "single_hull"):
    raise ValueError(f"unsupported collision-mode {collision_mode}")

WORK = PHASE05_DIR / "generated-assets" / attempt_id
SOURCE = WORK / "generated" / "textured_raw.obj"
PREPARED = WORK / "prepared"
asset_name = "P5_" + attempt_id.replace("-", "_")
package_name = "Phase05GeneratedAblationHull" if collision_mode == "single_hull" else "Phase05Generated"
PACKAGE = PHASE05_DIR / "carla-package" / package_name
FBX = PACKAGE / "Props" / asset_name / f"{asset_name}.fbx"
GLB = PREPARED / f"{asset_name}_normalized.glb"
BLEND = PREPARED / f"{asset_name}.blend"
TARGETS = {
    "upholstered_sofa": (2.00, 0.85, 1.00),
    "office_chair": (0.70, 0.70, 1.15),
    "mattress": (2.00, 1.00, 0.25),
    "shopping_cart": (1.10, 0.65, 1.00),
    "cardboard_box_pile": (1.20, 0.90, 1.10),
    "overturned_trash_bin": (0.85, 0.85, 0.95),
    "fallen_ladder": (3.20, 0.55, 0.18),
    "fallen_bicycle": (1.75, 0.65, 1.05),
    "wooden_pallet": (1.20, 1.00, 0.18),
}
LADDER_LIKE = ("fallen_ladder", "wooden_pallet")


def bounds(obj):
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    lo = Vector(tuple(min(v[i] for v in corners) for i in range(3)))
    hi = Vector(tuple(max(v[i] for v in corners) for i in range(3)))
    return lo, hi


def add_box(name, center, dimensions, rotation_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=(0, 0, rotation_z))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.clear()
    obj.hide_render = True
    return obj


def collision_boxes(visual_name, dims):
    w, d, h = dims
    boxes = []

    def box(center, size, rotation=0.0):
        boxes.append(add_box(f"UCX_{visual_name}_{len(boxes):02d}", center, size, rotation))

    if collision_mode == "single_hull":
        box((0, 0, 0.5 * h), (0.96 * w, 0.96 * d, 0.96 * h))
        return boxes
    if category == "upholstered_sofa":
        box((0, 0, 0.42 * h), (0.88 * w, 0.82 * d, 0.28 * h))
        box((0, 0.34 * d, 0.73 * h), (0.88 * w, 0.15 * d, 0.52 * h))
        box((-0.45 * w, 0, 0.52 * h), (0.10 * w, 0.75 * d, 0.55 * h))
        box((0.45 * w, 0, 0.52 * h), (0.10 * w, 0.75 * d, 0.55 * h))
    elif category == "office_chair":
        box((0, 0, 0.50 * h), (0.82 * w, 0.78 * d, 0.12 * h))
        box((0, 0.32 * d, 0.76 * h), (0.80 * w, 0.12 * d, 0.45 * h))
        box((0, 0, 0.29 * h), (0.13 * w, 0.13 * d, 0.36 * h))
        for index in range(5):
            angle = 2 * math.pi * index / 5
            radius = 0.23 * w
            box((radius * math.cos(angle), radius * math.sin(angle), 0.08 * h), (0.52 * w, 0.09 * d, 0.07 * h), angle)
    elif category == "mattress":
        box((0, 0, 0.5 * h), (0.98 * w, 0.98 * d, 0.94 * h))
    elif category == "shopping_cart":
        box((0.05 * w, 0, 0.48 * h), (0.72 * w, 0.72 * d, 0.08 * h))
        box((0.05 * w, -0.37 * d, 0.70 * h), (0.75 * w, 0.07 * d, 0.46 * h))
        box((0.05 * w, 0.37 * d, 0.70 * h), (0.75 * w, 0.07 * d, 0.46 * h))
        box((-0.31 * w, 0, 0.70 * h), (0.07 * w, 0.72 * d, 0.46 * h))
        box((0.41 * w, 0, 0.70 * h), (0.07 * w, 0.72 * d, 0.46 * h))
        box((0, 0, 0.26 * h), (0.72 * w, 0.18 * d, 0.10 * h))
        for x in (-0.30 * w, 0.30 * w):
            for y in (-0.31 * d, 0.31 * d):
                box((x, y, 0.07 * h), (0.12 * w, 0.12 * d, 0.12 * h))
    elif category == "cardboard_box_pile":
        for layer, z_frac in enumerate((0.22, 0.52, 0.82)):
            shrink = 1.0 - 0.08 * layer
            box((0, 0, z_frac * h), (0.82 * w * shrink, 0.78 * d * shrink, 0.26 * h))
        box((0.32 * w, 0.28 * d, 0.62 * h), (0.22 * w, 0.20 * d, 0.18 * h))
    elif category == "overturned_trash_bin":
        box((0, 0, 0.35 * h), (0.78 * w, 0.78 * d, 0.45 * h))
        box((0, 0.22 * d, 0.78 * h), (0.72 * w, 0.34 * d, 0.38 * h))
        box((0, -0.18 * d, 0.55 * h), (0.85 * w, 0.14 * d, 0.12 * h))
    elif category == "fallen_ladder":
        for i, x_frac in enumerate((-0.38, -0.12, 0.14, 0.38)):
            box((x_frac * w, 0, 0.55 * h), (0.07 * w, 0.86 * d, 0.78 * h))
        for y_frac in (-0.30, 0.0, 0.30):
            box((0, y_frac * d, 0.35 * h), (0.92 * w, 0.06 * d, 0.06 * h))
    elif category == "fallen_bicycle":
        box((-0.05 * w, 0, 0.18 * h), (1.05 * w, 0.12 * d, 0.08 * h))
        box((-0.35 * w, 0, 0.42 * h), (0.08 * w, 0.62 * d, 0.62 * h))
        box((0.35 * w, 0, 0.42 * h), (0.08 * w, 0.62 * d, 0.62 * h))
        box((0.05 * w, 0.12 * d, 0.68 * h), (0.50 * w, 0.10 * d, 0.38 * h))
        box((0.32 * w, -0.08 * d, 0.52 * h), (0.22 * w, 0.08 * d, 0.16 * h))
    elif category == "wooden_pallet":
        box((0, 0, 0.18 * h), (0.94 * w, 0.94 * d, 0.16 * h))
        box((0, 0, 0.48 * h), (0.94 * w, 0.94 * d, 0.12 * h))
        box((0, 0, 0.78 * h), (0.94 * w, 0.94 * d, 0.16 * h))
        for x in (-0.35, 0.0, 0.35):
            box((x * w, 0, 0.5 * h), (0.08 * w, 0.86 * d, 0.78 * h))
    else:
        box((0, 0, 0.5 * h), (0.96 * w, 0.96 * d, 0.96 * h))
    return boxes


if category not in TARGETS:
    raise ValueError(category)
if not SOURCE.is_file():
    raise FileNotFoundError(SOURCE)
blender_started = time.time()
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(SOURCE))
meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
if not meshes:
    raise RuntimeError("no imported meshes")
bpy.ops.object.select_all(action="DESELECT")
for obj in meshes:
    obj.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
visual = bpy.context.object
visual.name = f"SM_{asset_name}"
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
lo, hi = bounds(visual)
extent = hi - lo
if category not in ("office_chair",) and category not in LADDER_LIKE and extent.y > extent.x:
    visual.rotation_euler.z += math.radians(90)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    lo, hi = bounds(visual)
    extent = hi - lo
target = TARGETS[category]
visual.scale = (target[0] / extent.x, target[1] / extent.y, target[2] / extent.z)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
lo, hi = bounds(visual)
visual.location += Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
lo, hi = bounds(visual)
dims = tuple(float(v) for v in (hi - lo))
collisions = collision_boxes(visual.name, dims)
PREPARED.mkdir(parents=True, exist_ok=True)
FBX.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
visual.select_set(True)
bpy.context.view_layer.objects.active = visual
bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", use_selection=True, export_apply=True)
bpy.ops.object.select_all(action="DESELECT")
visual.select_set(True)
for obj in collisions:
    obj.select_set(True)
bpy.context.view_layer.objects.active = visual
bpy.ops.export_scene.fbx(
    filepath=str(FBX),
    use_selection=True,
    object_types={"MESH"},
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_UNITS",
    axis_forward="-X",
    axis_up="Z",
    path_mode="COPY",
    embed_textures=True,
    bake_space_transform=False,
    add_leaf_bones=False,
)
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
strategy = (
    "single_axis_aligned_bounding_box"
    if collision_mode == "single_hull"
    else "category-specific decomposed boxes preserving major visible gaps"
)
report = {
    "attempt_id": attempt_id,
    "category": category,
    "collision_mode": collision_mode,
    "source": str(SOURCE),
    "asset_name": asset_name,
    "visual_mesh": visual.name,
    "dimensions_m": dims,
    "target_dimensions_m": target,
    "origin": "XY centered; minimum Z at zero",
    "collision_meshes": [obj.name for obj in collisions],
    "collision_strategy": strategy,
    "carla_package_root": str(PACKAGE),
    "fbx": str(FBX),
    "glb": str(GLB),
    "blend": str(BLEND),
    "blender_wall_seconds": round(time.time() - blender_started, 2),
}
(PREPARED / "asset-preparation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report, indent=2))