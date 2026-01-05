#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MID-360激光雷达控制系统
支持模拟器和真实雷达两种模式
"""

import asyncio
import ctypes
import json
import logging
import math
import os
import random
import socketio
import threading
import time
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from starlette.middleware.base import BaseHTTPMiddleware

# ============================================================================
# 真实雷达库导入 - 已切换到Livox官方SDK2方案
# ============================================================================
# 使用Livox官方SDK2的Python包装类
try:
    from livox_sdk2_wrapper import LivoxSDK2Wrapper
    LIVOX_AVAILABLE = True
    print("✅ Livox SDK2包装类已加载，支持真实雷达功能")
except ImportError as e:
    LIVOX_AVAILABLE = False
    print(f"⚠️ Livox SDK2包装类未找到: {e}")
    print("   请确保 livox_sdk2_wrapper.py 文件存在")

# 数据模型 - 使用dataclass替代pydantic
@dataclass
class LidarPoint:
    """激光雷达点云数据点"""
    x: float
    y: float
    z: float
    intensity: float
    timestamp: float

    def to_dict(self):
        """转换为字典"""
        return {
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "intensity": self.intensity,
            "timestamp": self.timestamp
        }

@dataclass
class LidarStatus:
    """激光雷达状态"""
    connected: bool = False
    sampling: bool = False
    point_count: int = 0
    last_update: str = ""
    device_type: str = "simulator"  # simulator 或 real_lidar

    def to_dict(self):
        """转换为字典"""
        return {
            "connected": self.connected,
            "sampling": self.sampling,
            "point_count": self.point_count,
            "last_update": self.last_update,
            "device_type": self.device_type
        }

@dataclass
class LidarConfig:
    """激光雷达配置"""
    max_points_per_file: int = 1000
    sampling_rate: float = 10.0
    device_type: str = "simulator"
    
    def to_dict(self):
        """转换为字典"""
        return {
            "max_points_per_file": self.max_points_per_file,
            "sampling_rate": self.sampling_rate,
            "device_type": self.device_type
        }

# 激光雷达控制器
class LidarController:
    def __init__(self):
        self.status = LidarStatus()
        self.config = LidarConfig()
        self.point_cloud_data: List[LidarPoint] = []
        self.sampling_thread: Optional[threading.Thread] = None
        self.stop_sampling = threading.Event()
        self.sio = None  # Socket.IO实例
        
        # 模拟器点数配置
        self.simulator_point_count = 100  # 默认100个点
        
        # 真实雷达控制器
        self.real_lidar_controller = RealLidarController(sio=self.sio) if LIVOX_AVAILABLE else None
        # 设置父控制器引用，用于状态同步
        if self.real_lidar_controller:
            self.real_lidar_controller._parent_controller = self
        # 设置父控制器引用，用于状态同步
        if self.real_lidar_controller:
            self.real_lidar_controller._parent_controller = self
        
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

    def _generate_box_surface_points(self, n_points: int) -> List[LidarPoint]:
        """
        生成长方体表面的随机点
        
        长方体参数：
        - 起始点：(1, 1, 1)
        - 方向向量：(1, 1, 0) - 长方体的中轴方向
        - 短边1：3米
        - 短边2：4米
        - 长边（高）：15米
        """
        # 长方体参数
        start_point = np.array([1.0, 1.0, 1.0])  # 起始点
        direction = np.array([1.0, 1.0, 0.0])  # 方向向量
        direction = direction / np.linalg.norm(direction)  # 归一化
        
        # 长方体的尺寸
        short_edge1 = 3.0  # 米
        short_edge2 = 4.0  # 米
        long_edge = 15.0   # 米（高）
        
        # 计算垂直于方向向量的两个正交向量
        # 首先找到一个与direction垂直的向量
        if abs(direction[2]) < 0.9:
            v1 = np.cross(direction, np.array([0, 0, 1]))
        else:
            v1 = np.cross(direction, np.array([1, 0, 0]))
        v1 = v1 / np.linalg.norm(v1)  # 归一化
        v2 = np.cross(direction, v1)  # 第二个垂直向量
        v2 = v2 / np.linalg.norm(v2)  # 归一化
        
        points = []
        current_time = time.time()
        
        # 长方体的6个面
        # 面1和面2：垂直于direction的两个端面
        # 面3-6：四个侧面
        
        # 计算长方体的中心点
        center = start_point + direction * (long_edge / 2)
        
        # 生成N个点，均匀分布在6个面上
        points_per_face = n_points // 6
        remaining_points = n_points % 6
        
        for face_idx in range(6):
            face_points = points_per_face + (1 if face_idx < remaining_points else 0)
            
            for _ in range(face_points):
                if face_idx == 0:  # 端面1（起始端）
                    # 在垂直于direction的平面上随机生成点
                    u = random.uniform(-short_edge1/2, short_edge1/2)
                    v = random.uniform(-short_edge2/2, short_edge2/2)
                    point_3d = start_point + u * v1 + v * v2
                    
                elif face_idx == 1:  # 端面2（结束端）
                    # 在垂直于direction的平面上随机生成点
                    u = random.uniform(-short_edge1/2, short_edge1/2)
                    v = random.uniform(-short_edge2/2, short_edge2/2)
                    end_point = start_point + direction * long_edge
                    point_3d = end_point + u * v1 + v * v2
                    
                elif face_idx == 2:  # 侧面1（v1方向）
                    # 沿着direction和v2方向生成点
                    t = random.uniform(0, long_edge)
                    v = random.uniform(-short_edge2/2, short_edge2/2)
                    point_3d = start_point + direction * t + v * v2 + (short_edge1/2) * v1
                    
                elif face_idx == 3:  # 侧面2（-v1方向）
                    t = random.uniform(0, long_edge)
                    v = random.uniform(-short_edge2/2, short_edge2/2)
                    point_3d = start_point + direction * t + v * v2 - (short_edge1/2) * v1
                    
                elif face_idx == 4:  # 侧面3（v2方向）
                    t = random.uniform(0, long_edge)
                    u = random.uniform(-short_edge1/2, short_edge1/2)
                    point_3d = start_point + direction * t + u * v1 + (short_edge2/2) * v2
                    
                else:  # 侧面4（-v2方向）
                    t = random.uniform(0, long_edge)
                    u = random.uniform(-short_edge1/2, short_edge1/2)
                    point_3d = start_point + direction * t + u * v1 - (short_edge2/2) * v2
                
                # 创建点云点
                point = LidarPoint(
                    x=float(point_3d[0]),
                    y=float(point_3d[1]),
                    z=float(point_3d[2]),
                    intensity=random.uniform(0, 255),
                    timestamp=current_time
                )
                points.append(point)
        
        return points

    def _sampling_worker(self):
        """采样工作线程 - 5秒单次采样"""
        print("🔄 [DEBUG] 采样工作线程开始")
        
        # 清空之前的数据
        self.point_cloud_data.clear()
        self.status.point_count = 0
        
        # 生成指定数量的长方体表面点
        n_points = self.simulator_point_count
        print(f"📊 [DEBUG] 开始生成长方体表面点云，目标点数: {n_points}")
        
        # 一次性生成所有点
        generated_points = self._generate_box_surface_points(n_points)
        
        # 模拟5秒采样过程，逐步添加点
        sampling_duration = 5.0
        start_time = time.time()
        points_per_interval = max(1, n_points // 50)  # 分50次添加
        point_index = 0
        
        print(f"⏱️ [DEBUG] 开始5秒采样，目标时长: {sampling_duration}秒，总点数: {n_points}")
        
        while not self.stop_sampling.is_set():
            current_time = time.time()
            elapsed = current_time - start_time
            
            if elapsed >= sampling_duration:
                # 添加剩余的点
                while point_index < len(generated_points):
                    self.point_cloud_data.append(generated_points[point_index])
                    point_index += 1
                print(f"⏰ [DEBUG] 采样时间到达 {sampling_duration} 秒，结束采样")
                break

            # 每次添加一批点
            for _ in range(points_per_interval):
                if point_index < len(generated_points):
                    self.point_cloud_data.append(generated_points[point_index])
                    point_index += 1
                else:
                    break
            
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
            logging.info(f"🔌 [DEBUG] 尝试连接: {ip}:{port}, 当前设备类型: {self.status.device_type}")
            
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
                    logging.error("❌ [DEBUG] 真实雷达控制器不存在")
                    return {"success": False, "message": "真实雷达库未安装，请安装OpenPyLivox"}
                
                logging.info(f"[DEBUG] 准备调用 real_lidar_controller.connect({ip}, {port})")
                connect_result = self.real_lidar_controller.connect(ip, port)
                logging.info(f"[DEBUG] real_lidar_controller.connect() 返回值: {connect_result}")
                
                if connect_result:
                    logging.info("[DEBUG] 进入连接成功分支")
                    self.status.connected = True
                    self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
                    logging.info("✅ [DEBUG] 真实雷达连接成功")
                    
                    # ========== 合并方案：连接成功后自动启动采样 ==========
                    logging.info("[AUTO_START] 连接成功，自动启动采样...")
                    
                    # ========== 关键修复：先设置父控制器引用，再设置采样状态 ==========
                    # 这样点云回调就能正确更新状态
                    self.real_lidar_controller._parent_controller = self
                    
                    # ========== 优化1：立即设置采样状态，避免时序问题 ==========
                    self.status.sampling = True
                    self.real_lidar_controller.sampling = True
                    logging.info("[AUTO_START] ✅ 采样状态已立即设置")
                    
                    # 在后台线程中启动采样，避免阻塞API响应
                    def start_sampling_async():
                        try:
                            # ========== 优化2：减少等待时间（从0.5秒改为0.1秒） ==========
                            time.sleep(0.1)  # 减少等待时间，加快响应
                            
                            # 检查是否已经在接收点云数据（自动启用采样可能已经设置）
                            if self.real_lidar_controller.sampling:
                                logging.info("[AUTO_START] 采样状态已确认，启动SDK采样流程...")
                            else:
                                # 如果状态被意外重置，重新设置
                                self.real_lidar_controller.sampling = True
                                self.status.sampling = True
                                logging.warning("[AUTO_START] ⚠️ 采样状态被重置，已重新设置")
                            
                            # 尝试启动采样（设置工作模式等）
                            logging.info("[AUTO_START] 尝试启动SDK采样流程...")
                            if self.real_lidar_controller.start_sampling_data():
                                logging.info("[AUTO_START] ✅ SDK采样流程已启动")
                            else:
                                logging.warning("[AUTO_START] ⚠️ SDK采样流程启动失败，但状态已设置")
                            
                            # 异步广播状态（使用线程安全的方式）
                            self._run_async_status_broadcast()
                        except Exception as e:
                            logging.error(f"[AUTO_START] 启动采样时发生错误: {e}")
                            import traceback
                            logging.error(traceback.format_exc())
                    
                    # 在后台线程中执行，不阻塞API响应
                    import threading
                    threading.Thread(target=start_sampling_async, daemon=True).start()
                    
                    # 立即返回，不等待采样启动完成
                    logging.info("[AUTO_START] 采样启动任务已在后台执行")
                    await self._broadcast_status()
                    return {"success": True, "message": "真实雷达连接成功，采样已启动"}
                else:
                    return {"success": False, "message": "真实雷达连接失败"}
                    
        except SystemExit as e:
            # 捕获sys.exit异常（openpylivox在连接失败时会调用sys.exit）
            print(f"❌ [DEBUG] 连接失败: openpylivox库返回退出码 {e.code}")
            return {"success": False, "message": "雷达连接失败，请检查网络连接和雷达状态"}
        except Exception as e:
            print(f"❌ [DEBUG] 连接失败: {str(e)}")
            return {"success": False, "message": f"连接失败: {str(e)}"}

    async def disconnect(self):
        """断开连接"""
        try:
            logging.info("🔌 [DISCONNECT] 断开连接")
            
            if self.status.device_type == "simulator":
                # 模拟器断开
                self.status.connected = False
                self.status.sampling = False
                self.status.point_count = 0
                self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
                logging.info("✅ [DISCONNECT] 模拟器断开成功")
            else:
                # 真实雷达断开
                if self.real_lidar_controller:
                    # disconnect方法内部会处理停止采样和保存数据
                    if self.real_lidar_controller.disconnect():
                        logging.info("✅ [DISCONNECT] 真实雷达断开成功")
                    else:
                        logging.warning("[DISCONNECT] 真实雷达断开返回False，但继续执行")
                self.status.connected = False
                self.status.sampling = False
                self.status.point_count = 0
                self.status.last_update = time.strftime("%Y-%m-%d %H:%M:%S")
                logging.info("✅ [DISCONNECT] 真实雷达状态已更新")
            
            await self._broadcast_status()
            return {"success": True, "message": "断开连接成功"}
            
        except Exception as e:
            logging.error(f"❌ [DISCONNECT] 断开连接失败: {str(e)}")
            import traceback
            logging.error(traceback.format_exc())
            return {"success": False, "message": f"断开连接失败: {str(e)}"}

    async def start_sampling_data(self, point_count: Optional[int] = None):
        """开始采样数据"""
        print("=" * 80)
        print("[LidarController] ========== start_sampling_data 被调用 ==========")
        print(f"[LidarController] point_count={point_count}")
        print(f"[LidarController] self.status.device_type={self.status.device_type}")
        print(f"[LidarController] self.status.connected={self.status.connected}")
        print(f"[LidarController] self.status.sampling={self.status.sampling}")
        print(f"[LidarController] self.real_lidar_controller={self.real_lidar_controller}")
        if self.real_lidar_controller:
            print(f"[LidarController] real_lidar_controller.sampling={self.real_lidar_controller.sampling}")
            print(f"[LidarController] real_lidar_controller.connected={self.real_lidar_controller.connected}")
        print("=" * 80)
        
        try:
            print(f"🔄 [DEBUG] 开始采样数据, 设备类型: {self.status.device_type}, 连接状态: {self.status.connected}")
            
            if not self.status.connected:
                print("[LidarController] ❌ 设备未连接")
                return {"success": False, "message": "请先连接设备"}
            
            if self.status.sampling:
                print("[LidarController] ⚠️ 已在采样中")
                return {"success": False, "message": "已在采样中，请等待当前采样完成"}
            
            if self.status.device_type == "simulator":
                # 模拟器采样 - 设置点数
                if point_count is not None:
                    # 验证点数是否有效
                    if point_count not in [100, 500, 1000]:
                        return {"success": False, "message": "点数必须是 100、500 或 1000"}
                    self.simulator_point_count = point_count
                    print(f"📊 [DEBUG] 模拟器模式：使用点数 {self.simulator_point_count}")
                else:
                    # 如果没有提供点数，使用默认值
                    print(f"📊 [DEBUG] 模拟器模式：使用默认点数 {self.simulator_point_count}")
                
                # 模拟器采样
                self.status.sampling = True
                self.stop_sampling.clear()
                self.sampling_thread = threading.Thread(target=self._sampling_worker)
                self.sampling_thread.start()
                print("✅ [DEBUG] 模拟器采样线程已启动")
            else:
                # 真实雷达采样
                print("=" * 80)
                print("[LidarController] ========== 真实雷达采样分支 ==========")
                print(f"[LidarController] self.real_lidar_controller={self.real_lidar_controller}")
                
                if self.real_lidar_controller:
                    print("[LidarController] ✅ real_lidar_controller存在")
                    print(f"[LidarController] real_lidar_controller.sampling={self.real_lidar_controller.sampling}")
                    print(f"[LidarController] real_lidar_controller.connected={self.real_lidar_controller.connected}")
                    print(f"[LidarController] real_lidar_controller.sdk={self.real_lidar_controller.sdk}")
                    if self.real_lidar_controller.sdk:
                        print(f"[LidarController] sdk.initialized={self.real_lidar_controller.sdk.initialized}")
                        print(f"[LidarController] sdk._sdk_started={getattr(self.real_lidar_controller.sdk, '_sdk_started', 'N/A')}")
                    
                    # ========== 关键：立即设置状态 ==========
                    print("[LidarController] ========== 设置采样状态 ==========")
                        self.status.sampling = True
                    self.real_lidar_controller.sampling = True  # 同时设置real_lidar_controller的sampling
                    print(f"[LidarController] ✅ 已设置 status.sampling = {self.status.sampling}")
                    print(f"[LidarController] ✅ 已设置 real_lidar_controller.sampling = {self.real_lidar_controller.sampling}")
                    
                    # 验证设置是否成功
                    if not self.status.sampling:
                        print("[LidarController] ❌ 警告：status.sampling设置失败！")
                    if not self.real_lidar_controller.sampling:
                        print("[LidarController] ❌ 警告：real_lidar_controller.sampling设置失败！")
                    
                    # 使用线程执行，避免阻塞API响应
                    import threading
                    
                    def start_sampling_thread():
                        """在独立线程中启动采样"""
                        print("=" * 80)
                        print("[THREAD] ========== 采样线程启动 ==========")
                        print(f"[THREAD] 线程ID: {threading.current_thread().ident}")
                        print(f"[THREAD] 线程名称: {threading.current_thread().name}")
                        try:
                            print("[THREAD] 准备调用 real_lidar_controller.start_sampling_data()")
                            print(f"[THREAD] 调用前 real_lidar_controller.sampling={self.real_lidar_controller.sampling}")
                            result = self.real_lidar_controller.start_sampling_data()
                            print(f"[THREAD] start_sampling_data返回: {result}")
                            print(f"[THREAD] 调用后 real_lidar_controller.sampling={self.real_lidar_controller.sampling}")
                            if result:
                                print("[THREAD] ✅ 采样启动成功")
                    else:
                                print("[THREAD] ❌ 采样启动失败，重置状态")
                                # 如果失败，重置状态
                                self.status.sampling = False
                                self.real_lidar_controller.sampling = False
                        except Exception as e:
                            print(f"[THREAD] ❌ 异常: {e}")
                            import traceback
                            traceback.print_exc()
                            self.status.sampling = False
                            self.real_lidar_controller.sampling = False
                        print("[THREAD] ========== 采样线程结束 ==========")
                        print("=" * 80)
                    
                    # 在后台线程中启动
                    thread = threading.Thread(target=start_sampling_thread, daemon=True, name="SamplingThread")
                    thread.start()
                    print(f"[LidarController] ✅ 已启动后台线程: {thread.name} (ID: {thread.ident})")
                    
                    # 立即返回，不等待
                    print("✅ [LidarController] 真实雷达采样启动命令已发送（后台执行）")
                    print("=" * 80)
                else:
                    print("[LidarController] ❌ real_lidar_controller不存在")
                    print("=" * 80)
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
            if self.status.device_type == "real_lidar" and self.real_lidar_controller:
                # 真实雷达数据保存
                if not self.real_lidar_controller.point_cloud_data:
                    return {"success": False, "message": "没有数据需要保存"}
                self.real_lidar_controller._save_real_points_to_file()
                return {"success": True, "message": "真实雷达数据保存成功"}
            else:
                # 模拟器数据保存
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

# ============================================================================
# 真实雷达控制器 - 已切换到Livox官方SDK2方案
# ============================================================================
# 注意：OpenPyLivox相关代码已注释，等待SDK2集成
# TODO: 使用Livox SDK2的Python绑定替换以下实现

# 真实雷达控制器 (基于Livox官方SDK2)
class RealLidarController:
    def __init__(self, sio=None):
        """初始化真实雷达控制器"""
        self.sdk = LivoxSDK2Wrapper()
        self.connected = False
        self.sampling = False
        self.point_cloud_data = []
        self.sampling_thread = None
        self.stop_sampling = threading.Event()
        self.sio = sio  # Socket.IO实例，用于广播数据
        self.lidar_ip = None
        self.config_path = None
        
        self._parent_controller = None  # 父控制器引用
        
        # 5秒自动停止相关属性
        self.sampling_start_time = None  # 采样开始时间
        self.auto_stop_duration = 5.0  # 默认5秒自动停止
        
    def connect(self, ip: str, port: int) -> bool:
        """
        连接真实雷达 (使用Livox官方SDK2)
        
        Args:
            ip: 雷达IP地址
            port: 端口（SDK2使用配置文件，此参数暂时保留兼容性）
        
        Returns:
            True if successful, False otherwise
        """
        if self.connected:
            logging.warning("[WARNING] 雷达已连接，跳过重复连接")
            return True
        
        try:
            self.lidar_ip = ip
            logging.info(f"🔌 [DEBUG] 正在连接雷达: {ip}")
            
            # 获取PC的IP地址（与雷达在同一网段）
            import socket
            pc_ip = self._get_local_ip(ip)
            if not pc_ip:
                logging.error(f"❌ [DEBUG] 无法获取PC的IP地址（与雷达 {ip} 在同一网段）")
                return False
            
            logging.info(f"[DEBUG] 检测到PC IP地址: {pc_ip}")
            
            # 生成配置文件路径
            config_dir = Path("lidar_data")
            config_dir.mkdir(exist_ok=True)
            self.config_path = str(config_dir / "mid360_config.json")
            
            # ========== 关键修复：如果配置文件已存在，读取并保留host_ip ==========
            # 避免覆盖用户手动配置的正确host_ip
            config = None
            existing_host_ip = None
            
            if Path(self.config_path).exists():
                try:
                    with open(self.config_path, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    # 尝试读取现有的host_ip
                    if "MID360" in config and "host_net_info" in config["MID360"]:
                        if isinstance(config["MID360"]["host_net_info"], list) and len(config["MID360"]["host_net_info"]) > 0:
                            existing_host_ip = config["MID360"]["host_net_info"][0].get("host_ip")
                            logging.info(f"[DEBUG] 发现现有配置文件，host_ip={existing_host_ip}")
                except Exception as e:
                    logging.warning(f"[DEBUG] 读取现有配置文件失败: {e}，将创建新配置")
                    config = None
            
            # 如果配置文件不存在或读取失败，创建新配置
            if config is None:
                config = {
                    "master_sdk": True,
                    "MID360": {
                        "lidar_net_info": {
                            "cmd_data_port": 56100,
                            "push_msg_port": 56200,
                            "point_data_port": 56300,
                            "imu_data_port": 56400,
                            "log_data_port": 56500
                        },
                        "host_net_info": [{
                            "lidar_ip": [ip],
                            "host_ip": pc_ip,
                            "multicast_ip": "224.1.1.5",
                            "cmd_data_port": 56101,
                            "push_msg_port": 56201,
                            "point_data_port": 56301,
                            "imu_data_port": 56401,
                            "log_data_port": 56501
                        }]
                    }
                }
                logging.info(f"[DEBUG] 创建新配置文件")
            else:
                # 配置文件已存在，只更新必要字段，保留host_ip
                if "MID360" not in config:
                    config["MID360"] = {}
                if "host_net_info" not in config["MID360"]:
                    config["MID360"]["host_net_info"] = [{}]
                
                # 确保host_net_info是列表
                if not isinstance(config["MID360"]["host_net_info"], list):
                    config["MID360"]["host_net_info"] = [config["MID360"]["host_net_info"]]
                
                # 确保至少有一个元素
                if len(config["MID360"]["host_net_info"]) == 0:
                    config["MID360"]["host_net_info"] = [{}]
                
                # 更新lidar_ip，但保留现有的host_ip
                host_net_info = config["MID360"]["host_net_info"][0]
                host_net_info["lidar_ip"] = [ip]  # 更新雷达IP
                
                # 关键：如果host_ip已存在且有效，保留它；否则使用检测到的IP
                if existing_host_ip and existing_host_ip.strip():
                    host_net_info["host_ip"] = existing_host_ip
                    logging.info(f"[DEBUG] ✅ 保留现有host_ip: {existing_host_ip}（不覆盖）")
                else:
                    host_net_info["host_ip"] = pc_ip
                    logging.info(f"[DEBUG] 使用检测到的host_ip: {pc_ip}")
                
                # 确保其他必要字段存在
                if "multicast_ip" not in host_net_info:
                    host_net_info["multicast_ip"] = "224.1.1.5"
                if "cmd_data_port" not in host_net_info:
                    host_net_info["cmd_data_port"] = 56101
                if "push_msg_port" not in host_net_info:
                    host_net_info["push_msg_port"] = 56201
                if "point_data_port" not in host_net_info:
                    host_net_info["point_data_port"] = 56301
                if "imu_data_port" not in host_net_info:
                    host_net_info["imu_data_port"] = 56401
                if "log_data_port" not in host_net_info:
                    host_net_info["log_data_port"] = 56501
                
                # 确保master_sdk存在
                if "master_sdk" not in config:
                    config["master_sdk"] = True
                
                logging.info(f"[DEBUG] 更新现有配置文件（保留host_ip={existing_host_ip}）")
            
            logging.info(f"[DEBUG] 配置方式: 使用lidar_ip字段指定雷达IP（Windows上需要，测试脚本已验证）")
            logging.info(f"[DEBUG] 配置: master_sdk=True（确保SDK以master模式运行）")
            logging.info(f"[DEBUG] 配置: lidar_ip=[{ip}], host_ip={config['MID360']['host_net_info'][0]['host_ip']}")
            logging.info(f"[DEBUG] 注意：当指定lidar_ip时，SDK会创建通道，但仍需要等待设备响应检测命令")
            
            # 保存配置文件
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2)
            
            logging.info(f"[DEBUG] 配置文件已生成: {self.config_path}")
            logging.info(f"[DEBUG] 配置文件内容: {json.dumps(config, indent=2, ensure_ascii=False)}")
            logging.info(f"[DEBUG] 雷达IP: {ip}, PC IP: {pc_ip}")
            
            # 测试网络连接
            import socket
            try:
                test_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                test_socket.settimeout(1)
                test_socket.connect((ip, 56100))
                test_socket.close()
                logging.info(f"[DEBUG] ✅ 网络连接测试成功: 可以连接到 {ip}:56100")
            except Exception as net_err:
                logging.warning(f"[DEBUG] ⚠️ 网络连接测试失败: {net_err} (这可能不影响SDK检测)")
            
            # 初始化SDK（使用配置文件）
            if self.sdk.init(config_path=self.config_path):
                logging.info(f"✅ [DEBUG] SDK初始化成功")
                
                # ========== 按照官方示例代码的顺序设置回调函数 ==========
                # 根据官方示例（livox_lidar_quick_start/main.cpp），回调函数在Init之后设置
                # 注意：官方示例中没有调用LivoxLidarSdkStart，因为该函数实际上什么都不做
                
                # 1. 设置点云数据回调（官方示例中先设置这个）
                self.sdk.set_point_cloud_callback(self._on_point_cloud_data)
                logging.info("[DEBUG] ✅ 已设置点云数据回调")
                logging.info(f"[DEBUG] 回调函数状态: point_cloud_callback={self.sdk.point_cloud_callback is not None}")
                
                # 2. 设置设备信息变化回调（官方示例中最后设置这个）
                self.sdk.set_info_change_callback(self._on_lidar_info_change)
                logging.info("[DEBUG] ✅ 已设置设备信息变化回调，等待设备检测...")
                logging.info(f"[DEBUG] 回调函数状态: info_change_callback={self.sdk.info_change_callback is not None}")
                
                # 注意：官方示例中没有调用LivoxLidarSdkStart，因为该函数实际上只是返回true
                # SDK在Init时已经启动了检测线程，不需要额外调用Start
                logging.info("[DEBUG] SDK初始化完成，等待设备信息变化回调...")
                logging.info("[DEBUG] 根据官方示例代码，handle将从LidarInfoChangeCallback回调中获取")
                logging.info("[DEBUG] SDK会通过广播自动检测设备，然后触发回调")
                logging.info("[DEBUG] 配置文件格式与官方示例完全一致（无lidar_ip字段）")
                logging.info("[DEBUG] 请等待几秒钟，让SDK有机会检测设备并触发回调...")
                
                # 等待一小段时间，让SDK有机会检测设备（但不要阻塞太久）
                import time
                time.sleep(1)  # 等待1秒，让SDK有机会开始检测
            
            self.connected = True
                logging.info(f"✅ [DEBUG] 雷达连接成功: {ip}")
                logging.info("[DEBUG] 连接已建立，现在等待设备信息变化回调触发...")
                
                # 关键调试：检查SDK内部状态
                # 从SDK源码看，当没有lidar_ip时，检测线程应该会启动
                # 但是，如果设备没有响应广播，回调就不会被触发
                logging.info("[DEBUG] ========== SDK状态检查 ==========")
                logging.info(f"[DEBUG] SDK initialized: {self.sdk.initialized}")
                logging.info(f"[DEBUG] SDK callback functions:")
                logging.info(f"[DEBUG]   - point_cloud_callback: {self.sdk.point_cloud_callback is not None}")
                logging.info(f"[DEBUG]   - info_change_callback: {self.sdk.info_change_callback is not None}")
                logging.info(f"[DEBUG]   - info_change_callback_func: {self.sdk.info_change_callback_func is not None}")
                logging.info(f"[DEBUG] ========== SDK状态检查完成 ==========")
                
                # 注意：在Windows上，广播检测可能不工作
                # 如果设备没有响应广播消息，回调就不会被触发
                # 这是SDK在Windows上的已知限制
                logging.warning("[WARNING] 在Windows上，SDK的广播检测可能不工作")
                logging.warning("[WARNING] 如果设备没有响应广播消息，回调就不会被触发")
                logging.warning("[WARNING] 建议：检查网络配置，确保设备和PC在同一网段")
                
                logging.info(f"[DEBUG] RealLidarController.connect() 返回 True")
            return True
            else:
                logging.error(f"❌ [DEBUG] 雷达连接失败: {ip} (SDK初始化失败)")
                return False
                
        except Exception as e:
            logging.error(f"❌ [DEBUG] 连接雷达时发生错误: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return False
    
    def disconnect(self) -> bool:
        """断开雷达连接"""
        if not self.connected:
            logging.warning("[DISCONNECT] 雷达未连接")
            return False
        
        try:
            # 先停止采样
            if self.sampling:
                logging.info("[DISCONNECT] 正在停止采样...")
                self.stop_sampling_data()
            
            # 保存当前数据（如果有）
            if self.point_cloud_data:
                logging.info(f"[DISCONNECT] 保存断开前的数据（{len(self.point_cloud_data)} 点）...")
                self._save_real_points_to_file()
                
            # 断开SDK
            self.sdk.uninit()
                self.connected = False
                self.sampling = False
            
            logging.info("✅ [DISCONNECT] 雷达断开成功")
                return True
        except Exception as e:
            logging.error(f"❌ [DISCONNECT] 断开雷达时发生错误: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return False
    
    def start_sampling_data(self) -> bool:
        """开始雷达采样"""
        import threading
        logging.info("=" * 80)
        logging.info("[RealLidarController] ========== start_sampling_data 被调用 ==========")
        logging.info(f"[RealLidarController] 线程ID: {threading.current_thread().ident}")
        logging.info(f"[RealLidarController] 线程名称: {threading.current_thread().name}")
        logging.info(f"[RealLidarController] self.connected={self.connected}")
        logging.info(f"[RealLidarController] self.sampling={self.sampling}")
        logging.info(f"[RealLidarController] self.sdk={self.sdk}")
        if self.sdk:
            logging.info(f"[RealLidarController] sdk.initialized={self.sdk.initialized}")
            logging.info(f"[RealLidarController] sdk._sdk_started={getattr(self.sdk, '_sdk_started', 'N/A')}")
        logging.info("=" * 80)
        
        if not self.connected:
            logging.error("[RealLidarController] ❌ 雷达未连接")
            return False
        
        # ========== 修复：即使sampling=True，也要确保工作模式和点云数据发送已设置 ==========
        # 因为可能在连接时就设置了sampling=True，但还没有设置工作模式
        if self.sampling:
            logging.info("[RealLidarController] 采样标志已设置，检查工作模式和点云数据发送是否已配置...")
            # 检查是否已经有设备句柄（说明设备已被检测到）
            has_handle = (hasattr(self.sdk, 'device_handle') and self.sdk.device_handle) or \
                        (hasattr(self, 'device_handle') and self.device_handle)
            if has_handle:
                logging.info("[RealLidarController] 设备句柄已存在，继续执行工作模式设置...")
                # 继续执行，不返回
            else:
                logging.warning("[RealLidarController] ⚠️ 采样已在进行中，但设备句柄不存在，等待设备检测...")
                # 如果设备句柄不存在，等待一下再继续
                import time
                time.sleep(0.5)
        
        try:
            logging.info("[DEBUG] ========== 开始采样流程 ==========")
            
            # 检查SDK是否已初始化
            if not self.sdk.initialized:
                logging.error("[ERROR] SDK未初始化")
                return False
            
            logging.info("[DEBUG] SDK已初始化，检查是否已启动...")
            
            # 如果SDK未启动，先启动SDK
            # 注意：SDK应该在连接时就已经初始化了，这里只需要确保SDK已启动
            if not hasattr(self.sdk, '_sdk_started') or not self.sdk._sdk_started:
                logging.info("[DEBUG] SDK未启动，正在启动...")
                if not self.sdk.start():
                    logging.error("❌ [DEBUG] SDK启动失败")
                    return False
                logging.info("[OK] SDK已启动")
            else:
                logging.info("[DEBUG] SDK已启动，跳过启动步骤")
            
            # ========== 关键：设置采样标志（如果还没有设置） ==========
            if not self.sampling:
                self.sampling = True
                logging.info("✅ [DEBUG] ========== 采样标志已设置 ==========")
            else:
                logging.info("✅ [DEBUG] ========== 采样标志已存在 ==========")
            
            # ========== 记录采样开始时间（用于5秒自动停止） ==========
            # 注意：如果sampling_start_time已经在点云回调中设置，不要覆盖它（保持最早的时间）
            if self.sampling_start_time is None:
                self.sampling_start_time = time.time()
                logging.info(f"[AUTO_STOP] 采样开始时间已记录: {self.sampling_start_time}")
                logging.info(f"[AUTO_STOP] 将在 {self.auto_stop_duration} 秒后自动停止并保存数据")
            else:
                elapsed = time.time() - self.sampling_start_time
                remaining = self.auto_stop_duration - elapsed
                logging.info(f"[AUTO_STOP] 采样开始时间已存在: {self.sampling_start_time}（不覆盖）")
                logging.info(f"[AUTO_STOP] 当前已采集 {elapsed:.1f} 秒，剩余 {remaining:.1f} 秒")
            
            # ========== 条件判断：只有当点云点数超过5,000,000时才清空 ==========
            # 已注释：避免错误清除点云数据
            # current_point_count = len(self.point_cloud_data)
            # if current_point_count > 5000000:
            #     self.point_cloud_data.clear()
            #     logging.info(f"[DEBUG] 点云数据列表已清空（点数超过5,000,000: {current_point_count:,}）")
            # else:
            #     logging.info(f"[DEBUG] 点云数据列表未清空（当前点数: {current_point_count:,}，未超过5,000,000）")
            logging.info(f"[DEBUG] self.sampling = {self.sampling}")
            
            # 验证标志是否真的被设置了
            if not self.sampling:
                logging.error("[ERROR] 警告：sampling标志设置失败！")
                return False
            
            # ========== 按照官方示例代码：工作模式设置在LidarInfoChangeCallback中完成 ==========
            # 根据官方示例（livox_lidar_quick_start/main.cpp），工作模式设置应该在
            # LidarInfoChangeCallback回调中完成，不需要在这里手动设置
            logging.info(f"[INFO] ========== 等待设备信息变化回调 ==========")
            logging.info(f"[INFO] 根据官方示例代码，工作模式设置将在LidarInfoChangeCallback中自动完成")
            logging.info(f"[INFO] SDK保存的设备句柄: {getattr(self.sdk, 'device_handle', None)}")
            logging.info(f"[INFO] RealLidarController保存的设备句柄: {getattr(self, 'device_handle', None)}")
            logging.info("[INFO] 如果设备句柄存在，说明设备信息变化回调已经触发")
            logging.info("[DEBUG] ========== 开始采样流程完成 ==========")
            logging.info(f"[DEBUG] 最终状态: self.sampling = {self.sampling}")
            
            return True
        except Exception as e:
            logging.error(f"❌ [DEBUG] 启动采样时发生错误: {e}")
            import traceback
            logging.error(traceback.format_exc())
            self.sampling = False  # 确保失败时重置标志
            return False
    
    def _on_lidar_info_change(self, handle: int, info):
        """
        设备信息变化回调函数
        
        Args:
            handle: 设备句柄
            info: LivoxLidarInfo结构体
        """
        try:
            from livox_sdk2_wrapper import kLivoxLidarNormal
            sn = info.sn.decode('utf-8') if hasattr(info.sn, 'decode') else str(info.sn)
            lidar_ip = info.lidar_ip.decode('utf-8') if hasattr(info.lidar_ip, 'decode') else str(info.lidar_ip)
            logging.info("=" * 80)
            logging.info(f"[DEVICE_INFO] ========== 设备信息变化回调被触发 ==========")
            logging.info(f"[DEVICE_INFO] 检测到雷达设备: handle={handle}, SN={sn}, IP={lidar_ip}")
            logging.info(f"[DEVICE_INFO] 设备类型: dev_type={info.dev_type}")
            logging.info("=" * 80)
            
            # 保存设备句柄
            self.device_handle = handle
            # 同时保存到SDK中（如果SDK有device_handle属性）
            if hasattr(self.sdk, 'device_handle'):
                self.sdk.device_handle = handle
                logging.info(f"[DEVICE_INFO] ✅ 设备句柄已保存到SDK: {handle}")
            logging.info(f"[DEVICE_INFO] 当前状态: connected={self.connected}, sampling={self.sampling}")
            logging.info(f"[DEVICE_INFO] SDK device_handle: {getattr(self.sdk, 'device_handle', None)}")
            logging.info(f"[DEVICE_INFO] RealLidarController device_handle: {self.device_handle}")
            
            # ========== 按照官方示例代码：只需要调用SetLivoxLidarWorkMode ==========
            # 根据官方示例（livox_lidar_quick_start/main.cpp第162行），只需要调用SetLivoxLidarWorkMode
            # 设置工作模式为Normal后，点云数据会自动开始发送，不需要调用EnableLivoxLidarPointSend
            logging.info(f"[DEVICE_INFO] 按照官方示例代码，设置工作模式为Normal（会自动启用点云数据发送）...")
            if self.sdk.set_work_mode(handle, kLivoxLidarNormal):
                logging.info(f"[DEVICE_INFO] ✅ 工作模式设置命令已发送（按照官方示例，不需要调用EnableLivoxLidarPointSend）")
            else:
                logging.error(f"[DEVICE_INFO] ❌ 发送工作模式设置命令失败，handle: {handle}")
        except Exception as e:
            logging.error(f"[DEVICE_INFO] 处理设备信息变化时发生错误: {e}")
            import traceback
            logging.error(traceback.format_exc())
    
    def stop_sampling_data(self) -> bool:
        """停止雷达采样"""
        if not self.sampling:
            logging.info("[STOP_SAMPLING] 采样已停止或未启动")
            return True
        
        try:
            # SDK2没有单独的停止函数，停止采样实际上是通过停止数据接收来实现
            # 这里我们只是标记停止，实际数据接收会在回调中检查
                    self.sampling = False
            
            # 重置采样开始时间
            self.sampling_start_time = None
            
            logging.info("✅ [STOP_SAMPLING] 雷达采样已停止")
            
                    return True
        except Exception as e:
            logging.error(f"❌ [STOP_SAMPLING] 停止采样时发生错误: {e}")
            return False
    


    def _get_local_ip(self, target_ip: str) -> Optional[str]:
        """
        获取与目标IP在同一网段的本地IP地址
        使用与测试脚本相同的方法，确保准确性
        
        Args:
            target_ip: 目标IP地址（雷达IP）
        
        Returns:
            本地IP地址，如果找不到则返回None
        """
        try:
            import socket
            
            # 方法1：通过UDP连接获取（最准确，与测试脚本一致）
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                s.close()
                
                # 验证是否与目标IP在同一网段
                target_parts = target_ip.split('.')
                local_parts = local_ip.split('.')
                if len(target_parts) == 4 and len(local_parts) == 4:
                    if target_parts[:3] == local_parts[:3]:
                        logging.info(f"[DEBUG] 通过UDP连接检测到本地IP: {local_ip}（与目标IP {target_ip} 在同一网段）")
                        return local_ip
                    else:
                        logging.warning(f"[DEBUG] UDP检测到的IP {local_ip} 与目标IP {target_ip} 不在同一网段，继续尝试其他方法")
        except Exception as e:
                logging.debug(f"[DEBUG] UDP方法获取IP失败: {e}，尝试其他方法")
            
            # 方法2：通过hostname获取，然后筛选同一网段
            try:
                hostname = socket.gethostname()
                ip_list = socket.gethostbyname_ex(hostname)[2]
                
                # 解析目标IP的网段
                target_parts = target_ip.split('.')
                if len(target_parts) != 4:
                    return None
                
                target_net = '.'.join(target_parts[:3])  # 前3段作为网段
                
                # 查找同一网段的IP
                for ip in ip_list:
                    if ip.startswith(target_net):
                        logging.info(f"[DEBUG] 通过hostname检测到本地IP: {ip}（与目标IP {target_ip} 在同一网段）")
                        return ip
                
                # 如果找不到，返回第一个IP（作为备选）
                if ip_list:
                    logging.warning(f"[WARNING] 未找到与 {target_ip} 同一网段的IP，使用: {ip_list[0]}")
                    return ip_list[0]
        except Exception as e:
                logging.debug(f"[DEBUG] hostname方法获取IP失败: {e}")
            
            return None
        except Exception as e:
            logging.error(f"[ERROR] 获取本地IP失败: {e}")
            return None
    
    def _on_point_cloud_data(self, handle: int, dev_type: int, packet):
        """
        点云数据回调函数
        
        Args:
            handle: 设备句柄
            dev_type: 设备类型
            packet: 点云数据包（LivoxLidarEthernetPacket结构体）
        """
        # ========== 安全保护：如果收到点云数据但sampling=False，自动设置 ==========
        # 这是一个安全保护机制，防止状态不同步（优化后应该很少触发）
        if not self.sampling:
            logging.warning("=" * 80)
            logging.warning(f"[POINT_CLOUD] ⚠️ 检测到点云数据但sampling=False，自动启用采样（安全保护）")
            logging.warning(f"[POINT_CLOUD] handle={handle}, dev_type={dev_type}")
            logging.warning(f"[POINT_CLOUD] 设置前: self.sampling={self.sampling}")
            self.sampling = True
            # 同步到主控制器
            if hasattr(self, '_parent_controller') and self._parent_controller:
                self._parent_controller.status.sampling = True
            logging.warning(f"[POINT_CLOUD] 设置后: self.sampling={self.sampling}")
            logging.warning("=" * 80)
        
        # ========== 关键修复：如果sampling_start_time未设置，立即设置（用于5秒自动停止） ==========
        # 这确保即使点云数据在start_sampling_data()之前就开始接收，也能正确计时
        if self.sampling and self.sampling_start_time is None:
            self.sampling_start_time = time.time()
            logging.info(f"[AUTO_STOP] ⚠️ 采样开始时间未设置，已在点云回调中自动设置: {self.sampling_start_time}")
            logging.info(f"[AUTO_STOP] 将在 {self.auto_stop_duration} 秒后自动停止并保存数据")
        
        # 详细的状态检查日志（减少频率，避免日志过多）
        # 只在日志文件中记录，控制台不输出
        if len(self.point_cloud_data) % 100 == 0:  # 每100个点记录一次
            logging.debug(f"[POINT_CLOUD] 回调: handle={handle}, sampling={self.sampling}, 总点数={len(self.point_cloud_data)}")
        
        try:
            # 解析点云数据包
            dot_num = packet.dot_num if hasattr(packet, 'dot_num') else 0
            data_type = packet.data_type if hasattr(packet, 'data_type') else 0
            points = self._parse_point_cloud_packet(packet)
            
            if points:
                # 添加到数据列表
                self.point_cloud_data.extend(points)
                total_count = len(self.point_cloud_data)
                
                # 更新主控制器的点云数量（线程安全）
                if hasattr(self, '_parent_controller') and self._parent_controller:
                    self._parent_controller.status.point_count = total_count
                
                # 每100个点记录一次到日志文件，每1000个点在控制台显示
                if total_count % 100 == 0:
                    logging.debug(f"[POINT_CLOUD] 接收点云: dot_num={dot_num}, 累计={total_count}点")
                if total_count % 1000 == 0:
                    logging.info(f"[POINT_CLOUD] ✅ 累计接收点云: {total_count}点")
                    # 每1000个点广播一次状态更新（线程安全）
                    if hasattr(self, '_parent_controller') and self._parent_controller:
                        self._parent_controller._run_async_status_broadcast()
                
                # ========== 5秒自动停止检查 ==========
                # 确保sampling_start_time已设置（如果未设置，在上面已经设置了）
                if self.sampling_start_time is not None:
                    elapsed_time = time.time() - self.sampling_start_time
                    # 每次收到点云数据都检查时间，确保5秒时能及时停止
                    # 添加每1秒的进度日志，确保能看到时间进度
                    current_second = int(elapsed_time)
                    if not hasattr(self, '_last_logged_second') or current_second != self._last_logged_second:
                        self._last_logged_second = current_second
                        remaining_time = self.auto_stop_duration - elapsed_time
                        if remaining_time > 0:
                            logging.info(f"[AUTO_STOP] ⏱️ 已采集 {elapsed_time:.1f} 秒，剩余 {remaining_time:.1f} 秒，当前点数: {total_count:,}")
                    
                    if elapsed_time >= self.auto_stop_duration:
                        logging.info("=" * 80)
                        logging.info(f"[AUTO_STOP] ⏰ 采样时间已达到 {self.auto_stop_duration} 秒，自动停止采集")
                        logging.info(f"[AUTO_STOP] 已采集 {total_count:,} 个点，耗时 {elapsed_time:.2f} 秒")
                        logging.info("=" * 80)
                        
                        # 停止采样
                        self.sampling = False
                        if hasattr(self, '_parent_controller') and self._parent_controller:
                            self._parent_controller.status.sampling = False
                        
                        # 自动保存数据
                        logging.info("[AUTO_STOP] 开始自动保存数据...")
                        try:
                            self._save_real_points_to_file()
                            logging.info("[AUTO_STOP] ✅ 数据保存完成")
                        except Exception as e:
                            logging.error(f"[AUTO_STOP] ❌ 数据保存失败: {e}")
                            import traceback
                            traceback.print_exc()
                        
                        # 广播状态更新
                        if hasattr(self, '_parent_controller') and self._parent_controller:
                            self._parent_controller._run_async_status_broadcast()
                        
                        # 重置开始时间和日志标记
                        self.sampling_start_time = None
                        if hasattr(self, '_last_logged_second'):
                            delattr(self, '_last_logged_second')
                        logging.info("[AUTO_STOP] ✅ 5秒自动停止和保存完成")
                else:
                    # 如果sampling_start_time仍未设置，记录警告（这不应该发生，因为上面已经设置了）
                    if total_count % 1000 == 0:
                        logging.warning(f"[AUTO_STOP] ⚠️ sampling_start_time未设置，无法进行5秒自动停止检查（总点数: {total_count:,}）")
            else:
                logging.warning(f"[POINT_CLOUD] ⚠️ 警告：解析后得到0个点")
                
        except Exception as e:
            print(f"❌ [POINT_CLOUD] 处理点云数据时发生错误: {e}")
            import traceback
            traceback.print_exc()
    
    def _parse_point_cloud_packet(self, packet) -> List[LidarPoint]:
        """
        解析点云数据包
        
        Args:
            packet: LivoxLidarEthernetPacket结构体
        
        Returns:
            点云数据点列表
        """
        from livox_sdk2_wrapper import (
            kLivoxLidarCartesianCoordinateHighData,
            kLivoxLidarCartesianCoordinateLowData,
            LivoxLidarCartesianHighRawPoint,
            LivoxLidarCartesianLowRawPoint
        )
        
        points = []
        current_time = time.time()
        
        try:
            data_type = packet.data_type
            dot_num = packet.dot_num
            
            if data_type == kLivoxLidarCartesianCoordinateHighData:
                # 高精度笛卡尔坐标
                # 数据格式：每个点14字节 (x: int32, y: int32, z: int32, reflectivity: uint8, tag: uint8)
                point_size = 14
                data_ptr = ctypes.cast(packet.data, ctypes.POINTER(ctypes.c_uint8))
                
                for i in range(dot_num):
                    offset = i * point_size
                    # 读取点的数据
                    x_bytes = bytes([data_ptr[offset + j] for j in range(4)])
                    y_bytes = bytes([data_ptr[offset + 4 + j] for j in range(4)])
                    z_bytes = bytes([data_ptr[offset + 8 + j] for j in range(4)])
                    reflectivity = data_ptr[offset + 12]
                    
                    # 转换为int32（小端序）
                    x = ctypes.c_int32(int.from_bytes(x_bytes, byteorder='little', signed=True)).value / 1000.0  # mm转m
                    y = ctypes.c_int32(int.from_bytes(y_bytes, byteorder='little', signed=True)).value / 1000.0
                    z = ctypes.c_int32(int.from_bytes(z_bytes, byteorder='little', signed=True)).value / 1000.0
                    
                    point = LidarPoint(
                        x=float(x),
                        y=float(y),
                        z=float(z),
                        intensity=float(reflectivity),
                        timestamp=current_time
                    )
                    points.append(point)
                    
            elif data_type == kLivoxLidarCartesianCoordinateLowData:
                # 低精度笛卡尔坐标
                # 数据格式：每个点7字节 (x: int16, y: int16, z: int16, reflectivity: uint8)
                point_size = 7
                data_ptr = ctypes.cast(packet.data, ctypes.POINTER(ctypes.c_uint8))
                
                for i in range(dot_num):
                    offset = i * point_size
                    # 读取点的数据
                    x_bytes = bytes([data_ptr[offset], data_ptr[offset + 1]])
                    y_bytes = bytes([data_ptr[offset + 2], data_ptr[offset + 3]])
                    z_bytes = bytes([data_ptr[offset + 4], data_ptr[offset + 5]])
                    reflectivity = data_ptr[offset + 6]
                    
                    # 转换为int16（小端序）
                    x = ctypes.c_int16(int.from_bytes(x_bytes, byteorder='little', signed=True)).value / 100.0  # cm转m
                    y = ctypes.c_int16(int.from_bytes(y_bytes, byteorder='little', signed=True)).value / 100.0
                    z = ctypes.c_int16(int.from_bytes(z_bytes, byteorder='little', signed=True)).value / 100.0
                    
                    point = LidarPoint(
                        x=float(x),
                        y=float(y),
                        z=float(z),
                        intensity=float(reflectivity),
                        timestamp=current_time
                    )
                    points.append(point)
            
        except Exception as e:
            print(f"❌ [DEBUG] 解析点云数据包失败: {e}")
            import traceback
            traceback.print_exc()
        
        return points
    
    # ========== 以下方法等待SDK2集成后实现 ==========
    # def _sampling_worker(self):
    #     """采样工作线程 - 使用SDK2接收点云数据"""
    #     # TODO: 使用SDK2的点云回调函数接收数据
    #     pass
    
    def get_point_cloud_data(self) -> List[LidarPoint]:
        """获取点云数据"""
        return self.point_cloud_data.copy()
    
    def _save_real_points_to_file(self):
        """保存真实雷达点云数据"""
        if not self.point_cloud_data:
            logging.warning("[SAVE] 没有数据需要保存")
            return
        
        # 确保数据目录存在
        data_dir = Path("lidar_data")
        data_dir.mkdir(exist_ok=True)
        
        # 计算实际采样时长
        sampling_duration = 0.0
        if self.sampling_start_time is not None:
            sampling_duration = time.time() - self.sampling_start_time
        
        # 生成文件名（包含时间戳和点数）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        point_count = len(self.point_cloud_data)
        filename = f"real_lidar_{point_count}points_{timestamp}.json"
        filepath = data_dir / filename
        
        try:
            point_data = [{"x": p.x, "y": p.y, "z": p.z, "intensity": p.intensity, "timestamp": p.timestamp} for p in self.point_cloud_data]
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump({
                    "timestamp": timestamp,
                    "point_count": len(point_data),
                    "device_type": "real_lidar",
                    "sampling_duration": round(sampling_duration, 2),  # 实际采样时长（秒）
                    "points": point_data
                }, f, indent=2, ensure_ascii=False)
            
            logging.info(f"💾 [SAVE] 真实雷达数据已保存到: {filepath} ({point_count} 点, 采样时长: {sampling_duration:.2f} 秒)")
            
            # 广播保存通知
            if hasattr(self, '_parent_controller') and self._parent_controller:
                self._parent_controller._run_async_save_notification_broadcast(
                    filename, point_count, sampling_duration
                )
            
            # ========== 条件判断：只有当点云点数超过5,000,000时才清空 ==========
            # 已注释：避免错误清除点云数据
            # current_point_count = len(self.point_cloud_data)
            # if current_point_count > 5000000:
            #     self.point_cloud_data.clear()
            #     logging.info(f"[SAVE] 点云数据列表已清空（点数超过5,000,000: {current_point_count:,}）")
            # else:
            #     logging.info(f"[SAVE] 点云数据列表未清空（当前点数: {current_point_count:,}，未超过5,000,000）")
            
        except Exception as e:
            logging.error(f"❌ [SAVE] 保存真实雷达数据失败: {str(e)}")
            import traceback
            logging.error(traceback.format_exc())
    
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
    
# ============================================================================
# 日志系统配置
# ============================================================================
def setup_logging():
    """配置日志系统，同时输出到控制台和文件"""
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # 日志文件名：带时间戳
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"lidar_control_{timestamp}.log"
    
    # 配置日志格式
    log_format = '%(asctime)s [%(levelname)s] %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # 配置根日志记录器
    logging.basicConfig(
        level=logging.DEBUG,
        format=log_format,
        datefmt=date_format,
        handlers=[
            # 文件处理器：记录所有日志
            logging.FileHandler(log_file, encoding='utf-8'),
            # 控制台处理器：只记录INFO及以上级别
            logging.StreamHandler()
        ]
    )
    
    # 设置控制台输出级别为INFO（减少控制台输出）
    console_handler = logging.getLogger().handlers[1]
    console_handler.setLevel(logging.INFO)
    
    print(f"📝 日志文件: {log_file}")
    logging.info(f"日志系统已启动，日志文件: {log_file}")
    return log_file

# 初始化日志系统
log_file = setup_logging()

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

# 添加请求日志中间件
class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/api/"):
            logging.info(f"[HTTP] {request.method} {request.url.path} - 客户端: {request.client.host if request.client else 'unknown'}")
            if request.method == "POST":
                try:
                    body = await request.body()
                    if body:
                        logging.debug(f"[HTTP] 请求体: {body.decode('utf-8')[:200]}")
                except:
                    pass
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            logging.info(f"[HTTP] {request.method} {request.url.path} - 状态码: {response.status_code}")
        return response

app.add_middleware(LoggingMiddleware)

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
    logging.debug(f"[API] GET /api/status 被调用")
    return lidar_controller.get_status()

# 添加中间件记录所有API请求
@app.middleware("http")
async def log_requests(request, call_next):
    """记录所有HTTP请求"""
    if request.url.path.startswith("/api/"):
        logging.info(f"[HTTP] {request.method} {request.url.path} - 客户端: {request.client.host if request.client else 'unknown'}")
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        logging.info(f"[HTTP] {request.method} {request.url.path} - 状态码: {response.status_code}")
    return response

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
async def start_sampling(request: Request, point_count: Optional[int] = None):
    """开始采样数据"""
    # 从查询字符串获取参数（如果URL中有）
    if point_count is None:
        query_params = request.query_params
        if "point_count" in query_params:
            try:
                point_count = int(query_params["point_count"])
            except (ValueError, TypeError):
                point_count = None
    
    logging.info("=" * 80)
    logging.info("[API] ========== /api/start_sampling 被调用 ==========")
    logging.info(f"[API] point_count={point_count}")
    logging.info(f"[API] 查询参数: {dict(request.query_params)}")
    logging.info(f"[API] lidar_controller.status.device_type={lidar_controller.status.device_type}")
    logging.info(f"[API] lidar_controller.status.connected={lidar_controller.status.connected}")
    logging.info(f"[API] lidar_controller.status.sampling={lidar_controller.status.sampling}")
    if lidar_controller.real_lidar_controller:
        logging.info(f"[API] real_lidar_controller.sampling={lidar_controller.real_lidar_controller.sampling}")
        logging.info(f"[API] real_lidar_controller.connected={lidar_controller.real_lidar_controller.connected}")
        # 如果真实雷达已经在采样（点云数据正在接收），直接返回成功
        if lidar_controller.real_lidar_controller.sampling:
            logging.info("[API] 真实雷达已在采样中，直接返回成功")
            lidar_controller.status.sampling = True
            await lidar_controller._broadcast_status()
            logging.info("=" * 80)
            return {"success": True, "message": "采样已在进行中"}
    
    logging.info("=" * 80)
    try:
        result = await lidar_controller.start_sampling_data(point_count=point_count)
        logging.info(f"[API] start_sampling_data返回: {result}")
        logging.info("=" * 80)
        return result
    except Exception as e:
        logging.error(f"[API] ❌ 异常: {e}")
        import traceback
        logging.error(traceback.format_exc())
        logging.error("=" * 80)
        return {"success": False, "message": f"启动采样失败: {str(e)}"}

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

@app.get("/api/data_files")
async def get_data_files():
    """获取数据文件列表"""
    try:
        # 数据目录路径（与项目根目录平级）
        data_dir = Path("lidar_data")
        
        if not data_dir.exists():
            return []
        
        files = []
        for file_path in data_dir.glob("*.json"):
            try:
                stat = file_path.stat()
                files.append({
                    "filename": file_path.name,
                    "size": stat.st_size,
                    "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "path": str(file_path)
                })
            except Exception as e:
                print(f"❌ [DEBUG] 读取文件信息失败 {file_path}: {e}")
        
        # 按创建时间倒序排列（最新的在前）
        files.sort(key=lambda x: x["created"], reverse=True)
        
        return files
    except Exception as e:
        print(f"❌ [DEBUG] 获取数据文件列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取文件列表失败: {str(e)}")

@app.post("/api/clear_data")
async def clear_data():
    """清空所有数据文件"""
    try:
        data_dir = Path("lidar_data")
        
        if not data_dir.exists():
            return {"success": True, "message": "数据目录不存在，无需清空"}
        
        deleted_count = 0
        for file_path in data_dir.glob("*.json"):
            try:
                file_path.unlink()
                deleted_count += 1
            except Exception as e:
                print(f"❌ [DEBUG] 删除文件失败 {file_path}: {e}")
        
        return {"success": True, "message": f"已清空 {deleted_count} 个文件"}
    except Exception as e:
        print(f"❌ [DEBUG] 清空数据失败: {e}")
        raise HTTPException(status_code=500, detail=f"清空数据失败: {str(e)}")

@app.get("/api/data_files/{filename}")
async def download_data_file(filename: str):
    """下载数据文件"""
    try:
        data_dir = Path("lidar_data")
        file_path = data_dir / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="文件不存在")
        
        if not file_path.suffix == ".json":
            raise HTTPException(status_code=400, detail="只能下载JSON文件")
        
        return FileResponse(
            path=str(file_path),
            filename=filename,
            media_type="application/json"
        )
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ [DEBUG] 下载文件失败: {e}")
        raise HTTPException(status_code=500, detail=f"下载文件失败: {str(e)}")

@app.post("/api/test_real_lidar_connection")
async def test_real_lidar_connection():
    """测试真实雷达连接"""
    try:
        print("🧪 [DEBUG] 开始测试真实雷达连接")
        
        if not LIVOX_AVAILABLE:
            return {"success": False, "message": "OpenPyLivox库未安装"}
        
        if not lidar_controller.real_lidar_controller:
            lidar_controller.real_lidar_controller = RealLidarController()
        
        # 尝试连接
        result = lidar_controller.real_lidar_controller.connect("192.168.1.135", 56000)
        
        if result:
            print("✅ [DEBUG] 真实雷达连接测试成功")
            return {"success": True, "message": "真实雷达连接成功", "ip": "192.168.1.135"}
        else:
            print("❌ [DEBUG] 真实雷达连接测试失败")
            return {"success": False, "message": "真实雷达连接失败", "ip": "192.168.1.135"}
            
    except Exception as e:
        print(f"❌ [DEBUG] 真实雷达连接测试异常: {str(e)}")
        return {"success": False, "message": f"连接测试失败: {str(e)}"}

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