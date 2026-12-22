# Development phases

## Foundations and perception

The package in src/shady includes environment checks, origin labels, independent safety rules, person tracking, ground-plane projection, coverage reporting and a bounding-box scorer. The detection pipeline writes annotated video and grid artifacts. Real-world detector accuracy and physical calibration remain unverified. Use fully labeled clips for scoring because predictions on unlabeled frames currently count as false positives.

## Phase 4 — Separate SLAM experiment

See [the Linux runbook](../experiments/slam/README.md). The generated SDF and geometry reference are available. ROS execution, estimated maps, RViz observations and measured localization metrics are pending.

## Phase 5 — Synthetic extension requests

Run `make train` once. The reproducible generator uses seed 42 and 5,000 synthetic rows. Each has lux (0–120,000), °C (−10 to 45), relative humidity (0–100%), pedestrian count (0–30) and fraction of six lateral 0.5 m bands occupied. People are placed into random bands. The target is a hypothetical comfort preference, not observed behavior. The generator combines square-root sunlight, temperature, a heat/humidity interaction, saturating pedestrian demand and spatial spread, adds Gaussian noise of two percentage points, then clips to 0–100%.

A 64-tree Random Forest with maximum depth 12 fits 4,000 rows. A fixed 1,000-row split is excluded from fitting. The rule baseline requests 0% when empty, 90% above or at 80,000 lx, 60% at 40,000 lx or 30 °C, and 20% otherwise. These are example thresholds. MAE and RMSE use percentage points, R² is dimensionless. See [scores](../reports/metrics/extension.json) and [predicted versus target](../reports/figures/extension.png).

## Phase 6 — Human feedback

The server samples events about every four seconds while a dashboard is open. A saved correction adds a separate event containing UTC time, features, model version, raw prediction, corrected target, applied position and source. Automatic samples never become training labels. The event log is shared by all local tabs.

Every 300 seconds while running, the worker checks SQLite for new corrections. Override with `RETRAIN_SECONDS=60 make serve`. It fits fresh trees on the original training split plus all saved corrections, weighted ten per correction. It evaluates both versions on the original synthetic holdout, records results in the evaluations table, and replaces the saved model atomically. The most recent comparison appears in /api/status. This simulation activates each refit even when synthetic error increases. Do not use those scores to infer human satisfaction. A separate unseen human test set would be needed.

Run `make feedback-demo` for an isolated experiment using 100 synthetic corrections of +10 points, capped at 100. The [comparison](../reports/metrics/feedback_demo.json) shows how the shift affects the original objective. Real feedback is untouched.

## Phase 7 — Simulation

The FastAPI service serves the built React client. AUTO requests the mean prediction across trees. MANUAL requests the slider value. Both pass through the independent safety policy. Virtual position changes are immediate, with visual interpolation only. No motor dynamics or real safety certification are implied.

## Phase 8 — Hardware bench

The isolated [bench service and firmware](../firmware/README.md) support signed sensor reports, model-gated jog requests and local manual buttons. The ESP32-S3 build and host tests do not establish physical operation. Wiring, real measurements, limits and powered movement remain unverified. No position estimation is implemented.
