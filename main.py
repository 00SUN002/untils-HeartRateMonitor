#!/usr/bin/env python3
"""
心率监测系统主程序
集成BLE心率监测、Web服务器和GUI显示
"""

import sys
import threading
import time
import logging
import signal
from typing import NoReturn

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('heart_rate_monitor.log', encoding='utf-8')
    ]
)
logger = logging.getLogger("HeartRateMain")

# 导入各模块
try:
    from src.view import view
    from src.heart_rate_monitor import start_heart_rate_monitor, stop_heart_rate_monitor
    from src.heart_rate_server import start_server
except ImportError as e:
    logger.error(f"导入模块失败: {str(e)}")
    logger.error("请确保所有模块文件都在正确的位置")
    sys.exit(1)


class HeartRateSystem:
    """心率监测系统主控制器"""
    
    def __init__(self):
        self.running = False
        self.threads = []
        self.server_thread = None
        
    def start(self) -> None:
        """启动整个系统"""
        if self.running:
            logger.warning("系统已在运行中")
            return
            
        self.running = True
        
        logger.info("=" * 50)
        logger.info("启动心率监测系统")
        logger.info("=" * 50)
        
        # 注册信号处理器
        self._register_signal_handlers()
        
        try:
            # 启动心率Web服务器
            logger.info("启动Web服务器...")
            self.server_thread = threading.Thread(
                target=self._run_server,
                daemon=True,
                name="Server-Thread"
            )
            self.server_thread.start()
            self.threads.append(self.server_thread)
            
            # 等待服务器启动
            time.sleep(2)
            
            # 启动心率监测服务
            logger.info("启动心率监测服务...")
            start_heart_rate_monitor()
            
            logger.info("系统启动完成")
            logger.info("-" * 50)
            
        except Exception as e:
            logger.error(f"启动系统时出错: {str(e)}")
            self.stop()
            sys.exit(1)
    
    def _run_server(self) -> None:
        """运行服务器线程"""
        try:
            start_server(host='127.0.0.1', port=3030)
        except Exception as e:
            logger.error(f"服务器运行出错: {str(e)}")
    
    def stop(self) -> None:
        """停止整个系统"""
        if not self.running:
            return
            
        self.running = False
        
        logger.info("停止心率监测系统...")
        
        # 停止心率监测服务
        stop_heart_rate_monitor()
        
        logger.info("系统已停止")
        logger.info("=" * 50)
    
    def _register_signal_handlers(self) -> None:
        """注册信号处理器"""
        def signal_handler(sig, frame):
            logger.info(f"收到信号 {sig}，正在关闭系统...")
            self.stop()
            sys.exit(0)
            
        signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
        signal.signal(signal.SIGTERM, signal_handler)  # 终止信号
        
        if sys.platform != "win32":
            signal.signal(signal.SIGHUP, signal_handler)  # 终端挂起


def main() -> NoReturn:
    """主函数"""
    system = HeartRateSystem()
    
    try:
        # 启动系统
        system.start()
        
        # 启动GUI视图（这会阻塞直到窗口关闭）
        view()
        
    except KeyboardInterrupt:
        logger.info("用户中断，正在关闭系统...")
    except Exception as e:
        logger.error(f"系统运行出错: {str(e)}")
    finally:
        # 确保系统正确关闭
        system.stop()
    
    sys.exit(0)


if __name__ == "__main__":
    main()