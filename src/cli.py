# [file name]: cli.py
#!/usr/bin/env python3
"""
交互式命令行界面
控制心率监测系统的各个组件
"""

import os
import cmd
import subprocess
import sys
import threading
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.logger import init_logging, get_logger
from src.ble_monitor import (
    get_hr_service, 
    stop_heart_rate_monitor
)

# 初始化日志系统
init_logging()
logger = get_logger("CLI")


class InteractiveCLI(cmd.Cmd):
    """交互式命令行界面"""
    
    intro = """\n心率监测系统命令行界面\n输入 'help' 查看可用命令\n"""
    
    prompt = 'HR-Monitor> '
    
    def __init__(self):
        super().__init__()
        self.display_process = None
        self.service = get_hr_service()
        self._scanned_devices = []  # 保存扫描结果的副本
        self._scan_in_progress = False
        
    def preloop(self):
        """循环开始前的初始化"""
        logger.info("CLI已启动")
    
    def postloop(self):
        """循环结束后的清理"""
        logger.info("CLI已停止")
    
    def do_help(self, arg):
        """显示帮助信息"""
        help_text = """
--------------------------------
  scan             扫描蓝牙设备
  display <on/off> 启用/禁用显示界面
  connect <number> 连接指定设备
  disconnect       断开当前连接设备
  help             显示此帮助信息
  quit             退出程序
--------------------------------
"""
        print(help_text)
    
    def do_scan(self, arg):
        """扫描蓝牙设备"""
        if self._scan_in_progress:
            print("扫描正在进行中，请稍候...")
            return
            
        print("正在搜索蓝牙设备，请稍候...")
        self._scan_in_progress = True
        
        try:
            # 确保服务已启动
            if not self.service.is_running:
                print("启动心率监测服务...")
                self.service.start()
                time.sleep(2)
            
            # 使用同步扫描方法
            devices = self.service.scan_devices_sync(scan_duration=10)
            
            # 保存扫描结果的副本
            self._scanned_devices = devices.copy()
            
            print("\n扫描完成!")
            
            # 显示发现的设备
            if self._scanned_devices:
                self._display_devices(self._scanned_devices)
            else:
                print("未发现任何蓝牙设备")
                print("请确保:")
                print("  1. 蓝牙已开启")
                print("  2. 设备在范围内")
                print("  3. 设备已开启")
                
        except KeyboardInterrupt:
            print("\n扫描已取消")
        except Exception as e:
            logger.error(f"扫描过程中出错: {str(e)}")
            print(f"扫描出错: {e}")
            traceback.print_exc()
        finally:
            self._scan_in_progress = False

    def _display_devices(self, devices):
        """显示设备列表"""
        print(f"\n发现 {len(devices)} 个设备:")
        print("-" * 60)
        
        for i, device in enumerate(devices, 1):
            name = device.get('name', 'Unknown')
            address = device.get('address', 'N/A')
            rssi = device.get('rssi', 0)
            services = device.get('services', [])
            
            # 检查是否是心率设备
            is_hr = any('180d' in s.lower() for s in services)
            hr_mark = "❤" if is_hr else " "
            
            print(f"{i:2d}. {hr_mark} {name:25s}")
            print(f"    地址: {address}")
            print(f"    信号: {rssi} dBm")
            if services:
                service_list = ', '.join(services[:3])
                if len(services) > 3:
                    service_list += f" ... (+{len(services)-3})"
                print(f"    服务: {service_list}")
            print()

    def do_display(self, arg):
        """启动/停止显示界面"""
        if arg.lower() == "on":
            if self.display_process and self.display_process.poll() is None:
                print("显示界面已在运行中")
                return
            try:
                # 获取当前运行的环境变量
                env = os.environ.copy()
                
                # 在新进程中启动显示界面
                self.display_process = subprocess.Popen(
                    [sys.executable, "-c", 
                     "from src.display import start_display; start_display()"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    env=env  # 传递相同的环境变量
                )
                time.sleep(0.5)
                print("✓ 显示界面已启动")
                logger.info("显示界面已启动")
            except Exception as e:
                print(f"✗ 启动失败: {e}")
                logger.error(f"启动显示界面失败: {e}")
                
        elif arg.lower() == "off":
            if self.display_process:
                self.display_process.terminate()
                self.display_process.wait()
                self.display_process = None
                time.sleep(0.5)
                print("✓ 显示界面已停止")
                logger.info("显示界面已停止")
            else:
                print("显示界面未运行")
        else:
            print("  display on/off   启用/禁用显示界面")
    
    def do_quit(self, arg):
        """退出程序"""
        # 停止显示界面
        if self.display_process:
            self.do_display("off")
        
        # 停止心率监测
        stop_heart_rate_monitor()
        return True

    def do_connect(self, number):
        """连接指定序号的设备"""
        try:
            # 验证输入是否为数字
            if not number.isdigit():
                print("请输入有效的设备序号 (数字)")
                return
            
            device_index = int(number) - 1  # 转换为0-based索引
            
            # 检查设备列表是否存在
            if not self._scanned_devices:
                print("请先使用 'scan' 命令扫描设备")
                return
            
            # 验证序号是否在有效范围内
            if device_index < 0 or device_index >= len(self._scanned_devices):
                print(f"设备序号无效。请输入 1 到 {len(self._scanned_devices)} 之间的数字")
                if self._scanned_devices:
                    self._display_devices(self._scanned_devices)
                return
            
            # 获取选择的设备
            selected_device = self._scanned_devices[device_index]
            device_address = selected_device.get('address')
            device_name = selected_device.get('name', 'Unknown')
            
            print(f"正在连接设备: {device_name} ({device_address})...")
            
            # 检查设备是否支持心率服务
            services = selected_device.get('services', [])
            if not any('180d' in s.lower() for s in services):
                print(f"警告: 设备 {device_name} 可能不支持心率监测服务")
                print("服务列表:", services)
                answer = input("是否继续连接? (y/n): ")
                if answer.lower() != 'y':
                    print("连接已取消")
                    return
            
            # 确保服务已启动
            if not self.service.is_running:
                print("心率监测服务未启动，正在启动...")
                self.service.start()
                time.sleep(2)
            
            # 使用同步连接方法
            try:
                print("正在连接，请等待...")
                self.service.connect_to_device_sync(device_address)
                print(f"✓ 已连接到设备: {device_name}")
                print("等待心率数据...")
                
                # 等待几秒钟看是否有心率数据
                for i in range(10):
                    if self.service.heart_rate_value is not None:
                        print(f"✓ 收到心率数据: {self.service.heart_rate_value} BPM")
                        break
                    time.sleep(1)
                
            except Exception as e:
                print(f"✗ 连接失败: {str(e)}")
                logger.error(f"连接设备失败: {str(e)}", exc_info=True)
                
        except ValueError:
            print("请输入有效的设备序号 (数字)")
        except Exception as e:
            print(f"连接过程中出错: {str(e)}")
            traceback.print_exc()

    def do_disconnect(self, arg):
        """断开当前连接的设备"""
        try:
            if not self.service.is_connected():
                print("当前没有连接的设备")
                return
            
            # 使用同步断开方法
            try:
                self.service.disconnect_device_sync()
                print("✓ 设备已断开连接")
                
                # 清空扫描的设备列表
                self._scanned_devices = []
                
            except Exception as e:
                print(f"✗ 断开连接失败: {str(e)}")
                
        except Exception as e:
            print(f"断开连接过程中出错: {str(e)}")

    do_s = do_scan
    do_c = do_connect
    do_dc = do_disconnect
    do_dis = do_display
    do_q = do_quit
    do_h = do_help
    
    def default(self, line):
        """处理未知命令"""
        print(f"未知命令: {line}")
        print("输入 'help' 查看可用命令")
    
    def emptyline(self):
        """空行处理"""
        pass


if __name__ == '__main__':
    cli = InteractiveCLI()
    cli.cmdloop()