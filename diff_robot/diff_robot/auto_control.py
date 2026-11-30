#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
import json
import os

RECORD_FILE = os.path.expanduser('~/ros2_ws/robot_commands.json')

PUBLISH_PERIOD = 0.05
CHECK_PERIOD = 0.01


class AutoControl(Node):
    def __init__(self):
        super().__init__('auto_control')
        self.publisher = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(Odometry, '/odom', self.odom_callback, 10)

        self.commands = []
        self.start_time = None
        self.current_index = 0
        self.current_cmd = Twist()
        self.last_publish_time = None
        self.odom_received = False
        self.finished = False        # <-- флаг завершения

        self.create_timer(CHECK_PERIOD, self.timer_callback)

        self.get_logger().info('=' * 50)
        self.get_logger().info('=== АВТОМАТИЧЕСКОЕ ВОСПРОИЗВЕДЕНИЕ ===')
        self.get_logger().info(f'Файл: {RECORD_FILE}')
        self.get_logger().info('=' * 50)

    def get_sim_time(self):
        return self.get_clock().now().nanoseconds / 1e9

    def odom_callback(self, msg):
        self.odom_received = True

    def load_file(self):
        if not os.path.exists(RECORD_FILE):
            self.get_logger().error(f'Файл не найден: {RECORD_FILE}')
            return False

        with open(RECORD_FILE, 'r') as f:
            data = json.load(f)

        self.commands = data['commands']
        self.get_logger().info(
            f'Загружено {len(self.commands)} записей, '
            f'длительность {data["total_time"]:.2f}с'
        )
        return True

    def timer_callback(self):
        if self.start_time is None or self.finished:
            return

        elapsed = self.get_sim_time() - self.start_time
        changed = False

        while (self.current_index < len(self.commands) and
               self.commands[self.current_index]['t'] <= elapsed):

            record = self.commands[self.current_index]
            if (record['linear_x'] != self.current_cmd.linear.x or
                    record['angular_z'] != self.current_cmd.angular.z):
                changed = True
            self.current_cmd.linear.x = record['linear_x']
            self.current_cmd.angular.z = record['angular_z']

            self.get_logger().info(
                f'[{elapsed:6.3f}s] #{record["n"]:4d} '
                f'[{record["event"]:7s}] '
                f'lin.x={record["linear_x"]:+.2f}  '
                f'ang.z={record["angular_z"]:+.2f}'
            )
            self.current_index += 1

        if (changed or self.last_publish_time is None or
                elapsed - self.last_publish_time >= PUBLISH_PERIOD):
            self.publisher.publish(self.current_cmd)
            self.last_publish_time = elapsed

        # Проверяем, все ли команды воспроизведены
        if self.current_index >= len(self.commands):
            last_t = self.commands[-1]['t'] if self.commands else 0.0
            if elapsed >= last_t + 0.5:   # ждём 0.5с после последней команды
                self.get_logger().info('Все команды воспроизведены. Завершение.')
                self.finished = True
                # Публикуем стоп
                stop = Twist()
                self.publisher.publish(stop)
                # Завершаем spin
                raise KeyboardInterrupt

    def run(self):
        if not self.load_file():
            return

        self.get_logger().info('Ожидание времени симуляции...')
        while rclpy.ok():
            rclpy.spin_once(self, timeout_sec=0.1)
            if self.get_sim_time() > 0.0:
                break

        self.get_logger().info('Ожидание /odom...')
        while rclpy.ok() and not self.odom_received:
            rclpy.spin_once(self, timeout_sec=0.1)

        self.start_time = self.get_sim_time()
        self.get_logger().info(
            f'>>> ТАЙМЕР СТАРТОВАЛ: {self.start_time:.3f}s <<<'
        )

        try:
            rclpy.spin(self)
        except KeyboardInterrupt:
            pass
        finally:
            stop = Twist()
            self.publisher.publish(stop)
            rclpy.spin_once(self, timeout_sec=0.1)
            self.get_logger().info('Воспроизведение завершено')


def main(args=None):
    rclpy.init(args=args)
    node = AutoControl()
    node.run()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
