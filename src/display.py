# [file name]: display.py
#!/usr/bin/env python3
"""
显示界面模块
透明的PyQt5窗口显示心率数据
"""

import sys
import os
from typing import Optional
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtWidgets import QApplication, QMainWindow
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineSettings
import requests

# 在导入其他模块之前先初始化日志
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.logger import init_logging, get_logger
from src.utils import load_config

# 初始化日志系统
init_logging()
logger = get_logger("HeartRateDisplay")


class HeartRateFetcher(QObject):
    """心率数据获取器"""
    heart_rate_updated = pyqtSignal(str)
    
    def __init__(self, server_url: str = "http://127.0.0.1:3000"):
        super().__init__()
        self.timer = QTimer()
        self.timer.timeout.connect(self.fetch_heart_rate)
        self.server_url = server_url
        self.last_heart_rate = None
        self.connection_lost = False
        
    def start(self, interval: int = 1000) -> None:
        """开始获取心率数据"""
        self.timer.start(interval)
        logger.info("心率数据获取器已启动")
        
    def stop(self) -> None:
        """停止获取心率数据"""
        self.timer.stop()
        logger.info("心率数据获取器已停止")
        
    def fetch_heart_rate(self) -> None:
        """获取心率数据"""
        try:
            # 获取心率和连接状态
            response = requests.get(f"{self.server_url}/heart_rate", timeout=2)
            if response.status_code == 200:
                data = response.json()
                heart_rate = data.get('heart_rate')
                connected = data.get('connected', False)
                
                # 如果设备断开连接，显示"--"
                if not connected:
                    self.connection_lost = True
                    self.heart_rate_updated.emit('--')
                # 如果连接但未收到心率数据，显示"--"
                elif heart_rate is None:
                    self.heart_rate_updated.emit('--')
                # 如果有心率数据，正常显示
                else:
                    self.connection_lost = False
                    self.last_heart_rate = heart_rate
                    self.heart_rate_updated.emit(str(heart_rate))
            else:
                self.heart_rate_updated.emit('--')
                logger.warning(f"获取心率失败，状态码: {response.status_code}")
        except requests.exceptions.RequestException:
            self.heart_rate_updated.emit('--')
        except Exception as e:
            self.heart_rate_updated.emit('--')
            logger.error(f"获取心率数据时出错: {str(e)}")


class TransparentBrowser(QMainWindow):
    """完全透明的浏览器窗口"""
    
    def __init__(self, x: int, y: int, width: int, height: int, 
                 zoom_factor: float = 1.0, server_port: int = 3030):
        super().__init__()

        # 窗口属性设置
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        
        # 创建浏览器视图
        self.browser = QWebEngineView(self)
        self.browser.setAttribute(Qt.WA_TranslucentBackground, True)
        self.browser.setStyleSheet("background: transparent; border: none;")
        self.browser.page().setBackgroundColor(Qt.transparent)
        
        self.setCentralWidget(self.browser)
        
        # 创建心率获取器
        server_url = f"http://127.0.0.1:{server_port}"
        self.heart_rate_fetcher = HeartRateFetcher(server_url)
        self.heart_rate_fetcher.heart_rate_updated.connect(self.update_display)
        
        # 加载HTML内容
        self.browser.setHtml(self._create_html_content())
        
        # 设置窗口大小和位置
        self.setGeometry(x, y, width, height)
        
        # 设置缩放
        self.zoom_factor = zoom_factor
        self.browser.loadFinished.connect(self._apply_zoom)
        
        # 禁用滚动条和WebGL
        self.browser.settings().setAttribute(QWebEngineSettings.ShowScrollBars, False)
        self.browser.settings().setAttribute(QWebEngineSettings.WebGLEnabled, False)
        
        # 设置点击穿透
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.browser.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        
        # 设置鼠标追踪
        self.setMouseTracking(False)
        
        logger.info(f"透明浏览器已创建: {x},{y} {width}x{height}")

    def _create_html_content(self) -> str:
        """创建显示心率的HTML内容"""
        return """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Heart Rate Display</title>
            <style>
                * {
                    margin: 0;
                    padding: 0;
                    box-sizing: border-box;
                    background: transparent !important;
                }
                
                html, body {
                    width: 100%;
                    height: 100%;
                    background: transparent !important;
                    margin: 0;
                    padding: 0;
                    overflow: hidden;
                }
                
                body {
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    height: 100vh;
                    overflow: hidden;
                }
                
                .heart-rate-display {
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    background: transparent !important;
                }
                
                .heart-icon {
                    color: #ff4757;
                    font-size: 24px;
                    margin-right: 8px;
                    animation: heartbeat 1.5s ease-in-out infinite;
                    text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.7);
                }
                
                #heartRate {
                    color: #ff4757;
                    font-size: 28px;
                    font-weight: bold;
                    text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.7);
                    font-family: 'Segoe UI', sans-serif;
                }
                
                .unit {
                    color: #ff6b81;
                    font-size: 14px;
                    margin-left: 4px;
                    opacity: 0.8;
                    text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.7);
                }
                
                @keyframes heartbeat {
                    0%, 100% { transform: scale(1); opacity: 1; }
                    50% { transform: scale(1.1); opacity: 0.9; }
                }
            </style>
        </head>
        <body>
            <div class="heart-rate-display">
                <div class="heart-icon">❤</div>
                <div id="heartRate">--</div>
            </div>
            
            <script>
                document.addEventListener('DOMContentLoaded', function() {
                    document.body.style.backgroundColor = 'transparent';
                    
                    var allElements = document.getElementsByTagName('*');
                    for (var i = 0; i < allElements.length; i++) {
                        allElements[i].style.backgroundColor = 'transparent';
                    }
                });
            </script>
        </body>
        </html>
        """

    def _apply_zoom(self) -> None:
        """应用缩放因子"""
        self.browser.setZoomFactor(self.zoom_factor)

    def update_display(self, heart_rate: str) -> None:
        """更新心率显示"""
        script = f"document.getElementById('heartRate').innerText = '{heart_rate}';"
        self.browser.page().runJavaScript(script)

    def showEvent(self, event) -> None:
        """窗口显示事件"""
        super().showEvent(event)
        self.heart_rate_fetcher.start()

    def closeEvent(self, event) -> None:
        """窗口关闭事件"""
        self.heart_rate_fetcher.stop()
        super().closeEvent(event)
        logger.info("透明浏览器窗口已关闭")


def start_display() -> None:
    """启动显示界面"""
    try:
        # 创建Qt应用
        app = QApplication(sys.argv)
        app.setApplicationName("HeartRateMonitor")
        app.setAttribute(Qt.AA_UseSoftwareOpenGL)
        
        # 加载配置
        x, y, width, height, zoom, port = load_config()
        
        # 创建并显示窗口
        window = TransparentBrowser(x, y, width, height, zoom, port)
        window.show()
        
        logger.info("心率显示窗口已启动")
        
        # 运行应用
        sys.exit(app.exec_())
        
    except Exception as e:
        logger.error(f"启动显示界面时出错: {str(e)}")
        sys.exit(1)