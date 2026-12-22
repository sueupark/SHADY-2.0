# SHADY 2.0 · Crosswalk research architecture

The research question is how a compact shelter can protect waiting pedestrians while limiting unnecessary deployment. The waiting area, canopy envelope, curb ramp and through route have separate boundaries. Configurable dimensions are illustrative. Deployment describes the fraction of the maximum projection. Coverage measures the share of waiting foot points inside the deployed footprint.

Camera tracks or simulated trajectories → waiting classifier → local occupancy and distribution → Random Forest demand → multi-cycle forecast and coverage optimization → AUTO or human request → independent virtual interlocks → simulated footprint → geometric coverage. Saved corrections feed periodic retraining. The offline mapping experiment and the disabled ESP32 bench remain separate.

![Information flow](../reports/energy/figures/architecture.png)

## Geometry and data contracts

An axis-aligned rectangle is [left, top, width, height]. Site X increases to the right and Y toward the rear of the sidewalk. The default 16 × 11 m scene contains a 12 × 5 m pedestrian sidewalk, two road rectangles, a 3.5 × 2.25 m waiting zone, a 3 × 2 m maximum canopy, a separate 2.2 × 1.5 m curb ramp, a 2.2 m crossing and a 1.8 m deep route. These are assumptions for one intersection. Editing the layout requires reviewing connecting paths, ramp alignment, signal placement and decorative features. Polygonal surveys and obstacle clearances remain future work.

The detector writes projections to CSV. The replay adapter classifies each recorded frame before dashboard sampling. Simulated actors feed the same classifier without disclosing their intended action. Session state is keyed by the browser's ID. The client samples at roughly four updates per second. Each step advances 0.25 simulated seconds. Acceleration runs up to 40 such steps per request. Network and processing latency affect wall-clock speed. Session state persists across demand changes. Reset and switching between replay and generated tracks start a new session state. Different sessions share a model and SQLite history. The browser has no route to the motor service.

The model expects an ordered list of ten features. Geometry and feature names are checked when loading. The crosswalk worker reads only its own training and feedback data. Initial and latest candidate files are separate. The hardware bridge continues loading models/extension.joblib exclusively.

![Classification](../reports/crosswalk/diagrams/behavior.png)
![Experiment boundaries](../reports/crosswalk/diagrams/experiments.png)


## Controller state

The FastAPI session owns the demand filter, cycle history, timer state, current target, position and movement totals. While advancing, the controller finishes the selected movement at the configured virtual speed. Independent checks run every step. The dashboard receives prediction, approved, applied, decision, reason and safety separately. It plots a vertically mirrored crop of the same site coordinates so the sidewalk appears above the road. The UI does not estimate physical position. See [energy methods](ENERGY.md) for the optimization, units and experiment assumptions.
