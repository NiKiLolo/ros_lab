#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
import subprocess


class MissionControl(Node):
    def __init__(self):
        super().__init__('mission_control')

    def ask_mode(self):
        print("\n" + "=" * 50)
        print("ВЫБЕРИТЕ РЕЖИМ РАБОТЫ:")
        print("  1 — Ручное управление (с записью)")
        print("  2 — Автоматическое воспроизведение")
        print("  0 — Выход")
        print("=" * 50)

        while True:
            choice = input("Ваш выбор: ").strip()
            if choice == '1':
                return 'manual'
            elif choice == '2':
                return 'auto'
            elif choice == '0':
                return 'exit'
            print("Введите 1, 2 или 0.")

    def run_node(self, executable):
        self.get_logger().info(f'Запуск: {executable}')
        try:
            subprocess.run(
                [
                    'ros2', 'run', 'diff_robot', executable,
                    '--ros-args', '-p', 'use_sim_time:=true'
                ],
                check=False
            )
        except KeyboardInterrupt:
            pass


def main(args=None):
    rclpy.init(args=args)
    node = MissionControl()
    try:
        mode = node.ask_mode()
        if mode == 'manual':
            node.get_logger().info('Режим: РУЧНОЕ УПРАВЛЕНИЕ')
            node.run_node('manual_control')
        elif mode == 'auto':
            node.get_logger().info('Режим: АВТОМАТИЧЕСКОЕ ВОСПРОИЗВЕДЕНИЕ')
            node.run_node('auto_control')
        else:
            node.get_logger().info('Выход')
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
