import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
source, output = Path(args[0]), Path(args[1])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(source))
meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
if not meshes:
    raise RuntimeError(f"No mesh found in {source}")
bpy.ops.object.select_all(action="DESELECT")
for obj in meshes:
    obj.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
visual = bpy.context.object
visual.data.materials.clear()
material = bpy.data.materials.new("AuditGray")
material.diffuse_color = (0.55, 0.58, 0.62, 1.0)
visual.data.materials.append(material)

corners = [visual.matrix_world @ Vector(corner) for corner in visual.bound_box]
low = Vector(tuple(min(v[i] for v in corners) for i in range(3)))
high = Vector(tuple(max(v[i] for v in corners) for i in range(3)))
center, extent = (low + high) / 2.0, high - low
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 8
scene.render.resolution_x = 512
scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.world.color = (0.06, 0.06, 0.06)
for location, energy, size in [((3, -3, 4), 1000, 4), ((-3, 2, 2), 600, 3)]:
    bpy.ops.object.light_add(type="AREA", location=location)
    bpy.context.object.data.energy = energy
    bpy.context.object.data.shape = "DISK"
    bpy.context.object.data.size = size
camera_data = bpy.data.cameras.new("AuditCamera")
camera = bpy.data.objects.new("AuditCamera", camera_data)
bpy.context.collection.objects.link(camera)
scene.camera = camera
radius = max(extent.length * 1.4, 3.0)
output.mkdir(parents=True, exist_ok=True)
for index, angle in enumerate((0.0, math.pi / 2, math.pi, 3 * math.pi / 2)):
    camera.location = (center.x + radius * math.cos(angle), center.y + radius * math.sin(angle), center.z + extent.z * 0.25)
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(output / f"view_{index:02d}.png")
    bpy.ops.render.render(write_still=True)
