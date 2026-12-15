#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import csv
import json
import subprocess
from pathlib import Path

PHASE = PHASE05_DIR
with (PHASE / "generation-attempt-manifest-v1.csv").open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))

for row in rows:
    if row["status"] != "shape_complete":
        continue
    attempt = PHASE / "generated-assets" / row["attempt_id"]
    mesh = attempt / "generated" / "shape_raw.glb"
    audit = attempt / "shape-mesh-audit.json"
    previews = attempt / "shape-preview"
    if not audit.is_file():
        result = subprocess.run(
            [str(HUNYUAN_PYTHON), str(MESH_AUDIT_PY), str(mesh)],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
        )
        audit.write_text(result.stdout, encoding="utf-8")
    if not (previews / "view_03.png").is_file():
        subprocess.run([
            str(BLENDER_BIN), "-b", "--python",
            str(RENDER_PREVIEWS_PY), "--", str(mesh), str(previews),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        if not (previews / "view_03.png").is_file():
            raise RuntimeError(f"Blender returned without producing previews for {row['attempt_id']}")

summary = []
for row in rows:
    audit = PHASE / "generated-assets" / row["attempt_id"] / "shape-mesh-audit.json"
    if audit.is_file():
        data = json.loads(audit.read_text(encoding="utf-8"))
        summary.append({"attempt_id": row["attempt_id"], **{k: data[k] for k in ("vertices", "faces", "extents", "watertight", "component_count", "largest_component_area_fraction")}})
(PHASE / "shape-audit-a01-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"audited": len(summary)}, indent=2))
