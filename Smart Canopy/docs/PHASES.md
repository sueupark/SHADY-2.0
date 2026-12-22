# Crosswalk development phases

1. **Setup.** Shared rectangular zones use site meters. The original baseline is preserved. See [legacy methodology](LEGACY_PHASES.md).
2. **Vision.** The YOLO person detector and ByteTrack pipeline retain identity, timestamps and projected feet. The time-based classifier adds approach, candidate, waiting, passing, crossing and unknown states. Leaving the scene removes the observation. Speed, dwell and track gaps use elapsed time. Use fully labeled clips or mark confirmed empty frames with a frame index and four blank coordinates. The box scorer excludes prediction-only unlabeled frames and lists their indices.
3. **Perception.** A waiting-only grid measures occupied cells and tracks uncovered IDs. The simulated canopy extends forward from the rear edge. Overlap checks protect the ramp, crossing, roadway and through-route rectangles. A reference diagram supports placement discussion.
4. **Mapping.** A separate ROS 2/Gazebo/RTAB-Map experiment uses the intersection layout. The generated world and scorer are tested locally. Actual mapping, pose errors and RViz captures remain pending.
5. **ML.** A Random Forest predicts preferred projection. Compare regression error, unnecessary deployment and geometric coverage with mean and rule baselines on grouped synthetic holdout scenarios. Weather includes simulated rain. Wind and mechanical interlocks remain external.
6. **Human-on-the-Loop.** Manual changes apply to simulation only. Explicit corrections train a candidate on the original training groups and saved overrides. Evaluation retains the same test groups. Save results even when performance regresses.
7. **Dashboard.** A React/TypeScript client requests predictions and observations from FastAPI. The server uses isolated per-session clocks, motion state and tracking history. See [controls](../dashboard/README.md).
8. **Hardware.** Preserve the independent ESP32-S3 experiment. No GPIO assignment, motion commissioning, firmware upload, measured positioning or public deployment occurred.

After changes run `make test` and `make crosswalk-test` for regression, bench and frontend checks. Reproduce experiments with `make crosswalk-results`. Use the data and model artifacts from the same experiment.


### Energy-aware revision

The Phase 5 Random Forest still estimates preference. The decision module now smooths this input, retains recent queue evidence and evaluates the cost of virtual travel. Phase 6 stores the original target and simulated result alongside user corrections. Phase 7 exposes four views and optional spatial overlays. The Phase 8 bench remains independent and disabled by default. The previous single-cycle experiment explicitly uses the reactive controller.

Run `make energy-results` to compare strategies and regenerate energy diagrams. Run `make crosswalk-test` and `make energy-ui-test` to verify Python, native interlocks, the TypeScript client and browser behavior. Keep the two result directories separate.
