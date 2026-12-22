"""Build the simulated sidewalk and its exact planar obstacle footprints."""

from pathlib import Path

import yaml
import os

ROOT = Path(__file__).resolve().parents[2]
SITE = yaml.safe_load(
    Path(
        os.getenv("SHADY_INTERSECTION", ROOT / "config/intersection.example.yaml")
    ).read_text()
)
# Robot starts along the route centerline. Survey x is parallel to site x.
rx, ry, rw, rh = SITE["route"]
X0, Y0 = rx + rw / 16, ry + rh / 2
LENGTH = rw * 5 / 6
sx, sy, sw, sh = SITE["scene"]
tx, ty = SITE["signal"]
BOXES = [
    (tx - X0, Y0 - ty, 0.20, 0.20),
    (0, 1.7, 0.4, 0.4),
    (sw / 3 - X0, Y0 + 0.2, sw * 0.65, 0.4),
    (sw * 0.8 - X0, Y0 + 0.2, sw * 0.35, 0.4),
    (sw / 3 - X0, Y0 - sh - 0.2, sw * 0.65, 0.4),
    (sw * 0.67 - X0, Y0 - sh - 0.2, 0.6, 0.4),
]


def paint(name, r, color):
    x, y, w, h = r
    return f"""<model name="{name}"><static>true</static><pose>{x + w / 2 - X0} {Y0 - y - h / 2} 0.002 0 0 0</pose>
    <link name="paint"><visual name="surface"><geometry><box><size>{w} {h} .003</size></box></geometry>
    <material><ambient>{color} 1</ambient><diffuse>{color} 1</diffuse></material></visual></link></model>"""


def markings():
    x, y, w, h = SITE["crosswalk"]
    return "".join(
        paint(k, SITE[k], c)
        for k, c in [
            ("road", ".2 .23 .25"),
            ("side_road", ".2 .23 .25"),
            ("waiting", ".72 .84 .74"),
            ("ramp", ".92 .71 .34"),
        ]
    ) + "".join(
        paint("stripe" + str(i), (x, y + h * i / 12, w, h / 24), "1 1 1").replace(
            " 0.002 ", " 0.006 "
        )
        for i in range(12)
    )


def shape(geometry, color):
    return f"""<collision name="collision"><geometry>{geometry}</geometry></collision>
    <visual name="visual"><geometry>{geometry}</geometry><material>
    <ambient>{color} 1</ambient><diffuse>{color} 1</diffuse></material></visual>"""


def block(i, x, y, length, width, height, z, color):
    box = shape(f"<box><size>{length} {width} {height}</size></box>", color)
    return f"""<model name="block{i}"><static>true</static><pose>{x} {y} {z} 0 0 0</pose>
    <link name="body">{box}</link></model>"""


def wheel(side, offset):
    body = shape(
        "<cylinder><radius>0.1</radius><length>0.04</length></cylinder>", ".1 .1 .1"
    )
    return f"""<link name="{side}"><pose>0 {offset} .1 -1.5707963 0 0</pose>
    <inertial><mass>.4</mass><inertia><ixx>.0011</ixx><iyy>.0011</iyy><izz>.002</izz></inertia></inertial>
    {body}</link><joint name="{side}_joint" type="revolute"><parent>base</parent>
    <child>{side}</child><axis><xyz expressed_in="__model__">0 1 0</xyz></axis></joint>"""


def world():
    blocks = "".join(
        block(i, *b, 3 if i == 0 else 1, 1.5 if i == 0 else 0.5, ".28 .46 .41")
        for i, b in enumerate(BOXES)
    )
    ground = block(
        "ground", sw / 2 - X0, Y0 - sh / 2, sw + 2, sh + 2, 0.1, -0.05, ".78 .78 .72"
    )
    chassis = shape("<box><size>.45 .32 .12</size></box>", ".9 .45 .1")
    return f"""<sdf version="1.9"><world name="sidewalk">
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
    <light type="directional" name="sun"><direction>0 0 -1</direction></light>
    {ground}{blocks}{markings()}
    <model name="rover"><link name="base"><pose>0 0 .16 0 0 0</pose>
    <inertial><mass>4</mass><inertia><ixx>.04</ixx><iyy>.08</iyy><izz>.11</izz></inertia></inertial>
    {chassis}
    <sensor name="laser" type="gpu_lidar"><pose>0 0 .14 0 0 0</pose>
    <topic>/scan</topic><gz_frame_id>laser</gz_frame_id><always_on>true</always_on><update_rate>12</update_rate>
    <lidar><scan><horizontal><samples>720</samples><resolution>1</resolution>
    <min_angle>-3.141593</min_angle><max_angle>3.141593</max_angle></horizontal></scan>
    <range><min>.12</min><max>16</max><resolution>.01</resolution></range>
    <noise><type>gaussian</type><mean>0</mean><stddev>.008</stddev></noise></lidar></sensor>
    </link>{wheel("left", 0.19)}{wheel("right", -0.19)}
    <link name="caster"><pose>-.18 0 .04 0 0 0</pose>
    <collision name="ball"><geometry><sphere><radius>.04</radius></sphere></geometry>
    <surface><friction><ode><mu>0</mu><mu2>0</mu2></ode></friction></surface></collision></link>
    <joint name="rear" type="ball"><parent>base</parent><child>caster</child></joint>
    <plugin filename="gz-sim-diff-drive-system" name="gz::sim::systems::DiffDrive">
    <left_joint>left_joint</left_joint><right_joint>right_joint</right_joint>
    <wheel_separation>.38</wheel_separation><wheel_radius>.1</wheel_radius>
    <topic>/cmd_vel</topic><odom_topic>/odom</odom_topic><tf_topic>/tf</tf_topic>
    <frame_id>odom</frame_id><child_frame_id>base_link</child_frame_id><odom_publish_frequency>50</odom_publish_frequency></plugin>
    <plugin filename="gz-sim-odometry-publisher-system" name="gz::sim::systems::OdometryPublisher">
    <odom_topic>/truth</odom_topic><odom_frame>world</odom_frame><robot_base_frame>truth_base</robot_base_frame>
    <tf_topic>/truth_tf</tf_topic><dimensions>2</dimensions></plugin></model></world></sdf>"""


if __name__ == "__main__":
    Path(__file__).with_name("sidewalk.sdf").write_text(world())
