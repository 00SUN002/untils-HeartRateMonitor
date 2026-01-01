import asyncio
import platform
import sys
import logging
import threading
from typing import Optional, List, Dict, Any
from bleak import BleakScanner, BleakClient, BLEDevice
from bleak.backends.scanner import AdvertisementData

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)
logger = logging.getLogger("HeartRateMonitor")

# 蓝牙UUID常量
HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HEART_RATE_MEASUREMENT_UUID = "00002a37-0000-1000-8000-00805f9b34fb"


class HeartRateMonitorService:
    """心率监测服务类，负责蓝牙心率设备的连接和数据处理"""
    
    def __init__(self):
        self.is_running = False
        self.client: Optional[BleakClient] = None
        self.scanner: Optional[BleakScanner] = None
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.discovered_devices: List[Dict[str, Any]] = []
        self.heart_rate_value: Optional[int] = None
        self._connect_lock = threading.Lock()
        self._stop_event = threading.Event()
        
    def start(self) -> None:
        """启动心率监测服务"""
        if self.is_running:
            logger.warning("心率监测服务已在运行中")
            return
            
        self.is_running = True
        self._stop_event.clear()
        self.loop = asyncio.new_event_loop()
        thread = threading.Thread(
            target=self.run_async_tasks, 
            daemon=True,
            name="HeartRateMonitor-Thread"
        )
        thread.start()
        logger.info("心率监测服务已启动")

    def stop(self) -> None:
        """停止心率监测服务并释放资源"""
        if not self.is_running:
            return
            
        self.is_running = False
        self._stop_event.set()
        
        if self.loop and self.loop.is_running():
            # 安全停止BLE连接和扫描
            future = asyncio.run_coroutine_threadsafe(
                self._safe_disconnect(), 
                self.loop
            )
            try:
                future.result(timeout=5)  # 等待5秒完成断开
            except (TimeoutError, asyncio.TimeoutError):
                logger.warning("断开连接超时，强制停止")
        
        logger.info("心率监测服务已停止")
    
    async def _safe_disconnect(self) -> None:
        """安全断开BLE连接"""
        try:
            if self.client and self.client.is_connected:
                await self.client.stop_notify(HEART_RATE_MEASUREMENT_UUID)
                await self.client.disconnect()
                logger.info("BLE连接已断开")
                
            if self.scanner:
                await self.scanner.stop()
        except Exception as e:
            logger.error(f"断开连接时出错: {str(e)}")
        finally:
            self.client = None
            self.scanner = None

    def run_async_tasks(self) -> None:
        """运行异步任务的线程函数"""
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._monitor_heart_rate())
        except Exception as e:
            logger.error(f"异步任务运行出错: {str(e)}")
        finally:
            if self.loop.is_running():
                self.loop.stop()
            self.loop.close()

    async def _monitor_heart_rate(self) -> None:
        """持续监测心率"""
        retry_count = 0
        max_retries = 3
        
        while self.is_running and not self._stop_event.is_set():
            try:
                await self._scan_and_connect()
                retry_count = 0  # 连接成功重置重试计数
                
                # 保持连接，直到发生错误或停止
                while (self.is_running and self.client and 
                       self.client.is_connected):
                    await asyncio.sleep(1)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"心率监测出错: {str(e)}")
                retry_count += 1
                
                if retry_count >= max_retries:
                    logger.error("达到最大重试次数，停止服务")
                    self.is_running = False
                    break
                    
                # 指数退避重试
                wait_time = min(5 * (2 ** retry_count), 30)
                logger.info(f"{wait_time}秒后重试...")
                await asyncio.sleep(wait_time)

    async def _scan_and_connect(self) -> None:
        """扫描并连接设备"""
        logger.info("开始扫描BLE设备...")
        self.discovered_devices.clear()
        
        try:
            self.scanner = BleakScanner(self._device_discovered)
            await self.scanner.start()
            
            # 扫描10秒或直到找到心率设备
            for _ in range(20):  # 每0.5秒检查一次，总共10秒
                if self._stop_event.is_set():
                    await self.scanner.stop()
                    return
                    
                # 检查是否已发现心率设备
                heart_rate_devices = [
                    d for d in self.discovered_devices 
                    if HEART_RATE_SERVICE_UUID.lower() in 
                       [s.lower() for s in d.get('services', [])]
                ]
                
                if heart_rate_devices:
                    await self.scanner.stop()
                    await self._connect_to_heart_rate_device()
                    return
                    
                await asyncio.sleep(0.5)
                
            await self.scanner.stop()
            
            if not self.discovered_devices:
                logger.warning("未发现任何BLE设备")
            else:
                logger.warning("未找到支持心率服务的设备")
                
        except Exception as e:
            logger.error(f"扫描设备时出错: {str(e)}")
            if self.scanner:
                await self.scanner.stop()

    def _device_discovered(self, device: BLEDevice, 
                          advertisement_data: AdvertisementData) -> None:
        """设备发现回调"""
        try:
            device_info = {
                "name": device.name or "Unknown",
                "address": device.address,
                "rssi": advertisement_data.rssi,
                "services": list(advertisement_data.service_uuids),
                "manufacturer_data": advertisement_data.manufacturer_data
            }
            
            # 避免重复添加
            if not any(d['address'] == device.address 
                      for d in self.discovered_devices):
                self.discovered_devices.append(device_info)
                logger.info(f"发现设备: {device_info['name']} ({device.address})")
                
                # 如果是心率设备，立即记录
                if HEART_RATE_SERVICE_UUID.lower() in [
                    s.lower() for s in device_info['services']
                ]:
                    logger.info(f"发现心率设备: {device.name} ({device.address})")
                    
        except Exception as e:
            logger.error(f"处理设备信息时出错: {str(e)}")

    async def _connect_to_heart_rate_device(self) -> None:
        """尝试连接心率设备"""
        with self._connect_lock:  # 防止多次同时连接
            try:
                # 筛选心率设备并按信号强度排序
                heart_rate_devices = [
                    d for d in self.discovered_devices 
                    if HEART_RATE_SERVICE_UUID.lower() in 
                       [s.lower() for s in d.get('services', [])]
                ]
                
                if not heart_rate_devices:
                    logger.warning("未找到支持心率服务的设备")
                    return
                    
                # 选择信号最好的设备
                best_device = sorted(
                    heart_rate_devices, 
                    key=lambda d: d['rssi'], 
                    reverse=True
                )[0]
                device_address = best_device['address']
                
                logger.info(f"尝试连接设备: {best_device['name']} ({device_address})")
                
                # 创建并连接客户端
                self.client = BleakClient(device_address)
                await self.client.connect(timeout=15.0)
                
                logger.info(f"已连接到设备: {best_device['name']}")
                
                # 订阅心率数据
                await self.client.start_notify(
                    HEART_RATE_MEASUREMENT_UUID,
                    self._heart_rate_handler
                )
                
                logger.info("心率监测已启动")
                
            except asyncio.TimeoutError:
                logger.error("连接设备超时")
            except Exception as e:
                logger.error(f"连接设备时出错: {str(e)}")
                if self.client:
                    await self.client.disconnect()
                self.client = None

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
                self.heart_rate_value = heart_rate
                logger.debug(f"收到心率数据: {heart_rate} BPM")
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


# 单例实例
_hr_service_instance = None

def get_hr_service() -> HeartRateMonitorService:
    """获取心率监测服务单例"""
    global _hr_service_instance
    if _hr_service_instance is None:
        _hr_service_instance = HeartRateMonitorService()
    return _hr_service_instance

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

if platform.system() == "Windows":
    try:
        from asyncio import ProactorEventLoop
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except ImportError:
        pass