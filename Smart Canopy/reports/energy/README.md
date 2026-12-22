# SHADY 2.0 · Energy-aware control comparison

**Result.** In 120 simulated signal cycles the adaptive controller made 19 movement starts compared with 2,715 for the reactive model. This reduction came with longer standby deployment and lower total covered waiter-time. Fixed full extension produced the highest geometric coverage and fewest starts. It also remained deployed longest when the experiment classified shelter as unnecessary.

![Simulated strategy comparison](figures/comparison.png)

| Strategy | Covered waiter-time | Mean occupied-frame coverage | Starts | Edge travel | Unnecessary time | Estimated drive energy |
|---|---:|---:|---:|---:|---:|---:|
| Fixed | 96.56% | 96.79% | 8 | 16.00 m | 55.18 min | 0.388 Wh |
| Reactive | 88.05% | 77.42% | 2,715 | 264.78 m | 2.17 min | 8.567 Wh |
| Adaptive | 86.16% | 88.40% | 19 | 13.60 m | 48.34 min | 0.340 Wh |

Each policy was evaluated against 21,850.5 classified waiting person-seconds. Mean frame coverage gives the same weight to a single waiter and a crowd. Total covered waiter-time weights larger queues more heavily. The two measures therefore rank adaptive and reactive control differently. The five-minute hold can preserve a smaller opening as additional people arrive.

**Energy is an estimate.** The proxy assumes 60 W moving, 3 J per start and no holding power. A reactive adjustment can be tiny and still count as a new start. No hardware energy, wear, rain protection or physical position was measured. See the [experimental protocol](../../docs/ENERGY.md) before interpreting results.

## Multi-cycle behavior

![Time traces](figures/traces.png)

| Scenario | Fixed starts | Reactive starts | Adaptive starts |
|---|---:|---:|---:|
| Sunny | 1 | 843 | 5 |
| Rain | 1 | 613 | 2 |
| Intermittent | 1 | 506 | 4 |
| Wind gusts | 5 | 753 | 8 |

The rain and intermittent scenarios each include a 13-cycle gap without arrivals. Persistent rain retains the deployed canopy. In the dry gap the canopy retracts after inactivity. The wind trial demonstrates independent overrides. Each run uses the same initial forest without synthetic correction refits.

## Report assets

- [Controller architecture](figures/architecture.png) · [Proposed site and survey](figures/placement.png)
- [Overview](screenshots/overview.png) · [Perception and overlays](screenshots/perception.png) · [Intelligence and analytics](screenshots/analytics.png) · [System controls](screenshots/controls.png) · [Fault override](screenshots/safety.png)
- [Mobile overview](screenshots/390-overview.png) · [Mobile perception](screenshots/390-perception.png) · [Mobile analytics](screenshots/390-analytics.png) · [Mobile controls](screenshots/390-controls.png) · [Tablet](screenshots/768-overview.png) · [Small desktop](screenshots/1024-overview.png)
- [Full metrics](metrics/comparison.json) · [Simulation schedule](metrics/schedule.json) · [Compressed per-step CSV](metrics/trace.csv.gz) · [Change manifest](FILES.md)

The screenshots come from a temporary browser test session. History and feedback from that isolated run are not experimental human observations. The earlier research results remain in reports/crosswalk. The placement figure is a reference diagram, with no executed SLAM claim.
