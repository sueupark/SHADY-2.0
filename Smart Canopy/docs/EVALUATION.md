# Evaluation protocol

## Waiting classifier

Use `scripts/evaluate_behavior.py` with seed 42. Forty simulated scenes are sampled at 4 Hz for 20 seconds each. Each scene contains zero to seven stationary waiters with scheduled departures and four passers moving at 0.22–1.8 m/s. Independent Gaussian noise of 0.055 m per axis perturbs observed positions. Truth is the actor schedule, including waiting from time zero. No detector or camera error model was fitted. The resulting 23,360 track observations are temporally correlated.

The default rule requires a projected point inside the waiting area and at least two seconds of slow movement. Net displacement over a one-second trailing window estimates speed. Speeds over 0.3 m/s break the dwell timer. The 0.2 m tolerance preserves a timer across small excursions into the adjoining sidewalk. Only points inside the waiting zone count. A gap over one second expires history. Missing identities remain unknown. Compare slow passers, pauses and short waits carefully. The reported F1 uses waiting as the positive class and all other states as negative. Count MAE is per frame. Elapsed wait MAE uses true waiter observations, assigning zero time to missed waits. The sensitivity grid uses the same scenes and is descriptive. No real-video result is inferred.

## Synthetic preferences

Use `src/shady/learning/crosswalk.py` with seed 2026. Two thousand groups each have five five-second snapshots. Positions and weather remain fixed within a group. Dwell includes a small independently sampled offset per snapshot. A group shuffle holds out 400 whole scenarios (2,000 rows). The 8,000 training rows never include test groups.

Rain occurs with probability 0.35, sampled uniformly from 0.1–25 mm/h. Dry scenes have up to 120,000 lx and rainy scenes up to 45,000 lx. Temperature ranges from −5 to 43 °C. Humidity ranges from 10 to 100% or 65 to 100% in rain. Roughly 20% of scenes are empty. Other scenes contain 1–16 clustered waiters clipped to the waiting area.

The ten predictors are lux, °C, relative humidity, simulated rainfall rate, waiting count, occupied-cell fraction, normalized lateral range, average normalized depth from the rear of the waiting zone, mean dwell and maximum dwell. The default 0.25 m grid contains 126 cells. Wind, safety status, exact individual coordinates, required projection and labels are excluded from predictors.

For each reachable foot point the generator computes the minimum geometric projection. It defines synthetic discomfort as the greater of capped rain/4 and normalized sunlight weighted by temperature and humidity. A scene needs deployment when at least one waiter is reachable and discomfort reaches 0.12. Otherwise the target is zero. When needed, the generator adds seven points to the 90th percentile of reachable projection, scales that by an urgency function of discomfort, crowd size and dwell, adds Gaussian noise with standard deviation two points and clips to 0–100. This constructed preference may intentionally leave some people uncovered. It has no observed human ground truth.

The forest uses 64 trees, depth at most 12 and seed 42. Baselines are the training mean and ordered rules. The rules request zero when empty, 100% at rain ≥1 mm/h, 90% at lux ≥65,000, 55% at lux ≥30,000 or any remaining rain, otherwise zero.

## Metrics and denominators

- Regression metrics compare request and assigned target across all test rows. MAE and RMSE are percentage points. R² is dimensionless.
- Coverage when needed counts covered waiter observations divided by all waiter observations on need-positive rows, including those outside the maximum footprint. Coverage uses instantaneous requests before rate limiting. Uncovered person-seconds multiply the missed count by five seconds per snapshot.
- Unnecessary deployment is the share of need-negative snapshots with a request above 5%. The definition depends on the synthetic preference assumptions.
- Mean change is the mean absolute difference between consecutive requests within each five-snapshot group. The fixed weather and positions make this a limited stability test.
- The separate sunny cycle uses rate-limited applied motion, 0.25 s simulation steps and only classified waiters. It starts at time zero while the interactive dashboard starts with a queue. Empty deployment time counts frames with no classified waiters and more than 5% deployed. Coverage of an empty frame is undefined. This cycle cannot replace the grouped evaluation.

## Feedback and reproducibility

The synthetic demo samples 100 demand-positive training rows with seed 42, adds ten percentage points to current predictions capped at 100 and gives each correction weight ten. It refits using the original training groups and compares both versions on identical untouched test groups. The demo candidate is saved separately. Live retraining uses explicit corrections only, records both scores and activates the latest candidate even if it regresses. The initial model remains available. Candidate promotion in a public system would need independent acceptance criteria. Reusing a test set for many model decisions can bias future comparisons. Human preference improvement would require independent unseen human labels.

No real detector accuracy, SLAM trajectory, real weather response, structural feasibility or hardware position has been measured in these experiments.
