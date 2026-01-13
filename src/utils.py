# [file name]: utils.py
#!/usr/bin/env python3
"""
工具函数模块
"""

import os
import sys
import json
from typing import Tuple, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.logger import init_logging, get_logger

# 初始化日志系统
init_logging()
logger = get_logger("ConfigLoader")


def load_config(config_path: str = "config.json") -> Tuple[int, int, int, int, float, int]:
    """
    加载配置文件
    
    Args:
        config_path: 配置文件路径
    
    Returns:
        Tuple[x, y, width, height, zoom, port]
    """
    # 确定配置文件的绝对路径
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    config_file = os.path.join(base_path, config_path)
    
    # 默认配置
    default_config = {
        "x": 100,
        "y": 100,
        "width": 200,
        "height": 80,
        "zoom": 1.0,
        "port": 3000
    }
    
    try:
        with open(config_file, "r", encoding="utf-8") as f:
            config_data = json.load(f)
        
        # 合并配置
        config = {**default_config, **config_data}
        
        # 验证和规范化配置值
        config["x"] = max(0, int(config["x"]))
        config["y"] = max(0, int(config["y"]))
        config["width"] = max(50, min(int(config["width"]), 1000))
        config["height"] = max(30, min(int(config["height"]), 1000))
        config["zoom"] = max(0.5, min(float(config["zoom"]), 3.0))
        config["port"] = max(1024, min(int(config["port"]), 65535))
        
        logger.info(f"配置文件已加载: {config}")
        
        return (
            config["x"],
            config["y"],
            config["width"],
            config["height"],
            config["zoom"],
            config["port"]
        )
        
    except FileNotFoundError:
        logger.warning(f"配置文件 {config_file} 不存在，使用默认设置")
        return tuple(default_config.values())
    except json.JSONDecodeError as e:
        logger.error(f"配置文件格式错误: {str(e)}，使用默认设置")
        return tuple(default_config.values())
    except Exception as e:
        logger.error(f"加载配置文件时出错: {str(e)}，使用默认设置")
        return tuple(default_config.values())


def validate_heart_rate(heart_rate: int) -> bool:
    """验证心率值是否在合理范围内"""
    return 30 <= heart_rate <= 220


def format_heart_rate(heart_rate: Optional[int]) -> str:
    """格式化心率值"""
    if heart_rate is None:
        return "--"
    return str(heart_rate)