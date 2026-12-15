#!/usr/bin/env python3
"""Plot runtime-preflight LiDAR evidence with obstacle (OOD) ROI in red."""
from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

# CARLA ray_cast with yaw=-90 on ego: saved points use lateral=x, forward=y.
FORWARD_AXIS = 1
LATERAL_AXIS = 0
HEIGHT_AXIS = 2


def load_evidence(folder: Path) -> tuple[np.ndarray, np.ndarray, dict]:
    pts = np.load(folder / "lidar_visible.npy")
    mask = np.load(folder / "lidar_visible_mask.npy").astype(bool)
    meta = {}
    result_path = folder / "result.json"
    if result_path.is_file():
        meta = json.loads(result_path.read_text(encoding="utf-8"))
    return pts, mask, meta


def plot_lidar_inspection(
    pts: np.ndarray,
    mask: np.ndarray,
    output: Path,
    *,
    title: str,
    forward_max: float = 25.0,
    dpi: int = 180,
) -> None:
    forward = pts[:, FORWARD_AXIS]
    lateral = pts[:, LATERAL_AXIS]
    height = pts[:, HEIGHT_AXIS]
    in_range = (forward > 0.0) & (forward < forward_max)
    bg = in_range & ~mask
    roi = mask & in_range

    figure, axes = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
    axes[0].scatter(lateral[bg], forward[bg], s=1, c="steelblue", alpha=0.35)
    axes[0].scatter(lateral[roi], forward[roi], s=18, c="red", linewidths=0)
    axes[0].set(xlabel="lateral x (m)", ylabel="forward y (m)", title="Top view (BEV)")
    axes[0].set_xlim(-8, 8)
    axes[0].set_ylim(0, forward_max)
    axes[0].set_aspect("equal")

    axes[1].scatter(forward[bg], height[bg], s=1, c="steelblue", alpha=0.35)
    axes[1].scatter(forward[roi], height[roi], s=18, c="red", linewidths=0)
    axes[1].set(
        xlabel="forward y (m)",
        ylabel="height relative to LiDAR z (m)",
        title="Side view",
    )
    axes[1].set_xlim(0, forward_max)
    axes[1].set_ylim(-2.5, 2.5)

    figure.suptitle(title)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=dpi)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence_dir", type=Path, help="Preflight folder with lidar_visible*.npy")
    parser.add_argument("output", type=Path)
    parser.add_argument("--forward-max", type=float, default=25.0)
    parser.add_argument("--dpi", type=int, default=180)
    args = parser.parse_args()

    pts, mask, meta = load_evidence(args.evidence_dir)
    condition = meta.get("condition") or meta.get("condition_id") or args.evidence_dir.name
    route = meta.get("route_id", "")
    roi_n = int(mask.sum())
    title = (
        f"{condition} OOD LiDAR check ({route}); "
        f"red obstacle ROI = {roi_n} pts"
    )
    plot_lidar_inspection(
        pts,
        mask,
        args.output,
        title=title,
        forward_max=args.forward_max,
        dpi=args.dpi,
    )
    print(f"saved {args.output} points={len(pts)} roi={roi_n}")


if __name__ == "__main__":
    main()