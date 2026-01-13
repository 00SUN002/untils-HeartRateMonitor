# [file name]: main.py
#!/usr/bin/env python3
"""
心率监测系统主程序
集成BLE心率监测、Web服务器和GUI显示
"""

import os
import time
import threading
import signal
from typing import NoReturn, Optional

from src.cli import InteractiveCLI
from src.logger import init_logging, get_logger
from src.ble_monitor import get_hr_service, start_heart_rate_monitor, stop_heart_rate_monitor
from src.web_server import start_server as start_web_server
from src.utils import load_config

# 初始化日志系统
init_logging()
logger = get_logger("Main")


class HeartRateMonitorSystem:
    """心率监测系统主类"""
    
    def __init__(self):
        self.cli: Optional[InteractiveCLI] = None
        self.web_server_thread: Optional[threading.Thread] = None
        self.ble_service = get_hr_service()
        self.is_running = False
        self._shutdown_lock = threading.Lock()
        
    def setup(self):
        """系统初始化"""
        logger.info("初始化心率监测系统...")
        
        # 设置信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        # 创建CLI
        self.cli = InteractiveCLI()
        
        logger.info("系统初始化完成")
    
    def _signal_handler(self, signum, frame):
        """处理系统信号"""
        logger.info(f"收到信号 {signum}, 正在关闭系统...")
        self.shutdown()
    
    def start_heart_rate_monitor_server(self):
        """启动心率监测服务"""
        if self.is_running:
            logger.info("心率监测服务已在运行中")
            return
            
        logger.info("正在启动心率监测服务...")
        start_heart_rate_monitor()
        self.is_running = True
        
        # 等待启动完成
        max_wait = 10
        for i in range(max_wait):
            if self.ble_service.is_running:
                logger.info("✓ 心率监测服务已启动")
                return
            time.sleep(0.5)
        
        logger.warning("心率监测服务启动超时")
    
    def start_web_server(self, port: int = 3030):
        """启动Web服务器线程"""
        def run_server():
            try:
                start_web_server(host='127.0.0.1', port=port)
            except Exception as e:
                logger.error(f"Web服务器启动失败: {str(e)}")
        
        self.web_server_thread = threading.Thread(
            target=run_server,
            daemon=True,
            name="WebServer-Thread"
        )
        self.web_server_thread.start()
        
        # 等待服务器启动
        time.sleep(1)
        logger.info(f"Web服务器已启动 (端口: {port})")
    
    def run(self):
        """运行主程序"""
        try:
            # 加载配置
            _, _, _, _, _, port = load_config()
            
            self.start_heart_rate_monitor_server()
            self.start_web_server(port)
            
            logger.info("系统正在运行...")
            print("\n" + "="*50)
            print("心率监测系统已启动")
            print(f"Web界面: http://127.0.0.1:{port}")
            print("输入 'help' 查看可用命令")
            print("="*50 + "\n")
            
            # 运行CLI
            if self.cli:
                self.cli.cmdloop()
            else:
                # 如果没有CLI，保持主线程运行
                while self.is_running:
                    time.sleep(1)
                    
        except KeyboardInterrupt:
            logger.info("收到键盘中断信号")
        except Exception as e:
            logger.error(f"运行主程序时出错: {str(e)}")
            raise
        finally:
            self.shutdown()
    
    def shutdown(self):
        """系统关闭"""
        with self._shutdown_lock:
            if not self.is_running:
                return
                
            self.is_running = False
            logger.info("正在关闭系统...")
            
            try:
                # 停止BLE监测服务
                stop_heart_rate_monitor()
                
                # 给一点时间让回调处理完成
                time.sleep(0.5)
                
                # 停止CLI
                if self.cli:
                    self.cli = None
                
                # 等待Web服务器线程结束
                if self.web_server_thread and self.web_server_thread.is_alive():
                    self.web_server_thread.join(timeout=5)
                
            except Exception as e:
                logger.error(f"关闭系统时出错: {str(e)}")
            finally:
                logger.info("系统已关闭")


def main() -> NoReturn:
    """主函数"""
    # 设置环境变量，确保子进程使用相同的日志文件
    if 'HEART_RATE_RUN_ID' not in os.environ:
        run_id = time.strftime("%Y-%m-%d_%H-%M-%S")
        os.environ['HEART_RATE_RUN_ID'] = run_id
        os.environ['HEART_RATE_LOG_DIR'] = 'logs'
    
    system = HeartRateMonitorSystem()
    
    try:
        # 系统初始化
        system.setup()
        # 运行主程序
        system.run()
        
    except Exception as e:
        logger.error(f"系统启动失败: {str(e)}")
        print(f"错误: {str(e)}")
    finally:
        print("\n正在关闭所有服务...")
        system.shutdown()
        print("再见!")


if __name__ == "__main__":
    main()