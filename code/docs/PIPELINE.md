# Pipeline call chain

## Stage 1 — Asset generation

| Step | Script | Input | Output |
|------|--------|-------|--------|
| 0 | `01_acquire_references.py` | Wikimedia queries | `references-v1/*.jpg` + CSV |
| 1 | `02_screen_reference_pool.py` | reference CSV | screened pool |
| 2 | `03_freeze_references.py` | screened pool | `reference-manifest-frozen-v2.csv` |
| 3 | `04_generate_shapes_pass1.py` | frozen ref + manifest | `generated-assets/<id>/generated/shape_raw.glb` |
| 4 | `05–06_generate_shapes_retry_*.py` | manifest retries | additional shape attempts |
| 5 | `07_audit_shapes.py` | `shape_raw.glb` | `shape-mesh-audit.json`, Blender previews |
| 6 | `08–10_freeze_shape_gate_*.py` | audits + contact sheets | manifest status accept/reject |
| 7 | `hunyuan_asset_pipeline.py paint` (via `11_paint_accepted.py`) | accepted shape | `textured_raw.obj` |
| 8 | `12_prepare_asset_blender.py` | textured mesh | FBX + UCX hulls + normalized GLB |
| 9 | `13_prepare_carla_package.py` | prepared assets | `carla-package/Phase05Generated/Phase05Generated.json` |
| 10 | `14_verify_prepared.py` | preparation reports | audit JSON |
| opt | `coacd_decompose_mesh.py` | normalized GLB | convex part stats JSON |

Hunyuan entrypoint: `hunyuan_asset_pipeline.py shape|paint`.

## Stage 2 — CARLA scenario & preflight

| Step | Script | Input | Output |
|------|--------|-------|--------|
| R | `select_routes.py` | CARLA maps | `route_manifest_v3.csv` (frozen copy in `config/`) |
| V | `validate_spawned_assets.py` | cooked blueprints | per-asset sensor smoke |
| P | `preflight_driver.py` | routes CSV + blueprints | `runtime-preflight-v2/<route>/<asset>/result.json` + evidence frames |
| core | `runtime_preflight.py` | invoked by driver | 6 gates: surface gap 25±0.5 m, camera, depth sync, LiDAR ROI, static pose, scripted stop |
| viz | `plot_lidar_inspection.py` | `lidar_visible.npy` + mask | BEV/side LiDAR figure |

Cook: `vendor/carla_import/Import.py` with package JSON from stage 1.

## Stage 3 — Closed-loop testing

| Step | Script | Input | Output |
|------|--------|-------|--------|
| M | `build_run_manifest.py` | routes CSV + preflight summary | `run-manifest-*.csv` |
| T | `run_trial.py` | manifest row + PCLA agent id | `result.json`, optional RGB log |
| B | `run_trials_from_manifest.py` | manifest + preflight summary | `run-status.csv` |
| O | `oracle/label_interaction.py` | `result.json` | `oracle_verdict` JSON |
| R | `analysis/reproducible_additional_failures.py` | run-status + pair list | k-of-N report |

See `stage3_closed_loop/README.md`. ADS weights are **not** included.
