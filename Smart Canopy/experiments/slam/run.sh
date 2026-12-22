#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")"
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=47 GZ_PARTITION=shady_sidewalk
python3 world.py
mkdir -p output
if [[ -e output/slam.db ]]; then echo 'Archive output/ before starting another run.'; exit 1; fi
trap 'kill $(jobs -pr) 2>/dev/null || true' EXIT
gz sim -r sidewalk.sdf &
ros2 run ros_gz_bridge parameter_bridge \
 '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock' '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan' \
 '/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V' '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry' \
 '/truth@nav_msgs/msg/Odometry[gz.msgs.Odometry' '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist' &
ros2 run tf2_ros static_transform_publisher --z 0.30 --frame-id base_link --child-frame-id laser &
ros2 run rtabmap_slam rtabmap --ros-args -r scan:=/scan -r map:=/map \
 -p use_sim_time:=true -p database_path:="$PWD/output/slam.db" \
 -p frame_id:=base_link -p odom_frame_id:=odom -p subscribe_scan:=true \
 -p subscribe_rgb:=false -p subscribe_depth:=false -p qos_scan:=2 \
 -p 'Reg/Strategy:="1"' -p 'Reg/Force3DoF:="true"' -p 'Grid/Sensor:="0"' \
 -p 'Grid/RangeMax:="16"' -p 'Grid/CellSize:="0.05"' -p 'Grid/RayTracing:="true"' \
 -p 'RGBD/ProximityBySpace:="true"' -p 'RGBD/LinearUpdate:="0.1"' \
 -p 'Mem/STMSize:="10"' -p 'Rtabmap/DetectionRate:="3"' &
rviz2 -d sidewalk.rviz --ros-args -p use_sim_time:=true &
timeout 300 python3 drive.py --ros-args -p use_sim_time:=true
read -rp 'Saved output. Press Enter to close the simulation. '
