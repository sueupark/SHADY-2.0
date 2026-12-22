"""Independent Gazebo truth listener and online map-frame trajectory recorder."""

from collections import deque
import json
from pathlib import Path

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import OccupancyGrid, Odometry, Path as Trajectory
from tf2_ros import Buffer, TransformException, TransformListener

from score import score
from world import LENGTH


class Run(Node):
    def __init__(self):
        super().__init__("sidewalk_evaluation")
        self.buffer = Buffer()
        self.listener = TransformListener(self.buffer, self)
        self.truth = deque(maxlen=100)
        self.create_subscription(Odometry, "/truth", self.truth.append, 100)
        self.create_subscription(OccupancyGrid, "/map", self.map_update, 5)
        self.motor = self.create_publisher(Twist, "/cmd_vel", 5)
        self.path = self.create_publisher(Trajectory, "/trajectory", 5)
        self.trajectory = Trajectory()
        self.trajectory.header.frame_id = "map"
        self.rows = []
        self.start = self.grid = self.last = None
        self.done = False
        self.create_timer(0.1, self.tick)

    def map_update(self, msg):
        self.grid = msg

    def tick(self):
        now = self.get_clock().now().nanoseconds / 1e9
        if self.grid is None or len(self.truth) < 16:
            return
        msg = self.truth[-16]
        stamp = Time.from_msg(msg.header.stamp)
        if stamp.nanoseconds != self.last:
            try:
                tf = self.buffer.lookup_transform("map", "base_link", stamp)
            except TransformException:
                tf = None
            if tf:
                self.last = stamp.nanoseconds
                pose = PoseStamped()
                pose.header = tf.header
                p = tf.transform.translation
                pose.pose.position.x, pose.pose.position.y = p.x, p.y
                pose.pose.orientation = tf.transform.rotation
                self.trajectory.header.stamp = msg.header.stamp
                self.trajectory.poses.append(pose)
                self.path.publish(self.trajectory)
                gt = msg.pose.pose.position
                self.rows.append([self.last / 1e9, gt.x, gt.y, p.x, p.y])
                if self.start is None:
                    self.start = now
        if self.start is None:
            return
        elapsed = now - self.start
        cmd = Twist()
        cmd.linear.x = (
            0.4
            if elapsed < LENGTH / 0.4
            else (-0.4 if LENGTH / 0.4 + 2 <= elapsed < 2 * LENGTH / 0.4 + 2 else 0.0)
        )
        self.motor.publish(cmd)
        if elapsed > 2 * LENGTH / 0.4 + 6:
            self.done = True

    def save(self):
        out = Path("output")
        out.mkdir(exist_ok=True)
        m = self.grid.info
        grid = np.array(self.grid.data).reshape(m.height, m.width)
        origin = [m.origin.position.x, m.origin.position.y]
        np.savez(
            out / "map.npz", occupancy=grid, origin=origin, resolution=m.resolution
        )
        pixels = np.where(grid < 0, 205, np.where(grid >= 65, 0, 254)).astype("uint8")
        (out / "map.pgm").write_bytes(
            f"P5\n{m.width} {m.height}\n255\n".encode() + pixels[::-1].tobytes()
        )
        track = np.array(self.rows)
        np.savetxt(
            out / "trajectory.csv",
            track,
            delimiter=",",
            header="seconds,truth_x,truth_y,map_x,map_y",
        )
        result = score(track, grid, m.resolution, origin)
        (out / "metrics.json").write_text(json.dumps(result, indent=2))
        print(result)


if __name__ == "__main__":
    rclpy.init()
    run = Run()
    try:
        while rclpy.ok() and not run.done:
            rclpy.spin_once(run)
        if run.done:
            run.save()
    finally:
        if rclpy.ok():
            run.motor.publish(Twist())
            run.destroy_node()
            rclpy.shutdown()
