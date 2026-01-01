import sys
import json
from typing import Tuple
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtWidgets import QApplication, QMainWindow
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineSettings
import requests
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("HeartRateView")


class HeartRateFetcher(QObject):
    """心率数据获取器，使用HTTP请求获取心率"""
    heart_rate_updated = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.timer = QTimer()
        self.timer.timeout.connect(self.fetch_heart_rate)
        self.server_url = "http://127.0.0.1:3030"
        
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
            response = requests.get(f"{self.server_url}/heart_rate", timeout=2)
            if response.status_code == 200:
                data = response.json()
                heart_rate = data.get('heart_rate', '--')
                self.heart_rate_updated.emit(str(heart_rate))
            else:
                self.heart_rate_updated.emit('--')
                logger.warning(f"获取心率失败，状态码: {response.status_code}")
        except requests.exceptions.RequestException as e:
            self.heart_rate_updated.emit('--')
            logger.debug(f"无法连接到心率服务器: {str(e)}")
        except Exception as e:
            self.heart_rate_updated.emit('--')
            logger.error(f"获取心率数据时出错: {str(e)}")


class TransparentBrowser(QMainWindow):
    """完全透明的浏览器窗口，用于显示心率数据"""
    
    def __init__(self, x: int, y: int, width: int, height: int, zoom_factor: float = 1.0):
        super().__init__()

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        
        # 创建浏览器视图
        self.browser = QWebEngineView(self)
        self.browser.setAttribute(Qt.WA_TranslucentBackground, True)
        self.browser.setStyleSheet("background: transparent; border: none;")
        self.browser.page().setBackgroundColor(Qt.transparent)

        self.browser.page().setBackgroundColor(Qt.transparent)

        self.browser.page().runJavaScript("""
            document.body.style.backgroundColor = 'transparent';
        """)
        
        self.setCentralWidget(self.browser)
        
        # 创建心率获取器
        self.heart_rate_fetcher = HeartRateFetcher()
        self.heart_rate_fetcher.heart_rate_updated.connect(self.update_display)
        
        # 加载HTML内容
        self.browser.setHtml(self.create_html_content())
        
        # 设置窗口大小和位置
        self.setGeometry(x, y, width, height)
        
        # 设置缩放
        self.zoom_factor = zoom_factor
        self.browser.loadFinished.connect(self.apply_zoom)
        
        # 禁用滚动条
        self.browser.settings().setAttribute(QWebEngineSettings.ShowScrollBars, False)
        # 禁用WebGL警告，避免出现白色背景
        self.browser.settings().setAttribute(QWebEngineSettings.WebGLEnabled, False)
        
        # 设置点击穿透
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.browser.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        
        # 设置鼠标追踪
        self.setMouseTracking(False)
        
        logger.info(f"透明浏览器已创建: {x},{y} {width}x{height}")

    def create_html_content(self) -> str:
        """创建显示心率的HTML内容 - 完全透明背景"""
        return """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta http-equiv="X-UA-Compatible" content="IE=edge">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Heart Rate Display</title>
            <style>
                /* 重置所有元素的默认样式 */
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
                    background-color: transparent !important;
                    margin: 0;
                    padding: 0;
                    overflow: hidden;
                }
                
                body {
                    background-color: transparent !important;
                    background-image: none !important;
                    font-family: 'Arial', sans-serif;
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
                    padding: 0;
                    margin: 0;
                }
                
                .heart-icon {
                    color: #ff4757;
                    font-size: 24px;
                    margin-right: 8px;
                    animation: heartbeat 1.5s ease-in-out infinite;
                    text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.7);
                    background: transparent !important;
                }
                
                #heartRate {
                    color: #ff4757;
                    font-size: 28px;
                    font-weight: bold;
                    text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.7);
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    background: transparent !important;
                }
                
                .unit {
                    color: #ff6b81;
                    font-size: 14px;
                    margin-left: 4px;
                    opacity: 0.8;
                    text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.7);
                    background: transparent !important;
                }
                
                @keyframes heartbeat {
                    0%, 100% { transform: scale(1); opacity: 1; }
                    50% { transform: scale(1.1); opacity: 0.9; }
                }
                
                /* 确保所有伪元素也是透明的 */
                *:before, *:after {
                    background: transparent !important;
                }
            </style>
        </head>
        <body style="background: transparent !important;">
            <div class="heart-rate-display">
                <div class="heart-icon">❤</div>
                <div id="heartRate">--</div>
            </div>
            
            <script>
                document.addEventListener('DOMContentLoaded', function() {
                    document.body.style.backgroundColor = 'transparent';
                    document.body.style.background = 'transparent';

                    var allElements = document.getElementsByTagName('*');
                    for (var i = 0; i < allElements.length; i++) {
                        allElements[i].style.backgroundColor = 'transparent';
                        allElements[i].style.background = 'transparent';
                    }
                });

                document.addEventListener('selectstart', function(e) {
                    e.preventDefault();
                    return false;
                });
            </script>
        </body>
        </html>
        """

    def apply_zoom(self) -> None:
        """应用缩放因子"""
        self.browser.setZoomFactor(self.zoom_factor)

        self.browser.page().runJavaScript("""
            document.body.style.backgroundColor = 'transparent';
            document.body.style.background = 'transparent';
        """)

    def update_display(self, heart_rate: str) -> None:
        """更新心率显示"""
        script = f"document.getElementById('heartRate').innerText = '{heart_rate}';"
        self.browser.page().runJavaScript(script)

    def showEvent(self, event) -> None:
        """窗口显示事件"""
        super().showEvent(event)
        self.heart_rate_fetcher.start()

        self.browser.page().runJavaScript("""
            document.body.style.backgroundColor = 'transparent';
            document.body.style.background = 'transparent';
        """)
        
        # Windows平台设置透明和点击穿透
        if sys.platform == "win32":
            try:
                import win32con
                import win32gui
                hwnd = self.winId().__int__()
                # 获取当前扩展样式
                ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
                # 添加透明和点击穿透属性
                ex_style |= win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT
                # 设置窗口扩展样式
                win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)

                win32gui.SetLayeredWindowAttributes(hwnd, 0, 0, win32con.LWA_ALPHA)
                
                logger.debug("Windows窗口属性已设置为完全透明")
            except ImportError:
                logger.warning("未安装pywin32，无法设置Windows窗口属性")
            except Exception as e:
                logger.error(f"设置Windows窗口属性时出错: {str(e)}")

    def closeEvent(self, event) -> None:
        """窗口关闭事件"""
        self.heart_rate_fetcher.stop()
        super().closeEvent(event)
        logger.info("透明浏览器窗口已关闭")


