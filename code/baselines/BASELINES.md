# Baselines & toolchain inventory (links only — no weights)

Our closed-loop harness integrates **PCLA** orchestration (`https://github.com/PCLA-bridge/PCLA.git` @ `2bc9ff63`) to evaluate closed-loop agents alongside minimal environment wrappers. **Third-party ADS checkpoints are not redistributed here.**

## ADS under test (RQ2)

| ADS | Official repository | Pin (branch / commit / tag) | CARLA | Python / PyTorch | Integration notes |
|-----|---------------------|-----------------------------|-------|------------------|-------------------|
| **TCP** | [Thinklab-SJTU/Bench2DriveZoo](https://github.com/Thinklab-SJTU/Bench2DriveZoo) | branch `tcp/admlp` @ `8a08b07883f10b7d83f6bf5dd475bda91a91c50a` | 0.9.15 via Fail2Drive `f2d_carla` | Python 3.10; torch 2.2+cu121 (dedicated mmcv env) | Leaderboard `PYTHONPATH` wrapper; checkpoint path via env |
| **SimLingo** | [RenzKa/simlingo](https://github.com/RenzKa/simlingo) | upstream + PCLA bundle | 0.9.15 (`stage3_closed_loop/run_trial.py`) | Python 3.10 (`pcla_env`); torch 2.x | `PCLA/pcla_agents/simlingo/agent_simlingo.py` bridge; InternVL cache paths via env |
| **TransFuser v3** | [autonomousvision/transfuser](https://github.com/autonomousvision/transfuser) (Leaderboard 1.x agent via PCLA) | PCLA `transfuserv3/` snapshot | 0.9.15 | `pcla_env` | `pcla_agents/transfuserv3/submission_agent.py`; pretrained configs via env |
| **TF++** | [autonomousvision/fail2drive](https://github.com/autonomousvision/fail2drive) `team_code/sensor_agent.py` + [SimonGer/TFv5](https://huggingface.co/SimonGer/TFv5) weights | Fail2Drive @ `bceb18afb7d62e06e990739e013e750d92ad7a88`; ckpt `model_0030_0.pth` | 0.9.15 F2D build | `fail2drive_venv` | timm `regnety_032` cache; `PYTHONPATH` isolation in eval scripts |
| **PlanT 2.0** | [autonomousvision/plant2](https://github.com/autonomousvision/plant2) | HF `SimonGer/PlanT2` epoch=029 | 0.9.15 | `pcla_env` / plant2 stack | `pcla_agents/plant2/PlanT_agent.py`; checkpoint path in `agents.json` |
| **CaRL** | [autonomousvision/CaRL](https://github.com/autonomousvision/CaRL) | `pcla_agents/carl/` adapter | 0.9.15 Leaderboard 2.0 | `pcla_env`; `CUBLAS_WORKSPACE_CONFIG` | `pcla_agents/carl/eval_agent.py`; released CaRL weights |

## Key tools

| Tool | Official | Version / commit | Role |
|------|----------|------------------|------|
| **CARLA** | [carla-simulator/carla](https://github.com/carla-simulator/carla) | tag **0.9.15** (`d7b45c1e` on 0.9.15 branch) | Closed-loop sim + raycast LiDAR |
| **Hunyuan3D-2.1** | [Tencent-Hunyuan/Hunyuan3D-2.1](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1) | `82920d643c0dc2f7bfd7255f45f62d386edfe60c` | Image→shape + PBR paint |
| **CoACD** | [colin97/CoACD](https://github.com/colin97/CoACD) | PyPI **1.0.14** | Automated convex decomposition |
| **Fail2Drive** | [autonomousvision/fail2drive](https://github.com/autonomousvision/fail2drive) | `bceb18afb7d62e06e990739e013e750d92ad7a88` | External baseline assets & reference build |

## External adapter entrypoints

- TCP: `Bench2DriveZoo/team_code/tcp_b2d_agent.py`
- TF++ / PlanT (Fail2Drive): `fail2drive/team_code/sensor_agent.py`, `plant_agent.py`
- Closed-loop trial harness: `stage3_closed_loop/run_trial.py` (invoking `PCLA` via `agents.json`)
