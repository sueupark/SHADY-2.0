# Project data

Keep each dataset in the folder that matches its source. Record the source in a column or an accompanying note so results can be traced back to the original inputs.

| Folder | Contents |
| --- | --- |
| `real/` | Camera recordings and sensor logs from the prototype |
| `simulated/` | Pedestrian tracks and signal cycles from the simulator |
| `synthetic/` | Generated scenarios for training and evaluating the model |

The synthetic crosswalk scenarios use a group-based train/test split. See the [evaluation methods](../docs/EVALUATION.md) for details.

## Process a recorded crossing

From the project root, replace the example path with your video file.

```sh
.venv/bin/python scripts/detect.py --crosswalk --source /path/to/clip.mp4 --origin real --output-dir logs/crossing --no-display
```

The output folder contains the tracks for [dashboard replay](../dashboard/README.md), along with waiting events, a grid and a density map. The [example calibration](../config/crosswalk_plane.example.yaml) uses assumed points. Supply measured points with `--ground-plane` before interpreting distances in meters.
