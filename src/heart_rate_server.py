from flask import Flask, jsonify
from flask_cors import CORS
import logging
from typing import Dict, Any

# 导入心率获取函数
try:
    from heart_rate_monitor import get_heart_rate, get_hr_service
except ImportError:
    from .heart_rate_monitor import get_heart_rate, get_hr_service

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("HeartRateServer")

app = Flask(__name__)
CORS(app)  # 允许跨域请求


@app.route('/')
def index() -> Dict[str, str]:
    """根路由，显示服务状态"""
    service = get_hr_service()
    return jsonify({
        'status': 'running',
        'connected': service.is_connected() if service else False,
        'heart_rate_available': get_heart_rate() is not None
    })


@app.route('/heart_rate')
def get_heart_rate_api() -> Dict[str, Any]:
    """获取当前心率值的API端点"""
    try:
        heart_rate = get_heart_rate()
        service = get_hr_service()
        
        return jsonify({
            'success': True,
            'heart_rate': heart_rate,
            'connected': service.is_connected() if service else False,
            'unit': 'BPM'
        })
    except Exception as e:
        logger.error(f"获取心率数据时出错: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e),
            'heart_rate': None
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
            'has_heart_rate': service.heart_rate_value is not None if service else False
        })
    except Exception as e:
        logger.error(f"获取状态时出错: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def start_server(host: str = '127.0.0.1', port: int = 3030) -> None:
    """启动Flask服务器"""
    logger.info(f"启动心率服务器: http://{host}:{port}")
    app.run(host=host, port=port, threaded=True, use_reloader=False)