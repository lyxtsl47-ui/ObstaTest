# Paper ↔ code mapping (Stages 1–3)

| Paper section | Release location |
|---------------|------------------|
| §Asset generation | `stage1_asset_gen/` |
| §Scenario construction | `stage2_carla_scenario/` |
| §Closed-loop testing | `stage3_closed_loop/` |
| Table oracle rules | `stage3_closed_loop/oracle/label_interaction.py` |
| Paper §3.4 / Algorithm 1 (batch + k-of-N seeds) | `run_trials_from_manifest.py` + `analysis/reproducible_additional_failures.py` |

**Implementation notes (for reviewers):** CARLA/Unreal asset export (`stage1_asset_gen/12_prepare_asset_blender.py`) constructs multi-component convex `UCX` collision hulls alongside the automated `CoACD` convex decomposition utility (`stage1_asset_gen/coacd_decompose_mesh.py`); pre-flight placement (`stage2_carla_scenario/runtime_preflight.py`) calibrates longitudinal surface gaps along the route with bounded lane/curb clearance checks; and the test oracle (`stage3_closed_loop/oracle/label_interaction.py`) pairs actor-filtered collisions with logged horizontal XY AABB overlap.
