"""Resolve ObstaTest paths from environment (no hardcoded server paths)."""
from __future__ import annotations

import os
from pathlib import Path

OBSTATEST_ROOT = Path(os.environ.get("OBSTATEST_ROOT", Path(__file__).resolve().parents[1])).resolve()
ROOT = OBSTATEST_ROOT
PHASE05_DIR = Path(os.environ.get("PHASE05_DATA", OBSTATEST_ROOT / "data" / "phase05")).resolve()

STAGE1_DIR = OBSTATEST_ROOT / "stage1_asset_gen"
STAGE2_DIR = OBSTATEST_ROOT / "stage2_carla_scenario"
STAGE3_DIR = OBSTATEST_ROOT / "stage3_closed_loop"

def _path(env_key: str, default: Path) -> Path:
    raw = os.environ.get(env_key)
    return Path(raw).resolve() if raw else default.resolve()

HUNYUAN_PYTHON = _path("HUNYUAN_PYTHON", OBSTATEST_ROOT / ".venv-hunyuan/bin/python")
BLENDER_BIN = _path("BLENDER_BIN", OBSTATEST_ROOT / "third_party/blender/blender")
CARLA_ROOT = _path("CARLA_ROOT", OBSTATEST_ROOT / "third_party/carla/CARLA_0.9.15")
CARLA_PYTHONAPI = CARLA_ROOT / "PythonAPI" / "carla"
HUNYUAN3D_REPO = _path("HUNYUAN3D_REPO", OBSTATEST_ROOT / "third_party/Hunyuan3D-2.1")
HUNYUAN3D_MODELS = _path("HUNYUAN3D_MODELS", OBSTATEST_ROOT / "third_party/Hunyuan3D-2.1-models")
DINOV2_MODELS = _path("DINOV2_MODELS", OBSTATEST_ROOT / "third_party/dinov2-giant-model")
HUNYUAN_PIPELINE_PY = STAGE1_DIR / "hunyuan_asset_pipeline.py"
MESH_AUDIT_PY = STAGE1_DIR / "mesh_shape_audit.py"
RENDER_PREVIEWS_PY = STAGE1_DIR / "render_shape_previews_blender.py"
PREPARE_BLENDER_PY = STAGE1_DIR / "12_prepare_asset_blender.py"
COOK_IMPORT_PY = STAGE2_DIR / "vendor" / "carla_import" / "Import.py"
PCLA_ROOT = _path("PCLA_ROOT", OBSTATEST_ROOT / "third_party/PCLA")
TRIAL_PYTHON = _path("TRIAL_PYTHON", OBSTATEST_ROOT / ".venv-trial/bin/python")
