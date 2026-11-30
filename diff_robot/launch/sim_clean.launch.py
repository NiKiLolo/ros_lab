#!/usr/bin/env python3
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import ExecuteProcess, TimerAction
import os
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    pkg_dir = get_package_share_directory('diff_robot')
    bridge_config = os.path.join(pkg_dir, 'config', 'bridge_config.yaml')
    urdf_file = os.path.join(pkg_dir, 'urdf', 'robot.urdf')
    world_file = os.path.join(pkg_dir, 'worlds', 'variant6.sdf')

    # Читаем URDF
    with open(urdf_file, 'r') as infp:
        robot_desc = infp.read()

    return LaunchDescription([
        # 1. Запуск Gazebo Sim с явным указанием физического движка DART
        ExecuteProcess(
            cmd=[
                'gz', 'sim', '-r',
                '--render-engine', 'ogre',
                '--physics-engine', 'gz-physics-dartsim-plugin',
                world_file
            ],
            output='screen'
        ),

        # 2. ROS <-> Gazebo Bridge
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            name='parameter_bridge',
            parameters=[{
                'config_file': bridge_config,
                'use_sim_time': True
            }],
            output='screen'
        ),

        # 3. Robot State Publisher (публикует TF)
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{
                'robot_description': robot_desc,
                'publish_frequency': 50.0,
                'use_sim_time': True
            }],
            output='screen'
        ),

        # 4. Спавн робота в Gazebo (с задержкой, чтобы Gazebo успел запуститься)
        TimerAction(
            period=5.0,
            actions=[
                Node(
                    package='ros_gz_sim',
                    executable='create',
                    arguments=[
                        '-file', urdf_file,
                        '-name', 'diff_robot',
                        '-x', '0.0',
                        '-y', '0.0',
                        '-z', '0.15',
                        '-allow_renaming', 'false'
                    ],
                    output='screen'
                )
            ]
        ),
    ])
