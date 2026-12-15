# Stage 3 — Controlled closed-loop testing

Requires external **PCLA** checkout (`PCLA_ROOT`) and per-agent checkpoints (see `baselines/BASELINES.md`).

| Script | Role |
|--------|------|
| `build_run_manifest.py` | Build run CSV from routes + preflight summary |
| `run_trial.py` | Single ADS closed-loop episode |
| `run_trials_from_manifest.py` | Resumable batch driver |
| `oracle/label_interaction.py` | Multi-signal oracle verdict from `result.json` |
| `analysis/reproducible_additional_failures.py` | Paper Eq. (8) k-of-N reproducible additional-failure pairing |
| `analysis/compare_model_seeds.py` | Seed stability summaries |

Preflight summary JSON must include `all_passed: true` and optional `placement_root` pointing at per-cell `result.json` trees.
