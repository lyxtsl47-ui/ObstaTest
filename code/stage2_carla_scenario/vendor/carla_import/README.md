# CARLA 0.9.15 asset cook (external UE toolchain)

1. Build or install CARLA **0.9.15** with `Import.py` / `make import`.
2. Point `CARLA_ROOT` at the simulator tree.
3. Run Blender export (`12_prepare_asset_blender.py`) then `13_prepare_carla_package.py` to emit `Phase05Generated.json`.
4. Import:

```bash
export CARLA_ROOT=/path/to/CARLA_0.9.15
python Import.py --package ${PHASE05_DATA}/carla-package/Phase05Generated
```

`vendor/carla_import/Import.py` is the upstream CARLA 0.9.15 helper (MIT). Adjust `CARLA_ROOT` inside that script if not using the relative layout.
