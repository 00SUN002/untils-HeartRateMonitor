# [file name]: logger.py
#!/usr/bin/env python3
"""
日志模块 - 统一的日志配置和管理
确保所有进程写入同一个日志文件
"""

import os
import sys
import logging
import logging.handlers
from datetime import datetime
import threading

# 全局锁，确保线程安全
_logger_lock = threading.Lock()
_loggers = {}
_initialized = False
_log_path = None

def get_log_path():
    """获取日志文件路径"""
    global _log_path
    if _log_path is None:
        # 从环境变量获取或生成默认路径
        log_dir = os.environ.get('HEART_RATE_LOG_DIR', 'logs')
        run_id = os.environ.get('HEART_RATE_RUN_ID')
        
        if not run_id:
            # 如果没有运行ID，创建新的
            run_id = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            os.environ['HEART_RATE_RUN_ID'] = run_id
            
        os.makedirs(log_dir, exist_ok=True)
        _log_path = os.path.join(log_dir, f"{run_id}.log")
    
    return _log_path

def setup_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """
    配置并返回一个logger实例
    
    Args:
        name: logger名称
        level: 日志级别
    
    Returns:
        logging.Logger: 配置好的logger实例
    """
    global _initialized, _loggers
    
    with _logger_lock:
        # 如果logger已存在，直接返回
        if name in _loggers:
            return _loggers[name]
        
        # 创建logger
        logger = logging.getLogger(name)
        logger.setLevel(level)
        
        # 避免重复添加handler
        if logger.handlers:
            _loggers[name] = logger
            return logger
        
        # 获取日志文件路径
        log_path = get_log_path()
        
        # 设置日志格式
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # 创建文件handler
        file_handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)
        
        # 添加到logger
        logger.addHandler(file_handler)
        
        # 避免日志传播到根logger（防止重复）
        logger.propagate = False
        
        # 保存logger引用
        _loggers[name] = logger
        
        return logger

def get_logger(name: str) -> logging.Logger:
    """获取指定名称的logger"""
    return setup_logger(name)

def init_logging():
    """初始化日志系统，确保环境变量已设置"""
    # 确保有运行ID
    if 'HEART_RATE_RUN_ID' not in os.environ:
        run_id = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        os.environ['HEART_RATE_RUN_ID'] = run_id
    
    # 确保日志目录存在
    log_dir = os.environ.get('HEART_RATE_LOG_DIR', 'logs')
    os.makedirs(log_dir, exist_ok=True)