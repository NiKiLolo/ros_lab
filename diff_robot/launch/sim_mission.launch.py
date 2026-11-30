#!/usr/bin/env python3
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument, ExecuteProcess, TimerAction, OpaqueFunction
from launch.substitutions import LaunchConfiguration
import os
import subprocess
from ament_index_python.packages import get_package_share_directory


def spawn_robot(context, *args, **kwargs):
    pkg_dir = get_package_share_directory('diff_robot')
    urdf_file = os.path.join(pkg_dir, 'urdf', 'robot.urdf')

    result = subprocess.run(
        ['gz', 'sdf', '-p', urdf_file],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"ОШИБКА конвертации URDF→SDF: {result.stderr}")
        return []
    sdf_string = result.stdout

    return [Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-string', sdf_string,
            '-name', 'diff_robot',
            '-x', '8.0',
            '-y', '-7.6',
            '-z', '0.15',
            '-Y', '3.14159',
            '-allow_renaming', 'false'
        ],
        output='screen'
    )]


def generate_launch_description():
    pkg_dir = get_package_share_directory('diff_robot')
    bridge_config = os.path.join(pkg_dir, 'config', 'bridge_config.yaml')
    urdf_file = os.path.join(pkg_dir, 'urdf', 'robot.urdf')
    world_file = os.path.join(pkg_dir, 'worlds', 'obstacles.sdf')

    with open(urdf_file, 'r') as infp:
        robot_desc = infp.read()

    return LaunchDescription([
        DeclareLaunchArgument('trajectory_file',
                              default_value=os.path.expanduser('~/ros2_ws/trajectory.csv')),
        ExecuteProcess(
            cmd=[
                'gz', 'sim', '-r',
                '--render-engine', 'ogre',
                '--physics-engine', 'gz-physics-dartsim-plugin',
                world_file
            ],
            output='screen'
        ),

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

        TimerAction(
            period=10.0,
            actions=[OpaqueFunction(function=spawn_robot)]
        ),

        TimerAction(
            period=20.0,
            actions=[
                ExecuteProcess(
                    cmd=['gz', 'model', '-m', 'diff_robot', '-l'],
                    output='screen'
                )
            ]
        ),

        Node(
            package='diff_robot',
            executable='sensor_visualizer',
            parameters=[{'use_sim_time': True,
                         'trajectory_file': LaunchConfiguration('trajectory_file')}],
            output='screen'
        ),
        TimerAction(
            period=30.0,
            actions=[
                Node(
                    package='rviz2',
                    executable='rviz2',
                    name='rviz2',
                    parameters=[{'use_sim_time': True}],
                    arguments=['-d', os.path.join(pkg_dir, 'config', 'default.rviz')],
                    output='screen'
                )
            ]
        ),
    ])
