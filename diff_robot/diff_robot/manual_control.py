#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
import sys
import termios
import tty
import select
import json
import os

RECORD_FILE = os.path.expanduser('~/ros2_ws/robot_commands.json')


class ManualControl(Node):
    def __init__(self):
        super().__init__('manual_control')
        self.publisher = self.create_publisher(Twist, '/cmd_vel', 10)

        # Текущая команда
        self.current_cmd = Twist()
        self.current_cmd.linear.x = 0.0
        self.current_cmd.angular.z = 0.0

        # Запись
        self.commands = []
        self.start_time = None      # стартует при первой команде
        self.started = False        # флаг: таймер уже идёт
        self.cmd_index = 0          # номер команды

        # Таймер 20 Гц (50 мс)
        self.create_timer(0.05, self.timer_callback)

        self.get_logger().info('=' * 50)
        self.get_logger().info('=== РУЧНОЕ УПРАВЛЕНИЕ С ЗАПИСЬЮ ===')
        self.get_logger().info('u/j — вперёд/назад')
        self.get_logger().info('h/k — поворот влево/вправо')
        self.get_logger().info('пробел — стоп')
        self.get_logger().info('y — выход с сохранением')
        self.get_logger().info('Таймер стартует с ПЕРВОЙ команды.')
        self.get_logger().info(f'Файл: {RECORD_FILE}')
        self.get_logger().info('=' * 50)

    def get_key(self):
        """Неблокирующее чтение клавиши."""
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            if select.select([sys.stdin], [], [], 0.01)[0]:
                ch = sys.stdin.read(1)
                return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        return None

    def get_sim_time(self):
        """Время симуляции в секундах."""
        return self.get_clock().now().nanoseconds / 1e9

    def handle_key(self, key):
        """Обработка клавиши. Возвращает True, если команда изменилась."""
        if key == 'u':
            self.current_cmd.linear.x = 0.5
            self.current_cmd.angular.z = 0.0
        elif key == 'j':
            self.current_cmd.linear.x = -0.5
            self.current_cmd.angular.z = 0.0
        elif key == 'h':
            self.current_cmd.linear.x = 0.0
            self.current_cmd.angular.z = 1.0
        elif key == 'k':
            self.current_cmd.linear.x = 0.0
            self.current_cmd.angular.z = -1.0
        elif key == ' ':
            self.current_cmd.linear.x = 0.0
            self.current_cmd.angular.z = 0.0
        elif key == 'y':
            return 'quit'
        else:
            return None
        return True

    def record_current_command(self, event_type='confirm'):
        """Записать текущую команду в файл и вывести в терминал.
        event_type: 'new' — новая команда с клавиатуры,
                    'confirm' — подтверждение по таймеру.
        """
        if not self.started:
            return

        t = self.get_sim_time() - self.start_time
        record = {
            'n': self.cmd_index,
            't': round(t, 3),
            'event': event_type,
            'linear_x': round(self.current_cmd.linear.x, 3),
            'angular_z': round(self.current_cmd.angular.z, 3)
        }
        self.commands.append(record)

        self.get_logger().info(
            f'[{t:6.3f}s] #{self.cmd_index:4d} [{event_type:7s}] '
            f'lin.x={self.current_cmd.linear.x:+.2f}  '
            f'ang.z={self.current_cmd.angular.z:+.2f}'
        )
        self.cmd_index += 1

    def timer_callback(self):
        """Таймер 20 Гц: публикует команду и записывает её подтверждение."""
        # Публикуем всегда
        self.publisher.publish(self.current_cmd)

        # Записываем только если таймер уже стартовал
        if self.started:
            self.record_current_command(event_type='confirm')

    def save_to_file(self):
        """Сохранить запись в JSON."""
        if not self.commands:
            self.get_logger().info('Команд не записано — файл не создан')
            return

        total_time = self.get_sim_time() - self.start_time
        data = {
            'total_time': round(total_time, 3),
            'total_commands': len(self.commands),
            'commands': self.commands
        }
        with open(RECORD_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        self.get_logger().info(
            f'Сохранено {len(self.commands)} записей в {RECORD_FILE} '
            f'(длительность {total_time:.2f}с)'
        )

    def run(self):
        """Основной цикл."""
        self.get_logger().info('Ожидание времени симуляции...')
        while rclpy.ok():
            rclpy.spin_once(self, timeout_sec=0.1)
            if self.get_sim_time() > 0.0:
                break
        self.get_logger().info(
            f'Время симуляции получено: {self.get_sim_time():.3f}s. '
            f'Ожидание первой команды...'
        )

        try:
            while rclpy.ok():
                rclpy.spin_once(self, timeout_sec=0)

                key = self.get_key()
                if key is not None:
                    result = self.handle_key(key)
                    if result == 'quit':
                        self.get_logger().info('Выход...')
                        break
                    elif result is True:
                        if not self.started:
                            # Стартуем таймер с первой команды
                            self.start_time = self.get_sim_time()
                            self.started = True
                            self.get_logger().info(
                                f'>>> ТАЙМЕР СТАРТОВАЛ: {self.start_time:.3f}s <<<'
                            )
                        # Записываем новую команду
                        self.record_current_command(event_type='new')
                        self.publisher.publish(self.current_cmd)
        except KeyboardInterrupt:
            pass
        finally:
            stop = Twist()
            self.publisher.publish(stop)
            rclpy.spin_once(self, timeout_sec=0.1)
            self.save_to_file()


def main(args=None):
    rclpy.init(args=args)
    node = ManualControl()
    node.run()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
