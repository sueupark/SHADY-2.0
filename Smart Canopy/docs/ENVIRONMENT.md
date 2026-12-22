# Environment snapshot

Measured on 21 December 2026 from `/Users/sueyoungpark/Downloads/Smart Canopy`. Re-run `make env` before any install. Disk space changes, and this file is a snapshot, not a live probe.

## Machine

| Item | Value |
| --- | --- |
| OS | macOS 13.2.1 (build 22D68), Darwin 22.3.0 |
| CPU | Apple Silicon, arm64 (kernel `ARM64_T8112`) |
| Disk | 228 GiB volume, about 5.1 GiB free (98% used on Data) |
| Shell | zsh |
| Git | 2.39.2 (Apple Git-143), `user.name=sue` |
| Node | v24.13.1, npm 11.8.0, arm64 darwin, `/usr/local/bin/node` |
| Homebrew | 6.0.6 at `/opt/homebrew/bin/brew` |
| Compiler | Apple clang 14.0.3 via Command Line Tools. `cmake` not on PATH |
| Docker | not installed |
| ROS 2 | not on PATH. `ROS_DISTRO` unset |

## Python

| Interpreter | Version | Role |
| --- | --- | --- |
| `/usr/bin/python3` | 3.9.6 | Apple CLT. Too old for this project. Do not `pip install` into it. |
| `/opt/anaconda3/bin/python` | 3.14.6 | Conda base. Has NumPy 2.4.6, pandas 3.0.3, scikit-learn 1.9.0, OpenCV 5.0.0, SciPy 1.18.0, Matplotlib 3.11.0, Pillow 12.3.0, uvicorn 0.40.0, SQLAlchemy 2.0.51. Missing when probed: FastAPI, PyTorch, Ultralytics. |
| `/opt/anaconda3/envs/cv/bin/python` | 3.10.21 | Preferred Phase 0 interpreter. Has NumPy 2.2.5, OpenCV 4.14.0, SciPy 1.15.3, Matplotlib 3.10.9, Pillow 12.3.0. Missing when probed: pandas, scikit-learn, FastAPI, PyTorch, Ultralytics. |

`PATH` resolves `python3` to `/usr/bin/python3` first, then Anaconda. A bare `python3` in a terminal is the wrong interpreter. The Makefile calls the `cv` interpreter by absolute path.

A second Anaconda path, `/Users/sueyoungpark/anaconda3`, appears in `conda env list` without an environment name. It was not selected.

Conda itself is about 7.2 GB, and the `cv` env is about 1.2 GB.

## What this snapshot blocks

- Installing PyTorch or Ultralytics. Weights and the CPU wheel are large relative to 5.1 GiB free.
- Docker Desktop, ROS 2, Gazebo, and RTAB-Map. They are absent, and the images are larger than the free space.
- Creating the React app. Node is new enough, but `node_modules` should wait until disk is free and Phase 6 has an API to talk to.
- Any claim about detector accuracy, SLAM drift, or actuator tracking. Those programs do not exist yet.

## What is safe to run now

```bash
cd "/Users/sueyoungpark/Downloads/Smart Canopy"
make env
make test
```

Both commands use packages already installed, or the standard library only (`make test`).
