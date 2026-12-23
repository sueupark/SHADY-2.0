# SHADY 2.0 — Smart Crosswalk Shelter

SHADY 2.0 explores how a retractable canopy can shelter people waiting at a crosswalk while reducing unnecessary movement. The simulation tracks pedestrians, distinguishes people waiting from those passing through, and estimates how far the canopy should extend in sun or rain.

A Random Forest predicts the preferred extension. The controller combines that prediction with recent demand and checks for obstacles before moving the simulated canopy. The [ESP32-S3 prototype](firmware/README.md) runs separately. The dashboard cannot move the physical actuator.

![Dashboard showing the simulated crosswalk and canopy](reports/energy-coverage/screenshots/overview.png)

## Run the dashboard

From the project root, follow the [setup instructions](requirements/README.md) once. Then run the following command.

```sh
make serve
```

Open the [dashboard](http://127.0.0.1:8767/) and select **Sunny**, then **Reset**. Switch to **Rain** as people gather and watch the blue canopy edge. Select **Empty** to stop new arrivals and see how the controller responds when the queue clears.

## Reproduce the results

| Command | What it does |
| --- | --- |
| `make crosswalk-results` | Regenerates the initial model, feedback experiment, evaluation metrics and plots. |
| `make energy-results` | Compares coverage, movement and estimated energy use across control strategies. |
| `make crosswalk-test` | Runs the Python and bench tests and builds the dashboard. |

Energy estimates come from simulated movement. They do not measure the prototype’s power consumption.

See the [dashboard guide](dashboard/README.md), [data sources](data/README.md), [models](models/README.md), [evaluation methods](docs/EVALUATION.md) and [energy calculations](docs/ENERGY.md).
