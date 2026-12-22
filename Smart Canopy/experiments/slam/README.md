# Crosswalk intersection SLAM experiment

This independent experiment targets Ubuntu 24.04 with ROS 2 Jazzy, Gazebo Harmonic, RTAB-Map, RViz and a graphics session supporting Ogre2. It has not been executed on the development Mac. The [reference drawing](../../reports/crosswalk/diagrams/site.png) comes directly from world.py. It represents designed geometry only.

## Run on a Linux workstation

After configuring the ROS apt repository and installing Jazzy, run these commands from the project root with the system Python environment.

```sh
sudo apt install ros-jazzy-desktop ros-jazzy-ros-gz ros-jazzy-rtabmap-ros python3-numpy python3-yaml
bash experiments/slam/run.sh
```

The script regenerates sidewalk.sdf, starts Gazebo, bridges the clock, lidar, transforms, wheel odometry, command velocity and independent truth, and starts the SLAM node and RViz. The differential-drive rover carries a noisy 360° lidar and uses wheel odometry for odom → base_link. RTAB-Map uses 2D scan matching and spatial proximity constraints. Only the evaluator reads /truth. The rover waits for a map and synchronized poses, drives forward for 25 simulated seconds at 0.4 m/s, pauses, reverses and stops. RViz should show /map, TF frames and the orange /trajectory path. Inspect before pressing Enter. Archive output/ between runs. The driver times out after five wall-clock minutes.

If the rover does not move, check /clock, /scan, /truth, /map and TF from map to base_link in a second shell with ROS_DOMAIN_ID=47 and the Jazzy environment sourced. Check GPU rendering if /scan is missing. The static laser frame is 0.30 m above the ground.

## Interpret the outputs

- output/slam.db holds the RTAB-Map database. map.npz holds the raw grid, origin and resolution. map.pgm is a thresholded preview.
- trajectory.csv pairs simulator time and planar ground truth with online map → base_link poses queried at the same time. Both frames assume the initial world origin and heading. Missing transforms are skipped. This measures online error before retrospective pose-graph corrections.
- metrics.json reports planar RMSE and 95th percentile error, mean distance of occupied cells to the nearest true obstacle surface, fraction within 10 cm, and known fraction of the grid. Occupancy threshold is 65. The surface metric is one-sided and can miss omitted obstacles. Known fraction depends on grid extent. Inspect the map alongside scores. Short or empty runs are rejected.

## Connection to SHADY

A surveyed transform could register the static map to the canopy frame. Reproject camera foot points into that frame, mask walls and fixtures, and measure occupancy only over reachable sidewalk cells. Repeated visits could then refer to the same coverage zones. Keep moving people in a separate time-varying layer. Mapping uncertainty and stale observations must remain distinct from the independent sweep sensor. This experiment supplies no actuator commands.

Implementation references include the [Gazebo ROS bridge](https://gazebosim.org/docs/harmonic/ros2_integration/), [Gazebo odometry publisher](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1OdometryPublisher.html) and [RTAB-Map ROS launch configuration](https://github.com/introlab/rtabmap_ros/blob/ros2/rtabmap_launch/launch/rtabmap.launch.py).


### Placement study

The default world uses the shared intersection layout. The rover begins on the centerline of the accessible route and follows an out-and-back path. Its survey frame is translated by X0 and Y0 with opposite Y direction relative to the screen. For nondefault route lengths the drive duration scales with the route width. Road, crosswalk stripes, ramp and waiting area are flat visual surfaces. Laser-visible geometry includes a signal post, a fixture and boundary walls. Paint cannot be recovered from range scans alone. Compare mapped obstacles with the registered candidate footprint and route before considering a site visit. The canopy is a proposed overlay, not a surveyed obstacle. The first straight corridor reference remains under reports/figures.
