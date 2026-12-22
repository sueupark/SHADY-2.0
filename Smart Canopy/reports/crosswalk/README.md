# SHADY 2.0 · Crosswalk shelter report assets

**Research question.** Can a controller learn preferred canopy deployment for people waiting at a crossing while limiting unnecessary deployment?

**Finding.** The Random Forest tracked the synthetic preference function more closely than either baseline. The rule controller protected a greater share of waiting foot points in demand-positive cases and activated less often when unnecessary. Improving the regression score did not guarantee better operational outcomes.

![Sunny waiting phase](screenshots/sunny.png)

## Waiting recognition

| Simulated measure | Result |
|---|---:|
| Precision | 0.973 |
| Recall | 0.767 |
| F1 | 0.858 |
| Waiting count MAE | 0.454 people per frame |
| Elapsed wait MAE | 0.703 s |

The two-second dwell rule delays recognition. The simulated test had 4,370 true positives, 122 false positives and 1,330 missed waiting observations. It used known IDs and noisy positions. It cannot establish real camera accuracy.

![Behavior evaluation](figures/behavior.png)

## Deployment preference and shelter coverage

| Controller | MAE (pp) | RMSE (pp) | R² | Covered when needed | Unnecessary deployment | Mean deployment |
|---|---:|---:|---:|---:|---:|---:|
| Training mean | 33.64 | 36.88 | −0.004 | 26.23% | 100.00% | 43.61% |
| Rules | 18.11 | 30.16 | 0.328 | 51.31% | 8.44% | 53.99% |
| Forest | 8.85 | 14.30 | 0.849 | 48.55% | 14.03% | 41.87% |

These results cover 400 held-out synthetic scenarios. Forest error was 10.65 points during rain and 8.03 in dry conditions. The rules produced 25,475 uncovered person-seconds and the forest produced 26,920 on demand-positive snapshots. Spatial summaries cannot fully describe which individual positions are reachable. Future experiments could test an explicit penalty for uncovered time and unnecessary deployment with a new validation split.

![Prediction, residuals, importance and operational comparison](figures/model.png)

## Human-on-the-Loop experiment

| Synthetic comparison | MAE (pp) | RMSE (pp) | R² |
|---|---:|---:|---:|
| Before | 8.847 | 14.301 | 0.849 |
| After | 8.542 | 14.146 | 0.852 |

The refit used 100 synthetic corrections with a positive ten-point shift capped at 100. This one improvement on fixed synthetic test data does not establish actual user preference improvement. The dashboard starts with the original crosswalk forest.

![Feedback metrics](figures/feedback.png)

## Dynamic case study

In one 38-second simulated sunny cycle with 12 arrivals, the controller covered 125 of 128 classified waiting person-seconds. Three classified person-seconds remained uncovered. Deployment exceeded 5% for two seconds without classified waiters. The first classified waiter appeared at 5.0 s and deployment exceeded 5% at 6.75 s. Tracking missed or delayed waits are absent from this denominator. This favorable single example is not the full synthetic holdout result.

![Signal cycle](figures/cycle.png)

## Diagrams and captures

- [Information flow](diagrams/architecture.png) · [Behavior paths](diagrams/behavior.png) · [Site layout and proposed survey](diagrams/site.png) · [Learning, mapping and safety](diagrams/experiments.png)
- [Sunny](screenshots/sunny.png) · [Rain](screenshots/rain.png) · [Rush hour](screenshots/rush.png) · [Crossing](screenshots/crossing.png) · [Passing only](screenshots/passing.png) · [Empty](screenshots/empty.png)
- [Wind lock](screenshots/wind.png) · [Manual override](screenshots/manual.png) · [History and evaluation](screenshots/evaluation.png) · [Narrow screen](screenshots/mobile.png)
- [Waiting metrics](metrics/behavior.json) · [Model comparison](metrics/model.json) · [Feedback metrics](metrics/feedback.json) · [Cycle metrics](metrics/cycle.json)
- [Experimental protocol](../../docs/EVALUATION.md) · [Synthetic data](../../data/synthetic/crosswalk/scenarios.csv) · [Simulated trajectories](../../data/simulated/crosswalk/cycle.jsonl)

Screenshots come from the rendered local app. The site figure represents design geometry. ROS 2, Gazebo and RTAB-Map have not produced a measured map or trajectory on this machine. The simulated geometric footprint does not establish actual shade, rainfall interception, accessibility, wind tolerance or physical positioning.
