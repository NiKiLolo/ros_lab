import csv
import math
from array import array
from collections import deque
from pathlib import Path

import rclpy
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformException, TransformListener


def yaw(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y),
                      1 - 2 * (q.y ** 2 + q.z ** 2))


class SensorVisualizer(Node):
    def __init__(self):
        super().__init__('sensor_visualizer')
        self.grid = OccupancyGrid()
        self.grid.header.frame_id = 'odom'
        info = self.grid.info
        info.resolution = 0.05
        info.width = info.height = 240
        info.origin.position.x = info.origin.position.y = -6.0
        info.origin.orientation.w = 1.0
        self.grid.data = array('b', [-1]) * (info.width * info.height)

        self.tf = Buffer()
        self.listener = TransformListener(self.tf, self)
        self.pending = deque(maxlen=20)
        self.odom = None
        self.last_xy = None
        scan_qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
        map_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                             reliability=ReliabilityPolicy.RELIABLE)
        self.map_pub = self.create_publisher(OccupancyGrid, '/map', map_qos)
        self.create_subscription(LaserScan, '/scan', self.on_scan, scan_qos)
        self.create_subscription(Odometry, '/odom', self.on_odom, 10)
        self.create_timer(0.05, self.process_scans)
        self.create_timer(0.5, self.update)

        default = str(Path.home() / 'ros2_ws' / 'trajectory.csv')
        path = Path(self.declare_parameter('trajectory_file', default).value).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open('w', newline='')
        self.writer = csv.writer(self.file)
        self.writer.writerow(['time', 'x', 'y', 'yaw_rad', 'yaw_deg'])
        self.get_logger().info(f'Траектория: {path}')

    def on_scan(self, msg):
        self.pending.append(msg)

    def on_odom(self, msg):
        self.odom = msg

    def cell(self, x, y):
        info = self.grid.info
        col = math.floor((x - info.origin.position.x) / 0.05)
        row = math.floor((y - info.origin.position.y) / 0.05)
        if 0 <= col < info.width and 0 <= row < info.height:
            return row * info.width + col
        return None

    def process_scans(self):
        # TF и скан могут прийти в разном порядке.
        for _ in range(len(self.pending)):
            scan = self.pending.popleft()
            try:
                tf = self.tf.lookup_transform('odom', scan.header.frame_id,
                                              Time.from_msg(scan.header.stamp)).transform
            except TransformException:
                self.pending.append(scan)
                continue
            heading = yaw(tf.rotation)
            for i, distance in enumerate(scan.ranges):
                if not scan.range_min + 0.05 <= distance <= scan.range_max:
                    continue
                angle = heading + scan.angle_min + i * scan.angle_increment
                x = tf.translation.x + distance * math.cos(angle)
                y = tf.translation.y + distance * math.sin(angle)
                index = self.cell(x, y)
                if index is not None:
                    self.grid.data[index] = 100

    def record(self):
        if self.odom is None:
            return
        pose = self.odom.pose.pose
        xy = (pose.position.x, pose.position.y)
        if self.last_xy is not None and math.dist(xy, self.last_xy) <= 0.05:
            return
        heading = yaw(pose.orientation)
        t = Time.from_msg(self.odom.header.stamp).nanoseconds / 1e9
        self.writer.writerow([f'{t:.3f}', *(f'{v:.4f}' for v in xy),
                              f'{heading:.4f}', f'{math.degrees(heading):.2f}'])
        self.file.flush()
        self.last_xy = xy

    def update(self):
        if self.odom is None:
            return
        pos = self.odom.pose.pose.position
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                index = self.cell(pos.x + dx * 0.05, pos.y + dy * 0.05)
                if index is not None and self.grid.data[index] == -1:
                    self.grid.data[index] = 0
        self.grid.header.stamp = self.get_clock().now().to_msg()
        self.map_pub.publish(self.grid)
        self.record()

    def destroy_node(self):
        self.record()
        self.file.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = SensorVisualizer()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
