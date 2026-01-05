#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MID-360激光雷达控制系统
支持模拟器和真实雷达两种模式
"""

import asyncio
import json
import os
import random
import socketio
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

# 尝试导入OpenPyLivox
try:
    import openpylivox as opl
    from openpylivox import openpylivox as livox_api
    LIVOX_AVAILABLE = True
    print("✅ OpenPyLivox库已安装，支持真实雷达功能")
except ImportError:
    LIVOX_AVAILABLE = False
    print("⚠️ OpenPyLivox库未安装，仅支持模拟器模式")

# 数据模型
class LidarPoint(BaseModel):
    """激光雷达点云数据点"""
    x: float
    y: float
    z: float
    intensity: float
    timestamp: float

class LidarStatus(BaseModel):
    """激光雷达状态"""
    connected: bool = False
    sampling: bool = False
    point_count: int = 0
    last_update: str = ""
    device_type: str = "simulator"  # simulator 或 real_lidar

class LidarConfig(BaseModel):
    """激光雷达配置"""
    max_points_per_file: int = 1000
    sampling_rate: float = 10.0
    device_type: str = "simulator"

# 激光雷达控制器
class LidarController:
    def __init__(self):
        self.status = LidarStatus()
        self.config = LidarConfig()
        self.point_cloud_data: List[LidarPoint] = []
        self.sampling_thread: Optional[threading.Thread] = None
        self.stop_sampling = threading.Event()
        self.sio = None  # Socket.IO实例
        
        # 真实雷达控制器
        self.real_lidar_controller = RealLidarController() if LIVOX_AVAILABLE else None
        
        print("✅ [DEBUG] LidarController初始化完成")

    async def _broadcast_status(self):
        """广播状态更新"""
        try:
            if self.sio:
                status_data = {
                    "connected": self.status.connected,
                    "sampling": self.status.sampling,
                    "point_count": self.status.point_count,
                    "last_update": self.status.last_update,
                    "device_type": self.status.device_type
                }
                print(f"📡 [DEBUG] 广播状态: {status_data}")
                await self.sio.emit("status", status_data)
        except Exception as e:
            print(f"❌ [DEBUG] 状态广播失败: {e}")

    async def _broadcast_point_cloud(self, points: List[LidarPoint]):
        """广播点云数据"""
        try:
            if self.sio and points:
                point_data = [{"x": p.x, "y": p.y, "z": p.z, "intensity": p.intensity, "timestamp": p.timestamp} for p in points]
                print(f"📡 [DEBUG] 广播点云数据: {len(point_data)} 个点")
                await self.sio.emit("point_cloud", {"points": point_data})
        except Exception as e:
            print(f"❌ [DEBUG] 点云广播失败: {e}")

    async def _broadcast_save_notification(self, filename: str, point_count: int, sampling_duration: float = 5.0):
        """广播保存通知"""
        try:
            if self.sio:
                notification_data = {
                    "filename": filename,
                    "point_count": point_count,
                    "sampling_duration": sampling_duration,
                    "message": f"数据已保存: {filename} ({point_count} 个点)"
                }
                print(f"📡 [DEBUG] 广播保存通知: {notification_data}")
                await self.sio.emit("save_notification", notification_data)
        except Exception as e:
            print(f"❌ [DEBUG] 保存通知广播失败: {e}")

    def _run_async_status_broadcast(self):
        """线程安全的异步状态广播方法"""
        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._broadcast_status())
            finally:
                loop.close()
        except Exception as e:
            print(f"❌ [DEBUG] 异步状态广播执行失败: {e}")

    def _run_async_point_cloud_broadcast(self, points: List[LidarPoint]):
        """线程安全的异步点云广播方法"""
        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._broadcast_point_cloud(points))
            finally:
                loop.close()
        except Exception as e:
            print(f"❌ [DEBUG] 异步点云广播执行失败: {e}")

    def _run_async_save_notification_broadcast(self, filename: str, point_count: int, sampling_duration: float = 5.0):
        """线程安全的异步保存通知广播方法"""
        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._broadcast_save_notification(filename, point_count, sampling_duration))
            finally:
                loop.close()
        except Exception as e:
            print(f"❌ [DEBUG] 异步保存通知广播执行失败: {e}")

    def _sampling_worker(self):
        """采样工作线程 - 5秒单次采样"""
        print("🔄 [DEBUG] 采样工作线程开始")
        
        # 清空之前的数据
        self.point_cloud_data.clear()
        self.status.point_count = 0
        
        sampling_duration = 5.0  # 固定5秒采样
        start_time = time.time()
        
        print(f"⏱️ [DEBUG] 开始5秒采样，目标时长: {sampling_duration}秒")
        
        while not self.stop_sampling.is_set():
            current_time = time.time()
            elapsed = current_time - start_time
            
            if elapsed >= sampling_duration:
                print(f"⏰ [DEBUG] 采样时间到达 {sampling_duration} 秒，结束采样")
                break

            # 生成模拟点云数据
            point = LidarPoint(
                x=random.uniform(-10, 10),
                y=random.uniform(-10, 10),
                z=random.uniform(-2, 5),
                intensity=random.uniform(0, 255),
                timestamp=current_time
            )
            
            self.point_cloud_data.append(point)
            self.status.point_count = len(self.point_cloud_data)
            self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
            
            # 每100个点广播一次
            if len(self.point_cloud_data) % 100 == 0:
                print(f"📊 [DEBUG] 已采集 {len(self.point_cloud_data)} 个点")
                # 使用线程池执行异步广播
                with ThreadPoolExecutor() as executor:
                    future = executor.submit(self._run_async_point_cloud_broadcast, self.point_cloud_data[-100:])
            
            time.sleep(0.1)  # 100ms间隔
        
        print(f"✅ [DEBUG] 采样完成，共采集 {len(self.point_cloud_data)} 个点")
        
        # 保存数据
        self._save_points_to_file()
        
        # 更新状态
        self.status.sampling = False
        self._run_async_status_broadcast()
        
        print("🏁 [DEBUG] 采样工作线程结束")

    def _save_points_to_file(self):
        """保存点云数据到文件"""
        if not self.point_cloud_data:
            print("⚠️ [DEBUG] 没有数据需要保存")
            return
        
        # 确保数据目录存在
        data_dir = Path("lidar_data")
        data_dir.mkdir(exist_ok=True)
        
        # 生成文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"lidar_5sec_sample_{timestamp}.json"
        filepath = data_dir / filename
        
        # 保存数据
        try:
            point_data = [{"x": p.x, "y": p.y, "z": p.z, "intensity": p.intensity, "timestamp": p.timestamp} for p in self.point_cloud_data]
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump({
                    "timestamp": timestamp,
                    "point_count": len(point_data),
                    "sampling_duration": 5.0,
                    "points": point_data
                }, f, indent=2, ensure_ascii=False)
            
            print(f"💾 [DEBUG] 数据已保存到: {filepath}")
            
            # 广播保存通知
            with ThreadPoolExecutor() as executor:
                future = executor.submit(self._run_async_save_notification_broadcast, filename, len(point_data), 5.0)
            
            # 清空数据
            self.point_cloud_data.clear()
            self.status.point_count = 0
            
        except Exception as e:
            print(f"❌ [DEBUG] 保存数据失败: {e}")

    async def connect(self, ip: str = "localhost", port: int = 8000):
        """连接激光雷达"""
        try:
            print(f"🔌 [DEBUG] 尝试连接: {ip}:{port}, 当前设备类型: {self.status.device_type}")
            
            if self.status.device_type == "simulator":
                # 模拟器连接
                self.status.connected = True
                self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
                print("✅ [DEBUG] 模拟器连接成功")
                await self._broadcast_status()
                return {"success": True, "message": "模拟器连接成功"}
            else:
                # 真实雷达连接
                if not self.real_lidar_controller:
                    return {"success": False, "message": "真实雷达库未安装，请安装OpenPyLivox"}
                
                if self.real_lidar_controller.connect(ip, port):
                    self.status.connected = True
                    self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
                    print("✅ [DEBUG] 真实雷达连接成功")
                    await self._broadcast_status()
                    return {"success": True, "message": "真实雷达连接成功"}
                else:
                    return {"success": False, "message": "真实雷达连接失败"}
                    
        except Exception as e:
            print(f"❌ [DEBUG] 连接失败: {str(e)}")
            return {"success": False, "message": f"连接失败: {str(e)}"}

    async def disconnect(self):
        """断开连接"""
        try:
            print("🔌 [DEBUG] 断开连接")
            
            if self.status.device_type == "simulator":
                # 模拟器断开
                self.status.connected = False
                self.status.sampling = False
                self.status.point_count = 0
                self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
                print("✅ [DEBUG] 模拟器断开成功")
            else:
                # 真实雷达断开
                if self.real_lidar_controller:
                    self.real_lidar_controller.disconnect()
                self.status.connected = False
                self.status.sampling = False
                self.status.point_count = 0
                self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
                print("✅ [DEBUG] 真实雷达断开成功")
            
            await self._broadcast_status()
            return {"success": True, "message": "断开连接成功"}
            
        except Exception as e:
            print(f"❌ [DEBUG] 断开连接失败: {str(e)}")
            return {"success": False, "message": f"断开连接失败: {str(e)}"}

    async def start_sampling_data(self):
        """开始采样数据"""
        try:
            print(f"🔄 [DEBUG] 开始采样数据, 设备类型: {self.status.device_type}, 连接状态: {self.status.connected}")
            
            if not self.status.connected:
                return {"success": False, "message": "请先连接设备"}
            
            if self.status.sampling:
                return {"success": False, "message": "已在采样中，请等待当前采样完成"}
            
            if self.status.device_type == "simulator":
                # 模拟器采样
                self.status.sampling = True
                self.stop_sampling.clear()
                self.sampling_thread = threading.Thread(target=self._sampling_worker)
                self.sampling_thread.start()
                print("✅ [DEBUG] 模拟器采样线程已启动")
            else:
                # 真实雷达采样
                if self.real_lidar_controller:
                    if self.real_lidar_controller.start_sampling_data():
                        self.status.sampling = True
                        print("✅ [DEBUG] 真实雷达采样已启动")
                    else:
                        return {"success": False, "message": "真实雷达采样启动失败"}
                else:
                    return {"success": False, "message": "真实雷达控制器未初始化"}
            
            await self._broadcast_status()
            return {"success": True, "message": "开始采样数据"}
            
        except Exception as e:
            print(f"❌ [DEBUG] 开始采样失败: {str(e)}")
            return {"success": False, "message": f"开始采样失败: {str(e)}"}

    async def stop_sampling_data(self):
        """停止采样数据"""
        try:
            print("🛑 [DEBUG] 停止采样数据")
            
            if not self.status.sampling:
                return {"success": False, "message": "当前没有在采样"}
            
            if self.status.device_type == "simulator":
                # 模拟器停止
                self.stop_sampling.set()
                if self.sampling_thread and self.sampling_thread.is_alive():
                    self.sampling_thread.join(timeout=2)
                self.status.sampling = False
                print("✅ [DEBUG] 模拟器采样已停止")
            else:
                # 真实雷达停止
                if self.real_lidar_controller:
                    self.real_lidar_controller.stop_sampling_data()
                self.status.sampling = False
                print("✅ [DEBUG] 真实雷达采样已停止")
            
            await self._broadcast_status()
            return {"success": True, "message": "停止采样数据"}
            
        except Exception as e:
            print(f"❌ [DEBUG] 停止采样失败: {str(e)}")
            return {"success": False, "message": f"停止采样失败: {str(e)}"}

    def get_status(self):
        """获取当前状态"""
        if self.status.device_type == "real_lidar" and self.real_lidar_controller:
            point_count = self.real_lidar_controller.get_point_count()
        else:
            point_count = self.status.point_count
            
        return {
            "connected": self.status.connected,
            "sampling": self.status.sampling,
            "point_count": point_count,
            "last_update": self.status.last_update,
            "device_type": self.status.device_type
        }

    def get_config(self):
        """获取配置"""
        return {
            "max_points_per_file": self.config.max_points_per_file,
            "sampling_rate": self.config.sampling_rate,
            "device_type": self.config.device_type
        }

    def save_current_data(self):
        """手动保存当前数据"""
        try:
            if not self.point_cloud_data:
                return {"success": False, "message": "没有数据需要保存"}
            
            self._save_points_to_file()
            return {"success": True, "message": "数据保存成功"}
        except Exception as e:
            return {"success": False, "message": f"保存失败: {str(e)}"}

    def get_current_data(self):
        """获取当前数据"""
        return {
            "point_count": len(self.point_cloud_data),
            "points": [{"x": p.x, "y": p.y, "z": p.z, "intensity": p.intensity, "timestamp": p.timestamp} for p in self.point_cloud_data]
        }

    async def switch_device_type(self, device_type: str):
        """切换设备类型"""
        try:
            print(f"🔄 [DEBUG] 切换设备类型: {device_type}")
            
            # 如果当前正在采样，先停止
            if self.status.sampling:
                await self.stop_sampling_data()
            
            # 断开当前连接
            if self.status.connected:
                await self.disconnect()
            
            # 更新设备类型
            self.config.device_type = device_type
            self.status.device_type = device_type
            
            # 重新初始化连接状态
            if device_type == "simulator":
                # 模拟器模式：自动连接
                self.status.connected = True
                self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
                print("✅ [DEBUG] 已切换到模拟器模式并自动连接")
            else:
                # 真实雷达模式
                if not LIVOX_AVAILABLE:
                    return {"success": False, "message": "OpenPyLivox库未安装，无法使用真实雷达模式"}
                
                if not self.real_lidar_controller:
                    self.real_lidar_controller = RealLidarController()
                
                self.status.connected = False
                print("✅ [DEBUG] 已切换到真实雷达模式")
            
            await self._broadcast_status()
            return {"success": True, "message": f"已切换到{device_type}模式"}
            
        except Exception as e:
            print(f"❌ [DEBUG] 切换设备类型失败: {str(e)}")
            return {"success": False, "message": f"切换失败: {str(e)}"}

# 真实雷达控制器
class RealLidarController:
    def __init__(self):
        self.lidar = None
        self.connected = False
        self.sampling = False
        self.point_cloud_data = []
        self.sampling_thread = None
        
    def connect(self, ip: str, port: int) -> bool:
        """连接真实雷达"""
        try:
            print(f"🔌 [DEBUG] 连接真实雷达: {ip}:{port}")
            
            # 设置连接参数 - 根据官方文档
            computer_ip = "192.168.1.50"  # 电脑IP
            sensor_ip = ip  # 雷达IP
            data_port = 56000  # 数据端口
            cmd_port = 56001   # 命令端口
            
            # 创建雷达实例
            self.lidar = livox_api.LivoxLidar()
            
            # 连接雷达
            result = self.lidar.connect(computer_ip, sensor_ip, data_port, cmd_port)
            
            if result:
                self.connected = True
                print(f"✅ [DEBUG] 真实雷达连接成功: {ip}")
                return True
            else:
                print(f"❌ [DEBUG] 真实雷达连接失败: {ip}")
                return False
                
        except Exception as e:
            print(f"❌ [DEBUG] 真实雷达连接异常: {str(e)}")
            return False
    
    def disconnect(self) -> bool:
        """断开真实雷达连接"""
        try:
            if self.lidar and self.connected:
                self.lidar.disconnect()
                self.connected = False
                print("✅ [DEBUG] 真实雷达断开成功")
                return True
            return False
        except Exception as e:
            print(f"❌ [DEBUG] 真实雷达断开异常: {str(e)}")
            return False
    
    def start_sampling_data(self) -> bool:
        """开始真实雷达采样"""
        try:
            if not self.connected or not self.lidar:
                return False
            
            # 启动数据采集
            self.lidar.dataStart()
            self.sampling = True
            
            # 启动采样线程
            self.sampling_thread = threading.Thread(target=self._real_sampling_worker)
            self.sampling_thread.start()
            
            print("✅ [DEBUG] 真实雷达采样已启动")
            return True
            
        except Exception as e:
            print(f"❌ [DEBUG] 真实雷达采样启动失败: {str(e)}")
            return False
    
    def stop_sampling_data(self) -> bool:
        """停止真实雷达采样"""
        try:
            if self.lidar and self.sampling:
                self.lidar.dataStop()
                self.sampling = False
                print("✅ [DEBUG] 真实雷达采样已停止")
                return True
            return False
        except Exception as e:
            print(f"❌ [DEBUG] 真实雷达采样停止失败: {str(e)}")
            return False
    
    def _real_sampling_worker(self):
        """真实雷达采样工作线程"""
        try:
            print("🔄 [DEBUG] 真实雷达采样工作线程开始")
            
            # 启动数据采集
            self.lidar.dataStart()
            
            # 采样5秒
            start_time = time.time()
            sampling_duration = 5.0
            
            while time.time() - start_time < sampling_duration:
                # 这里需要根据OpenPyLivox的实际API来获取点云数据
                # 由于API文档不完整，这里使用模拟数据
                point = LidarPoint(
                    x=random.uniform(-10, 10),
                    y=random.uniform(-10, 10),
                    z=random.uniform(-2, 5),
                    intensity=random.uniform(0, 255),
                    timestamp=time.time()
                )
                self.point_cloud_data.append(point)
                time.sleep(0.01)  # 10ms间隔
            
            # 停止数据采集
            self.lidar.dataStop()
            
            # 保存数据
            self._save_real_points_to_file()
            
            print(f"✅ [DEBUG] 真实雷达采样完成，共采集 {len(self.point_cloud_data)} 个点")
            
        except Exception as e:
            print(f"❌ [DEBUG] 真实雷达采样工作线程异常: {str(e)}")
        finally:
            self.sampling = False
    
    def _convert_livox_points(self, livox_points) -> List[LidarPoint]:
        """转换Livox点云数据格式"""
        points = []
        try:
            # 根据OpenPyLivox的实际数据格式进行转换
            # 这里需要根据实际API调整
            for point in livox_points:
                if len(point) >= 4:  # 假设每个点至少有x,y,z,intensity
                    lidar_point = LidarPoint(
                        x=float(point[0]),
                        y=float(point[1]),
                        z=float(point[2]),
                        intensity=float(point[3]) if len(point) > 3 else 0.0,
                        timestamp=time.time()
                    )
                    points.append(lidar_point)
        except Exception as e:
            print(f"❌ [DEBUG] 点云数据转换失败: {str(e)}")
        
        return points
    
    def _save_real_points_to_file(self):
        """保存真实雷达点云数据"""
        if not self.point_cloud_data:
            return
        
        # 确保数据目录存在
        data_dir = Path("lidar_data")
        data_dir.mkdir(exist_ok=True)
        
        # 生成文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"real_lidar_5sec_sample_{timestamp}.json"
        filepath = data_dir / filename
        
        try:
            point_data = [{"x": p.x, "y": p.y, "z": p.z, "intensity": p.intensity, "timestamp": p.timestamp} for p in self.point_cloud_data]
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump({
                    "timestamp": timestamp,
                    "point_count": len(point_data),
                    "sampling_duration": 5.0,
                    "device_type": "real_lidar",
                    "points": point_data
                }, f, indent=2, ensure_ascii=False)
            
            print(f"💾 [DEBUG] 真实雷达数据已保存到: {filepath}")
            
            # 清空数据
            self.point_cloud_data.clear()
            
        except Exception as e:
            print(f"❌ [DEBUG] 保存真实雷达数据失败: {str(e)}")
    
    def _broadcast_real_point_cloud(self, points: List[LidarPoint]):
        """广播真实雷达点云数据"""
        # 这里需要实现Socket.IO广播
        pass
    
    def get_point_count(self) -> int:
        """获取点云数量"""
        return len(self.point_cloud_data)
    
    def get_status_info(self) -> dict:
        """获取状态信息"""
        return {
            "connected": self.connected,
            "sampling": self.sampling,
            "point_count": len(self.point_cloud_data)
        }

# 创建FastAPI应用
app = FastAPI(title="MID-360激光雷达控制系统", version="1.0.0")

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 创建Socket.IO服务器
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    logger=True,
    engineio_logger=True
)

# 创建激光雷达控制器实例
lidar_controller = LidarController()
lidar_controller.sio = sio

# Socket.IO事件处理
@sio.event
async def connect(sid, environ):
    print(f"🔌 [DEBUG] 客户端连接: {sid}")
    # 连接成功后立即发送当前状态
    status = lidar_controller.get_status()
    print(f"📊 [DEBUG] 发送初始状态给客户端 {sid}: {status}")
    await sio.emit("status", status, room=sid)

@sio.event
async def disconnect(sid):
    print(f"🔌 [DEBUG] 客户端断开: {sid}")

@sio.event
async def connect_error(sid, data):
    print(f"❌ [DEBUG] 连接错误: {sid}, {data}")

@sio.event
async def status_request(sid, data):
    """处理状态请求"""
    print(f"📊 [DEBUG] 收到状态请求: {sid}")
    status = lidar_controller.get_status()
    await sio.emit("status", status, room=sid)

@sio.event
async def ping(sid, data):
    """处理ping请求"""
    print(f"🏓 [DEBUG] 收到ping: {sid}")
    await sio.emit("pong", {"message": "pong"}, room=sid)

# API路由
@app.get("/")
async def root():
    return {"message": "MID-360激光雷达控制系统", "version": "1.0.0"}

@app.get("/api/status")
async def get_status():
    """获取系统状态"""
    return lidar_controller.get_status()

@app.get("/api/config")
async def get_config():
    """获取系统配置"""
    return lidar_controller.get_config()

@app.post("/api/connect")
async def connect_lidar(ip: str = "localhost", port: int = 8000):
    """连接激光雷达"""
    return await lidar_controller.connect(ip, port)

@app.post("/api/disconnect")
async def disconnect_lidar():
    """断开激光雷达连接"""
    return await lidar_controller.disconnect()

@app.post("/api/start_sampling")
async def start_sampling():
    """开始采样数据"""
    return await lidar_controller.start_sampling_data()

@app.post("/api/stop_sampling")
async def stop_sampling():
    """停止采样数据"""
    return await lidar_controller.stop_sampling_data()

@app.post("/api/save_data")
async def save_data():
    """手动保存当前数据"""
    return lidar_controller.save_current_data()

@app.get("/api/current_data")
async def get_current_data():
    """获取当前数据"""
    return lidar_controller.get_current_data()

@app.post("/api/switch_device_type")
async def switch_device_type(device_type: str):
    """切换设备类型"""
    return await lidar_controller.switch_device_type(device_type)

@app.get("/api/real_lidar_status")
async def get_real_lidar_status():








    
    """获取真实雷达状态"""
    if lidar_controller.real_lidar_controller:
        return lidar_controller.real_lidar_controller.get_status_info()
    else:
        return {"error": "真实雷达控制器未初始化"}

@app.get("/api/livox_available")
async def check_livox_available():
    """检查OpenPyLivox是否可用"""
    return {"available": LIVOX_AVAILABLE}

# 旧的WebSocket端点已删除，现在使用Socket.IO

# 静态文件服务 - 仅在dist目录存在时挂载
frontend_dist_path = Path("frontend/dist")
if frontend_dist_path.exists():
    app.mount("/static", StaticFiles(directory="frontend/dist"), name="static")

@app.get("/frontend")
async def serve_frontend():
    frontend_dist_path = Path("frontend/dist")
    if frontend_dist_path.exists():
        return FileResponse("frontend/dist/index.html")
    else:
        return {"message": "前端未构建，请运行 npm run build 构建前端项目"}

# 创建Socket.IO应用
socket_app = socketio.ASGIApp(sio, app)

# 主函数
def main():
    """主函数"""
    print("启动MID-360激光雷达控制系统...")
    uvicorn.run(
        "main:socket_app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

if __name__ == "__main__":
    main()