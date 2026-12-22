# Energy-aware revision · change manifest

All paths are relative to the project root. No firmware, hardware bridge, forest weights, prior experiment figures or training data were changed.

## Modified files

| File | Change |
|---|---|
| Makefile | Reproduction and browser test commands |
| README.md | Local launch and new controller overview |
| src/shady/decision/controller.py | Temporal demand estimation, optimization, hysteresis, hold and timeout, independent gate, motion totals |
| src/shady/api/crosswalk.py | Per-session state, acceleration, API telemetry, configuration, overlays and test isolation |
| scripts/crosswalk_report.py | Explicit reactive policy for earlier single-cycle report |
| dashboard/crosswalk/App.tsx | Four views, API integration, controls and results |
| dashboard/crosswalk/Scene.tsx | Curb-facing SVG, waiting markers, canopy and optional overlays |
| dashboard/crosswalk/Chart.tsx | Navy and blue history charts |
| dashboard/crosswalk/style.css | Responsive engineering layout |
| dashboard/package.json | Playwright Core development dependency |
| dashboard/package-lock.json | Locked browser-test dependency |
| dashboard/README.md | View and control guide |
| docs/ARCHITECTURE.md | Updated controller diagram and data contracts |
| docs/PHASES.md | Current implementation and test commands |

## New implementation files

| File | Purpose |
|---|---|
| config/energy.example.yaml | Default timing, deadband, smoothing and movement costs |
| docs/ENERGY.md | Policy, model assumptions, metric definitions and limitations |
| scripts/energy_experiment.py | Deterministic three-controller benchmark |
| scripts/energy_diagrams.py | Controller and placement diagrams |
| scripts/check_energy_ui.sh | Isolated local test server |
| dashboard/check-dashboard.mjs | Chrome interactions, screenshots and responsive checks |
| tests/test_energy.py | Eleven new controller and integration regression cases |

## Generated files and runtime effects

- dashboard/crosswalk-dist/app.css, app.js and index.html were rebuilt. npm installed playwright-core under dashboard/node_modules. Python bytecode caches may be refreshed.
- logs/bench-test was rebuilt. logs/energy-run.log and logs/energy-tests.log record the reproduction run and tests.
- logs/crosswalk_history.sqlite received simulated samples from the first browser check. No existing rows were removed. Save-correction and subsequent responsive checks used an isolated temporary database.
- reports/energy/pre-energy-source.tar.gz stores an earlier source snapshot. reports/energy/prior.sha256 covers the preserved crosswalk results, models and datasets. reports/energy/reproduction.sha256 covers the new comparison, schedule and trace.
- reports/energy/README.md and reports/energy/FILES.md document results and changes. reports/SHADY-energy-report.zip bundles the report, protocol, figures, screenshots and metrics. The archive excludes databases, source backups and credentials.

### reports/energy/figures

- [architecture.png](figures/architecture.png)
- [comparison.png](figures/comparison.png)
- [placement.png](figures/placement.png)
- [traces.png](figures/traces.png)

### reports/energy/metrics

- [comparison.json](metrics/comparison.json)
- [schedule.json](metrics/schedule.json)
- [trace.csv.gz](metrics/trace.csv.gz)

### reports/energy/screenshots

- [1024-overview.png](screenshots/1024-overview.png)
- [390-analytics.png](screenshots/390-analytics.png)
- [390-controls.png](screenshots/390-controls.png)
- [390-overview.png](screenshots/390-overview.png)
- [390-perception.png](screenshots/390-perception.png)
- [768-overview.png](screenshots/768-overview.png)
- [analytics.png](screenshots/analytics.png)
- [controls.png](screenshots/controls.png)
- [overview.png](screenshots/overview.png)
- [perception.png](screenshots/perception.png)
- [safety.png](screenshots/safety.png)
