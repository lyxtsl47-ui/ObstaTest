#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import json
import sys
from pathlib import Path

import trimesh


path = Path(sys.argv[1])
mesh = trimesh.load(path, force="mesh")
components = mesh.split(only_watertight=False)
areas = sorted((float(item.area) for item in components), reverse=True)
total = sum(areas)
report = {
    "path": str(path),
    "vertices": int(len(mesh.vertices)),
    "faces": int(len(mesh.faces)),
    "bounds": mesh.bounds.tolist(),
    "extents": mesh.extents.tolist(),
    "watertight": bool(mesh.is_watertight),
    "winding_consistent": bool(mesh.is_winding_consistent),
    "component_count": len(components),
    "largest_component_area_fraction": areas[0] / total if total else 0.0,
    "top_10_component_area_fraction": sum(areas[:10]) / total if total else 0.0,
    "top_20_component_areas": areas[:20],
}
print(json.dumps(report, indent=2))
