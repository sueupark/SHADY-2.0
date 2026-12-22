# SHADY 2.0

Simulation-first adaptive sidewalk canopy. The local lab connects pedestrian positions, environmental controls, a trained Random Forest, an independent motion gate and SQLite feedback. No physical actuator is connected.

## Run the lab

From the project root with the installed .venv and built dashboard, run `make legacy-serve`. Open [the dashboard](http://127.0.0.1:8765/) or [API docs](http://127.0.0.1:8765/docs). Use one server process on localhost. Stop with Ctrl+C.

To rebuild from a clean copy on the development Mac, use the existing Python 3.10 conda cv interpreter and Node 24.

```sh
/opt/anaconda3/envs/cv/bin/python -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
npm ci --prefix dashboard
make legacy-dashboard
make train     # first run only, when the saved model does not exist
make test
make legacy-serve
```

Keep models/extension.joblib, data/synthetic/preferences.csv and logs/history.sqlite together when resuming a run. Load only trusted local joblib artifacts. Generated training data, reports, logs and weights are ignored by Git. The initial training command refuses to overwrite a model. The feedback demo uses a temporary model and database.

## Use recorded pedestrians

The existing YOLO11n and ByteTrack command can process a video or webcam index. Supply the actual origin. The first detector run may download pretrained weights and tracking dependencies.

```sh
.venv/bin/python scripts/detect.py --source /path/to/video.mp4 --origin real --output-dir logs/walk --no-display
SHADY_RUN=logs/walk make legacy-serve
```

Enable **Replay** in Controls. The server reads the completed run's detections.csv and run_meta.json at startup. It uses projected in-grid foot points, including empty frames, for the heatmap, count and occupancy. Playback samples the clip at the dashboard refresh rate. For long recordings, trim the clip first since positions are held in memory. The default 3 × 12 m projection is illustrative. Use measured correspondences in a separate ground-plane YAML for field work. Replay is offline. Weather and safety inputs remain simulated.

See [phases and measurement methods](PHASES.md), [dashboard controls](../dashboard/README.md), [SLAM lab](../experiments/slam/README.md), [safety](SAFETY.md) and [data origins](DATA.md).

## Phase 8 · ESP32-S3 bench

The [hardware runbook](../firmware/README.md) covers isolated HTTP telemetry, local overrides, commissioning and a single-actuator demonstration. Run `make bench-test` for host tests and `make firmware-build` to compile without flashing. Physical commissioning is pending. The dashboard remains simulation-only.
