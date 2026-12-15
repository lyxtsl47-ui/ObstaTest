# ObstaTest — validity-aware obstacle testing (code release)

Three stages: **(1)** image→3D assets, **(2)** route-aware preflight, **(3)** paired closed-loop testing with oracle labeling.

## Layout

- `stage1_asset_gen/` — Hunyuan3D, screening, Blender UCX, CARLA package
- `stage2_carla_scenario/` — surface-gap placement, six-gate preflight
- `stage3_closed_loop/` — ADS trials, batch runner, oracle & reproducibility analysis
- `baselines/BASELINES.md` — six ADS + tools (no weights)
- `common/obstatest_paths.py` — env-based paths (`PCLA_ROOT`, `CARLA_ROOT`, …)
- `docs/PIPELINE.md` — end-to-end script I/O map

## Environment

```bash
export OBSTATEST_ROOT=$(pwd)
export PYTHONPATH="$OBSTATEST_ROOT/common:$PYTHONPATH"
export PHASE05_DATA=$OBSTATEST_ROOT/data/phase05
export CARLA_ROOT=/path/to/CARLA_0.9.15
export HUNYUAN3D_REPO=/path/to/Hunyuan3D-2.1
export HUNYUAN3D_MODELS=/path/to/Hunyuan3D-2.1-models
export HUNYUAN_PYTHON=/path/to/hunyuan/venv/bin/python
export BLENDER_BIN=/path/to/blender-4.0/blender
pip install -r requirements.txt
```

Install the CARLA 0.9.15 Python API egg into the **stage2** venv. All Python scripts also automatically prepend `common/` to `sys.path`.

## Pipeline (happy path) & Configuration Notes

- See `docs/PIPELINE.md` for the full Stage 1–3 script call chain and `docs/METHOD_MAPPING.md` for paper-to-code mapping.
- `stage2_carla_scenario/config/route_manifest_v3.csv` lists the 6 candidate CARLA routes (`P5-R01`–`P5-R06`); the main study evaluates the 5 shared routes compatible across builds (excluding the route that crashes in the external Fail2Drive build).
- `stage2_carla_scenario/config/asset_targets_example.csv` and `stage3_closed_loop/build_run_manifest.py` provide minimal runnable examples; the full evaluation in the paper spans 34 hazard images and 31 integrated CARLA assets across all 7 categories.

## License

ObstaTest pipeline scripts: MIT-style (see per-file headers). Third-party tools retain their upstream licenses.