def load_config(config_path: str = "config.json") -> Tuple[int, int, int, int, float]:
    """加载配置文件，获取窗口位置和大小"""
    import sys
    import os

    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
        config_file = os.path.join(base_path, "config.json")
    else:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        config_file = os.path.join(base_path, "config.json")
    
    default_config = {
        "x": 100,
        "y": 100,
        "width": 200,
        "height": 80,
        "zoom": 1.0
    }
    
    try:
        with open(config_file, "r", encoding="utf-8") as f:
            config_data = json.load(f)
        
        # 合并配置，确保所有必需字段都存在
        config = {**default_config, **config_data}
        
        # 验证配置值
        config["x"] = max(0, int(config["x"]))
        config["y"] = max(0, int(config["y"]))
        config["width"] = max(50, min(int(config["width"]), 1000))
        config["height"] = max(30, min(int(config["height"]), 1000))
        config["zoom"] = max(0.5, min(float(config["zoom"]), 3.0))
        
        logger.info(f"配置文件已加载: {config}")
        return (config["x"], config["y"], config["width"], 
                config["height"], config["zoom"])
        
    except FileNotFoundError:
        logger.warning(f"配置文件 {config_file} 不存在，使用默认设置")
        # 如果是exe模式，尝试创建默认配置文件
        if getattr(sys, 'frozen', False):
            try:
                with open(config_file, "w", encoding="utf-8") as f:
                    json.dump(default_config, f, indent=2)
                logger.info(f"已创建默认配置文件: {config_file}")
            except Exception as e:
                logger.error(f"创建配置文件失败: {str(e)}")
        return tuple(default_config.values())
    except json.JSONDecodeError as e:
        logger.error(f"配置文件格式错误: {str(e)}，使用默认设置")
        return tuple(default_config.values())
    except Exception as e:
        logger.error(f"加载配置文件时出错: {str(e)}，使用默认设置")
        return tuple(default_config.values())
def view() -> None:
    """启动视图"""
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("HeartRateMonitor")

        app.setAttribute(Qt.AA_UseSoftwareOpenGL)

        x, y, width, height, zoom = load_config()

        window = TransparentBrowser(x, y, width, height, zoom)
        window.show()
        
        logger.info("心率显示窗口已启动")

        sys.exit(app.exec_())
        
    except Exception as e:
        logger.error(f"启动视图时出错: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    view()