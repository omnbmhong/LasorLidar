#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Livox SDK2 模拟器
基于官方示例代码结构和数据格式
参考: livox_development/Livox-SDK2/samples/livox_lidar_quick_start/main.cpp
"""

import json
import time
import threading
import random
import math
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass
from pathlib import Path

@dataclass
class LivoxLidarInfo:
    """雷达设备信息"""
    dev_type: int = 9  # kLivoxLidarTypeMid360
    sn: str = "MID360_SIMULATOR"
    lidar_ip: str = "192.168.1.135"

@dataclass
class LivoxLidarEthernetPacket:
    """以太网数据包"""
    dot_num: int = 0
    data_type: int = 0
    length: int = 0
    frame_cnt: int = 0
    data: List[float] = None

@dataclass
class LivoxLidarCartesianHighRawPoint:
    """高精度笛卡尔坐标点"""
    x: int  # 毫米
    y: int  # 毫米
    z: int  # 毫米
    reflectivity: int  # 反射强度

@dataclass
class LivoxLidarCartesianLowRawPoint:
    """低精度笛卡尔坐标点"""
    x: int  # 毫米
    y: int  # 毫米
    z: int  # 毫米
    reflectivity: int  # 反射强度

class LivoxSDK2Simulator:
    """Livox SDK2 模拟器"""
    
    # 数据类型常量 (基于官方定义)
    kLivoxLidarCartesianCoordinateHighData = 0
    kLivoxLidarCartesianCoordinateLowData = 1
    kLivoxLidarSphericalCoordinateData = 2
    
    # 设备类型常量
    kLivoxLidarTypeMid360 = 9
    
    # 工作模式常量
    kLivoxLidarNormal = 0
    
    def __init__(self, config_path: str = None):
        """初始化模拟器"""
        self.config_path = config_path or "livox_development/Livox-SDK2/samples/livox_lidar_quick_start/mid360_config.json"
        self.initialized = False
        self.started = False
        self.connected = False
        self.sampling = False
        
        # 回调函数
        self.point_cloud_callback: Optional[Callable] = None
        self.imu_data_callback: Optional[Callable] = None
        self.info_change_callback: Optional[Callable] = None
        
        # 设备信息
        self.lidar_info = LivoxLidarInfo()
        
        # 采样线程
        self.sampling_thread: Optional[threading.Thread] = None
        self.stop_sampling_event = threading.Event()
        
        # 点云数据
        self.point_cloud_data: List[List[float]] = []
        self.data_lock = threading.Lock()
        
        print("✅ [SIMULATOR] Livox SDK2 模拟器初始化完成")
    
    def init_sdk(self, config_path: str = None) -> bool:
        """初始化 SDK (基于官方 API)"""
        try:
            if config_path:
                self.config_path = config_path
            
            # 加载配置文件
            if not self._load_config():
                print("❌ [SIMULATOR] 配置文件加载失败")
                return False
            
            self.initialized = True
            print("✅ [SIMULATOR] SDK 初始化成功")
            return True
            
        except Exception as e:
            print(f"❌ [SIMULATOR] SDK 初始化失败: {e}")
            return False
    
    def start_sdk(self) -> bool:
        """启动 SDK (基于官方 API)"""
        try:
            if not self.initialized:
                print("❌ [SIMULATOR] SDK 未初始化")
                return False
            
            self.started = True
            print("✅ [SIMULATOR] SDK 启动成功")
            return True
            
        except Exception as e:
            print(f"❌ [SIMULATOR] SDK 启动失败: {e}")
            return False
    
    def uninit_sdk(self):
        """反初始化 SDK (基于官方 API)"""
        try:
            self.stop_sampling()
            self.started = False
            self.initialized = False
            self.connected = False
            print("✅ [SIMULATOR] SDK 反初始化完成")
            
        except Exception as e:
            print(f"❌ [SIMULATOR] SDK 反初始化失败: {e}")
    
    def set_point_cloud_callback(self, callback: Callable, client_data=None):
        """设置点云数据回调 (基于官方 API)"""
        self.point_cloud_callback = callback
        print("✅ [SIMULATOR] 点云数据回调设置成功")
    
    def set_imu_data_callback(self, callback: Callable, client_data=None):
        """设置 IMU 数据回调 (基于官方 API)"""
        self.imu_data_callback = callback
        print("✅ [SIMULATOR] IMU 数据回调设置成功")
    
    def set_info_change_callback(self, callback: Callable, client_data=None):
        """设置设备信息变化回调 (基于官方 API)"""
        self.info_change_callback = callback
        print("✅ [SIMULATOR] 设备信息变化回调设置成功")
    
    def set_work_mode(self, handle: int, work_mode: int, callback: Callable = None, client_data=None):
        """设置工作模式 (基于官方 API)"""
        try:
            print(f"✅ [SIMULATOR] 设置工作模式: handle={handle}, mode={work_mode}")
            if callback:
                # 模拟异步回调
                threading.Timer(0.1, lambda: callback(0, handle, None, client_data)).start()
            return True
        except Exception as e:
            print(f"❌ [SIMULATOR] 设置工作模式失败: {e}")
            return False
    
    def start_sampling(self):
        """开始采样"""
        try:
            if self.sampling:
                print("⚠️ [SIMULATOR] 已在采样中")
                return False
            
            self.sampling = True
            self.stop_sampling_event.clear()
            
            # 启动采样线程
            self.sampling_thread = threading.Thread(target=self._sampling_worker)
            self.sampling_thread.start()
            
            print("✅ [SIMULATOR] 开始采样")
            return True
            
        except Exception as e:
            print(f"❌ [SIMULATOR] 开始采样失败: {e}")
            return False
    
    def stop_sampling(self):
        """停止采样"""
        try:
            if not self.sampling:
                print("⚠️ [SIMULATOR] 未在采样中")
                return False
            
            self.sampling = False
            self.stop_sampling_event.set()
            
            if self.sampling_thread and self.sampling_thread.is_alive():
                self.sampling_thread.join(timeout=2)
            
            print("✅ [SIMULATOR] 停止采样")
            return True
            
        except Exception as e:
            print(f"❌ [SIMULATOR] 停止采样失败: {e}")
            return False
    
    def get_point_cloud_data(self) -> List[List[float]]:
        """获取点云数据"""
        with self.data_lock:
            return self.point_cloud_data.copy()
    
    def get_point_count(self) -> int:
        """获取点云数量"""
        with self.data_lock:
            return len(self.point_cloud_data)
    
    def clear_point_cloud_data(self):
        """清空点云数据"""
        with self.data_lock:
            self.point_cloud_data.clear()
    
    def _load_config(self) -> bool:
        """加载配置文件"""
        try:
            config_file = Path(self.config_path)
            if not config_file.exists():
                print(f"⚠️ [SIMULATOR] 配置文件不存在: {self.config_path}")
                return False
            
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            print(f"✅ [SIMULATOR] 配置文件加载成功: {self.config_path}")
            return True
            
        except Exception as e:
            print(f"❌ [SIMULATOR] 配置文件加载失败: {e}")
            return False
    
    def _sampling_worker(self):
        """采样工作线程 (基于官方示例)"""
        try:
            print("🔄 [SIMULATOR] 采样工作线程开始")
            
            frame_counter = 0
            start_time = time.time()
            
            while not self.stop_sampling_event.is_set():
                current_time = time.time()
                
                # 生成点云数据 (基于官方示例的数据格式)
                points = self._generate_point_cloud_data()
                
                if points:
                    # 创建数据包 (基于官方示例)
                    packet = LivoxLidarEthernetPacket(
                        dot_num=len(points),
                        data_type=self.kLivoxLidarCartesianCoordinateHighData,
                        length=len(points) * 16,  # 每个点16字节
                        frame_cnt=frame_counter,
                        data=points
                    )
                    
                    # 调用点云回调 (基于官方示例)
                    if self.point_cloud_callback:
                        self.point_cloud_callback(0, self.kLivoxLidarTypeMid360, packet, None)
                    
                    # 保存数据
                    with self.data_lock:
                        self.point_cloud_data.extend(points)
                    
                    frame_counter += 1
                
                # 模拟设备信息变化回调 (基于官方示例)
                if frame_counter == 1 and self.info_change_callback:
                    self.info_change_callback(0, self.lidar_info, None)
                    self.connected = True
                
                time.sleep(0.1)  # 100ms 间隔
            
            print("✅ [SIMULATOR] 采样工作线程结束")
            
        except Exception as e:
            print(f"❌ [SIMULATOR] 采样工作线程异常: {e}")
        finally:
            self.sampling = False
    
    def _generate_point_cloud_data(self) -> List[List[float]]:
        """生成点云数据 (基于官方示例的数据格式)"""
        points = []
        
        # 生成模拟的点云数据
        for _ in range(random.randint(100, 500)):  # 每帧100-500个点
            # 生成球面坐标
            theta = random.uniform(0, 2 * math.pi)  # 方位角
            phi = random.uniform(0, math.pi)        # 仰角
            r = random.uniform(1, 50)               # 距离 (米)
            
            # 转换为笛卡尔坐标 (毫米)
            x = int(r * math.sin(phi) * math.cos(theta) * 1000)
            y = int(r * math.sin(phi) * math.sin(theta) * 1000)
            z = int(r * math.cos(phi) * 1000)
            reflectivity = random.randint(0, 255)
            
            # 转换为米并添加强度
            point = [
                x / 1000.0,  # x (米)
                y / 1000.0,  # y (米)
                z / 1000.0,  # z (米)
                reflectivity / 255.0  # 强度 (0-1)
            ]
            points.append(point)
        
        return points

# 全局模拟器实例
_simulator_instance = None

def get_simulator() -> LivoxSDK2Simulator:
    """获取模拟器实例"""
    global _simulator_instance
    if _simulator_instance is None:
        _simulator_instance = LivoxSDK2Simulator()
    return _simulator_instance

# 模拟官方 API 函数
def LivoxLidarSdkInit(config_path: str) -> bool:
    """初始化 SDK (模拟官方 API)"""
    simulator = get_simulator()
    return simulator.init_sdk(config_path)

def LivoxLidarSdkStart() -> bool:
    """启动 SDK (模拟官方 API)"""
    simulator = get_simulator()
    return simulator.start_sdk()

def LivoxLidarSdkUninit():
    """反初始化 SDK (模拟官方 API)"""
    simulator = get_simulator()
    simulator.uninit_sdk()

def SetLivoxLidarPointCloudCallBack(callback: Callable, client_data=None):
    """设置点云数据回调 (模拟官方 API)"""
    simulator = get_simulator()
    simulator.set_point_cloud_callback(callback, client_data)

def SetLivoxLidarImuDataCallback(callback: Callable, client_data=None):
    """设置 IMU 数据回调 (模拟官方 API)"""
    simulator = get_simulator()
    simulator.set_imu_data_callback(callback, client_data)

def SetLivoxLidarInfoChangeCallback(callback: Callable, client_data=None):
    """设置设备信息变化回调 (模拟官方 API)"""
    simulator = get_simulator()
    simulator.set_info_change_callback(callback, client_data)

def SetLivoxLidarWorkMode(handle: int, work_mode: int, callback: Callable = None, client_data=None):
    """设置工作模式 (模拟官方 API)"""
    simulator = get_simulator()
    return simulator.set_work_mode(handle, work_mode, callback, client_data)

# 测试函数
def test_simulator():
    """测试模拟器"""
    print("🧪 [TEST] 开始测试 Livox SDK2 模拟器")
    
    # 点云数据回调
    def point_cloud_callback(handle, dev_type, data, client_data):
        if data:
            print(f"📡 [CALLBACK] 点云数据: handle={handle}, 点数={data.dot_num}, 类型={data.data_type}")
    
    # 设备信息变化回调
    def info_change_callback(handle, info, client_data):
        if info:
            print(f"📱 [CALLBACK] 设备信息: handle={handle}, SN={info.sn}, IP={info.lidar_ip}")
    
    # 初始化 SDK
    if not LivoxLidarSdkInit("livox_development/Livox-SDK2/samples/livox_lidar_quick_start/mid360_config.json"):
        print("❌ [TEST] SDK 初始化失败")
        return False
    
    # 设置回调
    SetLivoxLidarPointCloudCallBack(point_cloud_callback)
    SetLivoxLidarInfoChangeCallback(info_change_callback)
    
    # 启动 SDK
    if not LivoxLidarSdkStart():
        print("❌ [TEST] SDK 启动失败")
        return False
    
    # 开始采样
    simulator = get_simulator()
    if not simulator.start_sampling():
        print("❌ [TEST] 开始采样失败")
        return False
    
    # 等待采样
    print("⏱️ [TEST] 等待5秒采样...")
    time.sleep(5)
    
    # 停止采样
    simulator.stop_sampling()
    
    # 获取数据
    point_count = simulator.get_point_count()
    print(f"📊 [TEST] 采样完成，共采集 {point_count} 个点")
    
    # 清理
    LivoxLidarSdkUninit()
    
    print("✅ [TEST] 测试完成")
    return True

if __name__ == "__main__":
    test_simulator()
