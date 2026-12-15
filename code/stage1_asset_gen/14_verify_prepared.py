#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import json
from pathlib import Path

reports = sorted(PHASE05_DIR.glob("generated-assets/*/prepared/asset-preparation.json"))
issues, rows = [], []
for path in reports:
    data = json.loads(path.read_text(encoding="utf-8"))
    dims, target = data["dimensions_m"], data["target_dimensions_m"]
    mismatch = [abs(a - b) for a, b in zip(dims, target)]
    if max(mismatch) > 1e-4: issues.append(f"dimension mismatch: {data['attempt_id']} {dims} != {target}")
    if not Path(data["fbx"]).is_file(): issues.append(f"missing FBX: {data['attempt_id']}")
    if not data["collision_meshes"]: issues.append(f"missing collisions: {data['attempt_id']}")
    rows.append({"attempt_id": data["attempt_id"], "category": data["category"], "dimensions_m": dims,
        "collision_count": len(data["collision_meshes"]), "fbx_bytes": Path(data["fbx"]).stat().st_size})
result = {"prepared_count": len(rows), "issues": issues, "assets": rows}
(PHASE05_DIR / "prepared-assets-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
if len(rows) != 8 or issues: raise SystemExit(1)
