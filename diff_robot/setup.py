import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'diff_robot'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'urdf'), glob('urdf/*.urdf')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml') + glob('config/*.rviz')),
        (os.path.join('share', package_name, 'worlds'), glob('worlds/*.sdf')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='student',
    maintainer_email='student@example.com',
    description='Лабораторные работы №1–3, вариант 6',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'mission_control = diff_robot.mission_control:main',
            'manual_control = diff_robot.manual_control:main',
            'auto_control = diff_robot.auto_control:main',
            'sensor_visualizer = diff_robot.sensor_visualizer:main',
        ],
    },
)
