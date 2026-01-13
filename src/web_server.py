# [file name]: web_server.py
#!/usr/bin/env python3
"""
Web服务器模块
提供RESTful API接口获取心率数据
"""

import os
import sys
import time
import logging
from flask import Flask, jsonify
from flask_cors import CORS
from typing import Dict, Any
from werkzeug.serving import WSGIRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.logger import init_logging, get_logger
from src.ble_monitor import get_heart_rate, get_hr_service
from src.utils import format_heart_rate

# 初始化日志系统
init_logging()
logger = get_logger("HeartRateServer")

# 禁用Werkzeug默认的访问日志
class NoLoggingRequestHandler(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        # 不记录访问日志
        pass

# 设置Werkzeug的日志级别为ERROR
logging.getLogger('werkzeug').setLevel(logging.ERROR)

app = Flask(__name__)
CORS(app)


@app.route('/')
def index() -> Dict[str, Any]:
    """根路由，显示服务状态"""
    try:
        service = get_hr_service()
        connected = service.is_connected() if service else False
        heart_rate = get_heart_rate()
        
        return jsonify({
            'status': 'running',
            'connected': connected,
            'heart_rate': format_heart_rate(heart_rate),
            'heart_rate_available': heart_rate is not None,
            'timestamp': time.time()
        })
    except Exception as e:
        logger.error(f"获取状态时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500


@app.route('/heart_rate')
def get_heart_rate_api() -> Dict[str, Any]:
    """获取当前心率值的API端点"""
    try:
        service = get_hr_service()
        connected = service.is_connected() if service else False
        
        # 只有在连接状态下才返回心率值
        if connected:
            heart_rate = get_heart_rate()
        else:
            heart_rate = None
        
        return jsonify({
            'success': True,
            'heart_rate': heart_rate,
            'heart_rate_formatted': format_heart_rate(heart_rate),
            'connected': connected,
            'unit': 'BPM',
            'timestamp': time.time()
        })
    except Exception as e:
        logger.error(f"获取心率数据时出错: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e),
            'heart_rate': None,
            'connected': False
        }), 500


@app.route('/status')
def get_status() -> Dict[str, Any]:
    """获取服务状态"""
    try:
        service = get_hr_service()
        
        return jsonify({
            'success': True,
            'running': service.is_running if service else False,
            'connected': service.is_connected() if service else False,
            'has_heart_rate': service.heart_rate_value is not None if service else False,
            'device_count': len(service.discovered_devices) if service else 0,
            'timestamp': time.time()
        })
    except Exception as e:
        logger.error(f"获取状态时出错: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def start_server(host: str = '127.0.0.1', port: int = 3030) -> None:
    """启动Flask服务器"""
    # 配置服务器
    app.config['JSON_SORT_KEYS'] = False
    app.config['JSONIFY_PRETTYPRINT_REGULAR'] = True
    
    # 禁用Flask启动和停止的日志
    import click
    from flask.cli import cli
    
    # 禁用Flask的启动消息
    cli.show_server_banner = lambda *args: None
    
    # 启动服务器，使用自定义的请求处理器来禁用访问日志
    app.run(
        host=host, 
        port=port, 
        threaded=True, 
        use_reloader=False,
        debug=False,
        request_handler=NoLoggingRequestHandler
    )