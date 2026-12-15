#!/usr/bin/env python3
"""Optional CoACD convex decomposition for analysis / ablation (runtime uses Blender UCX)."""
import argparse
import json
from pathlib import Path

import coacd
import numpy as np
import trimesh


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_mesh", type=Path)
    parser.add_argument("output_json", type=Path)
    parser.add_argument("--threshold", type=float, default=0.05)
    args = parser.parse_args()
    mesh = trimesh.load(args.input_mesh, force="mesh")
    parts = coacd.run_coacd(
        coacd.Mesh(np.asarray(mesh.vertices, np.float64), np.asarray(mesh.faces, np.int32)),
        threshold=args.threshold,
    )
    payload = {
        "input": str(args.input_mesh),
        "part_count": len(parts),
        "parts": [{"vertices": len(p[0]), "faces": len(p[1])} for p in parts],
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
