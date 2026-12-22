# Data origins

Every log row, training table, and report figure names one origin from `shady.data_origin.DataOrigin`:

| Label | Meaning |
| --- | --- |
| `real` | A physical camera, the VEML7700, the BME280, the LD2410C, or the actuator produced the sample. |
| `simulated` | A simulator produced the sample (Gazebo, a kinematic model, a replay of a bag through a simulator). |
| `synthetic` | The sample was drawn, noised, copied, or augmented. It is not a sensor reading and not a physics-simulator output. |

Rules:

- Do not mix origins inside one metric without a column that identifies each row.
- Do not report a score computed on `synthetic` frames as performance on pedestrians.
- Empty directories are not datasets. A directory counts only after files are added and the origin is written beside them.
- Model artifacts may be published detector weights or locally trained forests. Keep their origins and schemas distinct.

The synthetic preferences table records origin and split in every row. SQLite events use simulated inputs or identify the replay origin and calibration in source.

Crosswalk artifacts use separate namespaces. data/synthetic/crosswalk/scenarios.csv stores group and split identifiers. data/simulated/crosswalk/cycle.jsonl contains kinematic observations from the sunny cycle. logs/crosswalk_history.sqlite records event source, feature JSON, model version, request, correction and simulated application. Replay source includes camera origin and calibration label. Weather remains simulated. The independent synthetic feedback demo uses a temporary database. No real pedestrian labels or personal feedback were used to compute the published results.
