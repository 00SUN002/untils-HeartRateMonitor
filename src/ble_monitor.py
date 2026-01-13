# [file name]: ble_monitor.py
#!/usr/bin/env python3
"""
蓝牙心率监测模块
负责BLE设备的扫描、连接和心率数据获取
"""

import os
import sys
import asyncio
import platform
import threading
import time
from typing import Optional, List, Dict, Any, Callable
from bleak import BleakScanner, BleakClient, BLEDevice
from bleak.backends.scanner import AdvertisementData
import concurrent.futures

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.logger import init_logging, get_logger
from src.utils import validate_heart_rate

# 初始化日志系统
init_logging()
logger = get_logger("BLEMonitor")

# 蓝牙UUID常量
HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HEART_RATE_MEASUREMENT_UUID = "00002a37-0000-1000-8000-00805f9b34fb"


class HeartRateMonitorService:
    """心率监测服务类"""
    
    def __init__(self):
        self.is_running = False
        self.client: Optional[BleakClient] = None
        self.scanner: Optional[BleakScanner] = None
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.discovered_devices: List[Dict[str, Any]] = []
        self.heart_rate_value: Optional[int] = None
        self.last_heart_rate_time: Optional[float] = None
        self._connect_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._event_loop_thread: Optional[threading.Thread] = None
        self._heart_rate_callbacks: List[Callable[[int], None]] = []
        self._loop_running = False
        
    def add_heart_rate_callback(self, callback: Callable[[int], None]) -> None:
        """添加心率数据回调函数"""
        self._heart_rate_callbacks.append(callback)
    
    def remove_heart_rate_callback(self, callback: Callable[[int], None]) -> None:
        """移除心率数据回调函数"""
        if callback in self._heart_rate_callbacks:
            self._heart_rate_callbacks.remove(callback)

    def start(self) -> None:
        """启动心率监测服务"""
        if self.is_running:
            logger.warning("心率监测服务已在运行中")
            return
            
        self.is_running = True
        self._stop_event.clear()

        # 创建新的事件循环
        self.loop = asyncio.new_event_loop()
        
        # Windows平台设置事件循环策略
        if platform.system() == "Windows":
            asyncio.set_event_loop_policy(
                asyncio.WindowsProactorEventLoopPolicy()
            )
        
        self._event_loop_thread = threading.Thread(
            target=self._run_event_loop, 
            daemon=True,
            name="HeartRateMonitor-Thread"
        )
        self._event_loop_thread.start()
        
        # 等待事件循环启动
        start_time = time.time()
        while not self._loop_running and time.time() - start_time < 5:
            time.sleep(0.1)
            
        logger.info("心率监测服务已启动")

    def _run_event_loop(self) -> None:
        """运行事件循环的线程函数"""
        asyncio.set_event_loop(self.loop)
        self._loop_running = True
        
        try:
            self.loop.run_forever()
        except Exception as e:
            logger.error(f"事件循环运行出错: {str(e)}")
        finally:
            self._loop_running = False
    
    def _cleanup_resources(self):
        """清理资源"""
        try:
            if self.loop and not self.loop.is_closed():
                # 取消所有任务
                tasks = asyncio.all_tasks(self.loop)
                for task in tasks:
                    task.cancel()
                
                # 等待任务完成
                if tasks:
                    self.loop.run_until_complete(asyncio.gather(*tasks, return_exceptions=True))
                    
                # 关闭事件循环
                self.loop.call_soon_threadsafe(self.loop.stop)
        except Exception as e:
            logger.error(f"清理资源时出错: {str(e)}")
        finally:
            if self.loop and not self.loop.is_closed():
                self.loop.close()
            self.loop = None

    def stop(self) -> None:
        """停止心率监测服务"""
        if not self.is_running:
            return
            
        self.is_running = False
        self._stop_event.set()
        
        # 断开连接
        if self.loop and self._loop_running:
            try:
                future = asyncio.run_coroutine_threadsafe(
                    self._safe_disconnect(), 
                    self.loop
                )
                future.result(timeout=5)
            except (concurrent.futures.TimeoutError, asyncio.TimeoutError):
                logger.warning("断开连接超时")
            except Exception as e:
                logger.error(f"停止服务时出错: {str(e)}")
        
        # 停止事件循环
        if self.loop and self._loop_running:
            try:
                self.loop.call_soon_threadsafe(self.loop.stop)
            except Exception as e:
                logger.error(f"停止事件循环时出错: {str(e)}")
        
        # 等待线程结束
        if self._event_loop_thread and self._event_loop_thread.is_alive():
            self._event_loop_thread.join(timeout=5)
            if self._event_loop_thread.is_alive():
                logger.warning("事件循环线程未正常结束")
        
        logger.info("心率监测服务已停止")
    
    def scan_devices_sync(self, scan_duration: int = 10) -> List[Dict[str, Any]]:
        """同步扫描设备"""
        if not self.loop or not self._loop_running:
            logger.error("事件循环不可用，尝试重新启动服务")
            self.start()
            time.sleep(1)
            
        if not self.loop or not self._loop_running:
            raise RuntimeError("无法启动事件循环")
        
        try:
            future = asyncio.run_coroutine_threadsafe(
                self._scan_devices(scan_duration), 
                self.loop
            )
            return future.result(timeout=scan_duration + 5)
        except concurrent.futures.TimeoutError:
            logger.error("扫描设备超时")
            return []
        except Exception as e:
            logger.error(f"同步扫描设备时出错: {str(e)}")
            raise
    
    async def _scan_devices(self, scan_duration: int) -> List[Dict[str, Any]]:
        """异步扫描设备"""
        logger.info(f"开始扫描BLE设备，持续{scan_duration}秒...")
        self.discovered_devices.clear()
        
        try:
            self.scanner = BleakScanner(self._device_discovered)
            await self.scanner.start()
            
            # 扫描指定时间
            start_time = time.time()
            while time.time() - start_time < scan_duration:
                if self._stop_event.is_set():
                    break
                await asyncio.sleep(0.5)
                
            await self.scanner.stop()
            
            logger.info(f"扫描完成，发现 {len(self.discovered_devices)} 个设备")
            return self.discovered_devices.copy()
                
        except Exception as e:
            logger.error(f"扫描设备时出错: {str(e)}")
            if self.scanner:
                try:
                    await self.scanner.stop()
                except:
                    pass
            return self.discovered_devices.copy()
    
    def connect_to_device_sync(self, device_address: str) -> None:
        """同步连接指定地址的设备"""
        if not self.loop or not self._loop_running:
            raise RuntimeError("事件循环不可用")
        
        try:
            future = asyncio.run_coroutine_threadsafe(
                self._connect_to_device(device_address), 
                self.loop
            )
            future.result(timeout=30)
        except concurrent.futures.TimeoutError:
            logger.error("连接设备超时")
            raise RuntimeError("连接设备超时")
        except Exception as e:
            logger.error(f"同步连接设备时出错: {str(e)}")
            raise

    async def _connect_to_device(self, device_address: str) -> None:
        """异步连接指定地址的设备"""
        logger.info(f"开始连接设备: {device_address}")
        
        try:
            # 停止扫描（如果正在扫描）
            if self.scanner:
                try:
                    await self.scanner.stop()
                except:
                    pass
            
            # 断开现有连接（如果已连接）
            if self.client and self.client.is_connected:
                try:
                    await self.client.disconnect()
                except:
                    pass
            
            # 连接新设备
            logger.info(f"创建BleakClient: {device_address}")
            self.client = BleakClient(device_address, timeout=15.0)
            
            logger.info("尝试连接...")
            await self.client.connect()
            
            logger.info("连接成功，订阅心率数据...")
            # 订阅心率数据
            await self.client.start_notify(
                HEART_RATE_MEASUREMENT_UUID,
                self._heart_rate_handler
            )
            
            logger.info(f"已成功连接到设备: {device_address}")
            
        except asyncio.TimeoutError:
            logger.error(f"连接设备超时: {device_address}")
            raise
        except Exception as e:
            logger.error(f"连接设备时出错: {str(e)}")
            if self.client:
                try:
                    await self.client.disconnect()
                except:
                    pass
            self.client = None
            raise

    def disconnect_device_sync(self) -> None:
        """同步断开当前连接"""
        if not self.loop or not self._loop_running:
            raise RuntimeError("事件循环不可用")
        
        try:
            future = asyncio.run_coroutine_threadsafe(
                self._safe_disconnect(), 
                self.loop
            )
            future.result(timeout=10)
        except Exception as e:
            logger.error(f"同步断开设备时出错: {str(e)}")
            raise

    async def _safe_disconnect(self) -> None:
        """安全断开BLE连接"""
        try:
            if self.client and self.client.is_connected:
                try:
                    await self.client.stop_notify(HEART_RATE_MEASUREMENT_UUID)
                except:
                    pass
                await self.client.disconnect()
                
                # 断开连接后清空心率值
                self.heart_rate_value = None
                self.last_heart_rate_time = None
                
                # 通知所有回调函数连接已断开
                for callback in self._heart_rate_callbacks:
                    try:
                        # 发送None表示断开连接
                        callback(None)
                    except Exception as e:
                        logger.error(f"断开连接回调执行失败: {str(e)}")
                
                logger.info("BLE连接已断开")
                
            if self.scanner:
                try:
                    await self.scanner.stop()
                except:
                    pass
        except Exception as e:
            logger.error(f"断开连接时出错: {str(e)}")
        finally:
            self.client = None
            self.scanner = None
            
    def _device_discovered(self, device: BLEDevice, 
                          advertisement_data: AdvertisementData) -> None:
        """设备发现回调"""
        try:
            device_info = {
                "name": device.name or "Unknown",
                "address": device.address,
                "rssi": advertisement_data.rssi,
                "services": list(advertisement_data.service_uuids)
            }
            
            # 避免重复添加
            if not any(d['address'] == device.address 
                      for d in self.discovered_devices):
                self.discovered_devices.append(device_info)
                    
        except Exception as e:
            logger.error(f"处理设备信息时出错: {str(e)}")

    def _heart_rate_handler(self, _, data: bytearray) -> None:
        """处理心率数据"""
        try:
            if len(data) < 2:
                logger.warning(f"心率数据长度不足: {len(data)} bytes")
                return
                
            flags = data[0]
            heart_rate = None
            
            if flags & 0x01:  # 16位心率值
                if len(data) >= 3:
                    heart_rate = int.from_bytes(data[1:3], byteorder='little')
            else:  # 8位心率值
                heart_rate = data[1]
            
            if heart_rate is not None:
                # 验证心率值
                if validate_heart_rate(heart_rate):
                    self.heart_rate_value = heart_rate
                    self.last_heart_rate_time = time.time()
                    
                    # 调用回调函数
                    for callback in self._heart_rate_callbacks:
                        try:
                            callback(heart_rate)
                        except Exception as e:
                            logger.error(f"心率回调执行失败: {str(e)}")
                    
                    logger.debug(f"收到心率数据: {heart_rate} BPM")
                else:
                    logger.warning(f"心率值异常: {heart_rate} BPM")
            else:
                logger.warning("无法解析心率数据")
                
        except Exception as e:
            logger.error(f"解析心率数据时出错: {str(e)}")
            self.heart_rate_value = None

    def get_current_heart_rate(self) -> Optional[int]:
        """获取当前心率值"""
        return self.heart_rate_value
    
    def is_connected(self) -> bool:
        """检查是否已连接设备"""
        return self.client is not None and self.client.is_connected


class HeartRateServiceSingleton:
    """心率服务单例类"""
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = HeartRateMonitorService()
            return cls._instance


def get_hr_service() -> HeartRateMonitorService:
    """获取心率监测服务单例（线程安全）"""
    return HeartRateServiceSingleton()


def start_heart_rate_monitor() -> None:
    """启动心率监测服务"""
    service = get_hr_service()
    service.start()


def stop_heart_rate_monitor() -> None:
    """停止心率监测服务"""
    service = get_hr_service()
    service.stop()


def get_heart_rate() -> Optional[int]:
    """获取当前心率值"""
    service = get_hr_service()
    return service.get_current_heart_rate()