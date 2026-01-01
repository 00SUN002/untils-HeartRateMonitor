from setuptools import setup, find_packages
import os

# 读取README文件
def read_readme():
    try:
        with open('README.md', 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return "蓝牙心率监测系统"

# 获取项目根目录
project_root = os.path.dirname(os.path.abspath(__file__))

setup(
    name="heart-rate-monitor",
    version="1.0.0",
    description="蓝牙心率监测系统 - 实时显示心率数据的桌面应用",
    long_description=read_readme(),
    long_description_content_type="text/markdown",
    author="",
    author_email="",
    url="",
    
    # 包发现配置
    packages=find_packages(),  # 自动发现所有包
    py_modules=["main"],  # 根目录下的单个Python模块
    include_package_data=True,
    
    # 安装时包含的额外文件
    package_data={
        "": ["*.json"],  # 包含所有json文件
    },
    
    # 安装依赖
    install_requires=[
        "bleak>=0.21.0",
        "Flask>=2.3.0",
        "Flask-CORS>=4.0.0",
        "PyQt5>=5.15.0",
        "PyQtWebEngine>=5.15.0",
        "requests>=2.31.0",
    ],
    
    # 平台特定依赖
    extras_require={
        "windows": ["pywin32>=305"],
        "full": [
            "bleak>=0.21.0",
            "Flask>=2.3.0",
            "Flask-CORS>=4.0.0",
            "PyQt5>=5.15.0",
            "PyQtWebEngine>=5.15.0",
            "requests>=2.31.0",
            "pywin32>=305; platform_system == 'Windows'"
        ]
    },
    
    # 创建命令行入口点
    entry_points={
        "console_scripts": [
            "heart-rate-monitor=main:main",  # 直接运行main.py
            "hr-monitor=main:main",          # 别名
        ],
        "gui_scripts": [
            "heart-rate-monitor-gui=main:main",  # GUI应用
        ]
    },
    
    # 项目分类信息
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Healthcare Industry",
        "Intended Audience :: End Users/Desktop",
        "Topic :: Scientific/Engineering :: Medical Science Apps.",
        "Topic :: Desktop Environment",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Operating System :: Microsoft :: Windows",
        "Operating System :: POSIX :: Linux",
        "Operating System :: MacOS",
    ],
    
    # Python版本要求
    python_requires=">=3.8",
    
    # 项目关键词
    keywords="heart-rate, ble, bluetooth, health, monitor, healthcare",
    
    # 项目许可证
    license="MIT",
    
    # 项目主页
    project_urls={
        "Bug Reports": "",
        "Source": "",
        "Documentation": "",
    },
)