# SHADY 2.0 · Adaptive pedestrian shelter

SHADY studies whether AI can anticipate shelter demand among pedestrians waiting at a crosswalk during strong sunlight and rain. The illustrative retractable canopy projects up to 2 m across a 3 m frontage. It serves a waiting area beside a curb ramp. People walking through the scene contribute to tracking but only classified waiters contribute to shelter demand.

[Render deployment guide](docs/RENDER.md) · [Open the local lab](http://127.0.0.1:8767/) · [Energy comparison](reports/energy-coverage/README.md) · [Earlier crosswalk report](reports/crosswalk/README.md) · [Architecture](docs/ARCHITECTURE.md) · [Development phases](docs/PHASES.md)

![Crosswalk simulation](reports/energy-coverage/screenshots/overview.png)

## Energy-aware operation

AUTO estimates demand over recent signal cycles. A WALK signal alone never orders retraction. AUTO opens only for confirmed waiters. Empty stops new arrivals. Existing pedestrians finish their trips and AUTO closes once the queue clears. Natural gaps get 30 seconds by default to let the next queue form. Adjust Queue gap under System controls. Occupied holds remain configurable. A full simulated stroke takes eight seconds at 1×. Tracks and supplied object bounds can stop either direction, including wind and Empty retractions. Opening assumes stationary simulated waiters have overhead clearance. Physical clearance is unverified. Simulated output stays distinct from the raw Random Forest prediction and the approved target. No physical actuator position is inferred.

At 1× choose Sunny and Reset. Watch the blue edge and Last movement as people queue. Select Rain while they wait. The farthest confirmed waiter sets the minimum target depth, even during opening. Try Sunny for several cycles at 12×, then select Empty at 40×. Watch the simulated sheet retract. Select Rain and Reset to see the clearance checks during opening. Changing presets preserves position and demand history. Reset starts a new simulation. Tune settings under System controls or in [energy.example.yaml](config/energy.example.yaml). The four tabs separate operation, tracking, experiments and configuration.

[Controller and energy methodology](docs/ENERGY.md) · [Changed files](reports/energy/FILES.md)

## Start the revised lab

From this project root run `make serve` with the installed virtual environment, trained artifacts and built frontend. Use one local process. Stop with Ctrl+C. See [interactive API documentation](http://127.0.0.1:8767/docs). The original lab remains available via `make legacy-serve` on port 8765 with its original model, data and feedback history.

On a clean Mac checkout with the documented conda cv Python 3.10 interpreter and Node 24, restore the environment and generate missing artifacts first.

```sh
/opt/anaconda3/envs/cv/bin/python -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
npm ci --prefix dashboard
make crosswalk-results
make crosswalk-test
make energy-results
make serve
```

The energy experiment uses the initial crosswalk forest and writes the current comparison to reports/energy-coverage and reference diagrams to reports/energy/figures. The optional `make energy-ui-test` command requires a local Chrome installation and uses a temporary service and database. Set CHROME_PATH for a nonstandard path.

The crosswalk results command regenerates the deterministic initial forest, isolated feedback experiment, metrics and plots. It does not regenerate screenshots, overwrite the legacy model, or erase saved crosswalk corrections. Use trusted joblib files only. See [evaluation methods](docs/EVALUATION.md) and [controls](dashboard/README.md).

## Recorded tracks

```sh
.venv/bin/python scripts/detect.py --crosswalk --source /path/to/clip.mp4 --origin real --output-dir logs/crossing --no-display
SHADY_RUN=logs/crossing make serve
```

Select the correct origin. Use `--ground-plane /path/to/measured.yaml` with verified point pairs before making metric claims. The default [example](config/crosswalk_plane.example.yaml) uses assumed points only. The first detector run may fetch published weights or tracker dependencies. The crosswalk option preserves the original detector outputs and adds waiting.jsonl, waiting_grid.csv and waiting_density.png. The exported coverage assumes full deployment. Reprocess an existing registered run at another illustrative deployment with `PYTHONPATH=src .venv/bin/python -m shady.perception.waiting_run logs/crossing --deployment 60`.

Select replay in the dashboard. Recorded IDs and frame times drive the classifier. Weather, deployment and signal remain simulated. The loader expects the intersection frame and keeps the clip in memory. Use the legacy lab for unregistered 3 × 12 m recordings. Real-world classifier and detector performance remain unmeasured here.

## Research boundaries

- [Geometry](config/intersection.example.yaml) defines all functional zone bounds, timing and virtual motion thresholds. [Behavior settings](config/behavior.example.yaml) control the classifier. Set SHADY_INTERSECTION and SHADY_BEHAVIOR to absolute YAML paths to override them. Regenerate the experiment and match the camera coordinate bounds after layout changes. Archive the prior crosswalk models, data, history and reports together before changing experiments.
- [SLAM](experiments/slam/README.md) is separate and awaits execution. [The ESP32 bench](firmware/README.md) retains the original five-feature model, manual controls and safety gate. Physical motion is disabled. No browser control reaches it.
- Screen geometry does not establish weather protection, structural safety, regulatory compliance, accessible installation or physical actuator position. See [safety boundaries](docs/SAFETY.md).
