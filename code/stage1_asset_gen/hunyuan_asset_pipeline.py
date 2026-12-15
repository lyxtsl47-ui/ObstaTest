#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import argparse
import gc
import json
import sys
import time
from pathlib import Path

import torch
import trimesh
from PIL import Image


REPO = HUNYUAN3D_REPO
MODEL_ROOT = HUNYUAN3D_MODELS

sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "hy3dshape"))
sys.path.insert(0, str(REPO / "hy3dpaint"))

from torchvision_fix import apply_fix

apply_fix()


def mesh_stats(path):
    loaded = trimesh.load(path, force="scene")
    mesh = loaded.dump(concatenate=True)
    components = mesh.split(only_watertight=False)
    return {
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "components": int(len(components)),
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "bounds": mesh.bounds.tolist(),
        "extents": mesh.extents.tolist(),
        "surface_area": float(mesh.area),
        "volume_if_watertight": float(mesh.volume) if mesh.is_watertight else None,
    }


def save_record(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def shape(args, paths, record):
    from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dshape.rembg import BackgroundRemover

    source = Image.open(args.input)
    t_rmbg_start = time.time()
    if args.preserve_alpha:
        if source.mode != "RGBA" or source.getextrema()[3] == (255, 255):
            raise ValueError("--preserve-alpha requires an RGBA input with transparency")
        processed = source
        t_rmbg_s = 0.0
    else:
        processed = BackgroundRemover()(source.convert("RGB"))
        t_rmbg_s = time.time() - t_rmbg_start
    processed.save(paths["processed"])

    torch.cuda.reset_peak_memory_stats()
    dit_started = time.time()
    started = time.time()
    pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        str(MODEL_ROOT),
        subfolder="hunyuan3d-dit-v2-1",
        dtype=torch.float16,
        variant="fp16",
        device="cuda",
    )
    generator = torch.Generator(device="cuda").manual_seed(args.seed)
    mesh = pipeline(
        image=processed,
        num_inference_steps=args.steps,
        guidance_scale=args.guidance,
        generator=generator,
        octree_resolution=args.octree,
        mc_algo="mc",
        output_type="trimesh",
    )[0]
    mesh.export(paths["raw"])
    t_shape_dit_s = time.time() - dit_started
    record["shape"] = {
        "status": "passed",
        "elapsed_seconds": time.time() - started,
        "t_rmbg_s": t_rmbg_s,
        "t_shape_dit_s": t_shape_dit_s,
        "peak_cuda_bytes": int(torch.cuda.max_memory_allocated()),
        "output": str(paths["raw"]),
        "processed_image": str(paths["processed"]),
        "mesh": mesh_stats(paths["raw"]),
    }
    save_record(paths["record"], record)
    del mesh, pipeline
    gc.collect()
    torch.cuda.empty_cache()


def paint(paths, record):
    from textureGenPipeline import Hunyuan3DPaintConfig, Hunyuan3DPaintPipeline

    torch.cuda.reset_peak_memory_stats()
    config = Hunyuan3DPaintConfig(max_num_view=6, resolution=512)
    config.multiview_pretrained_path = str(MODEL_ROOT)
    config.dino_ckpt_path = str(DINOV2_MODELS)
    config.realesrgan_ckpt_path = str(REPO / "hy3dpaint" / "ckpt" / "RealESRGAN_x4plus.pth")
    config.multiview_cfg_path = str(REPO / "hy3dpaint" / "cfgs" / "hunyuan-paint-pbr.yaml")
    config.custom_pipeline = str(REPO / "hy3dpaint" / "hunyuanpaintpbr")

    started = time.time()
    pipeline = Hunyuan3DPaintPipeline(config)
    output = Path(
        pipeline(
            mesh_path=str(paths["raw"]),
            image_path=str(paths["processed"]),
            output_mesh_path=str(paths["textured"]),
            use_remesh=True,
            save_glb=False,
        )
    )
    record["paint"] = {
        "status": "passed",
        "elapsed_seconds": time.time() - started,
        "peak_cuda_bytes": int(torch.cuda.max_memory_allocated()),
        "output": str(output),
        "max_num_view": 6,
        "resolution": 512,
        "mesh": mesh_stats(output),
    }
    save_record(paths["record"], record)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("shape", "paint"))
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--source-page", required=True)
    parser.add_argument("--license", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--guidance", type=float, default=5.0)
    parser.add_argument("--octree", type=int, default=384)
    parser.add_argument("--preserve-alpha", action="store_true")
    args = parser.parse_args()

    generated = args.work_dir / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    paths = {
        "processed": args.work_dir / "input_rgba.png",
        "raw": generated / "shape_raw.glb",
        "textured": generated / "textured_raw.obj",
        "record": args.work_dir / "generation-record.json",
    }
    record = {}
    if paths["record"].exists():
        record = json.loads(paths["record"].read_text(encoding="utf-8"))
    record.update(
        {
            "asset_id": args.asset_id,
            "input": {
                "path": str(args.input),
                "source_page": args.source_page,
                "license": args.license,
            },
            "model": {
                "repo": "tencent/Hunyuan3D-2.1",
                "revision": "0b94677654c57bb9a6b6845cd7b704ccf551d327",
                "code_commit": "82920d643c0dc2f7bfd7255f45f62d386edfe60c",
            },
            "parameters": {
                "seed": args.seed,
                "steps": args.steps,
                "guidance": args.guidance,
                "octree": args.octree,
                "mc_algo": "mc",
                "dtype": "float16",
                "texture_views": 6,
                "texture_resolution": 512,
                "preprocessing": "preserved_input_alpha" if args.preserve_alpha else "background_remover",
            },
        }
    )
    save_record(paths["record"], record)
    if args.stage == "shape":
        shape(args, paths, record)
    else:
        if not paths["raw"].is_file() or not paths["processed"].is_file():
            raise FileNotFoundError("shape output and processed image are required before paint")
        paint(paths, record)


if __name__ == "__main__":
    main()
