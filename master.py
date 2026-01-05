#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MID-360激光雷达控制系统 - 最简版本
严格按照官方示例代码实现
支持前端UI控制：连接、启动采样、停止采样、断开
"""

import json
import socket
import threading
import time
import ctypes
from datetime import datetime
from pathlib import Path
from typing import Optional, List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from master_sdk2_wrapper import MasterSDK2Wrapper, kLivoxLidarNormal

# ============================================================================
# 配置
# ============================================================================
LIDAR_IP = "192.168.1.135"  # 雷达IP地址
LIDAR_PORT = 8000  # 端口（实际不使用，但保留用于兼容）
CONFIG_DIR = Path("lidar_data")
CONFIG_FILE = CONFIG_DIR / "mid360_config.json"

# ============================================================================
# 雷达控制器 - 最简版本
# ============================================================================

class LidarController:
    """雷达控制器 - 严格按照官方示例实现"""
    
    def __init__(self):
        """初始化"""
        self.sdk = MasterSDK2Wrapper()
        self.connected = False
        self.sampling = False
        self.device_handle = None
        self.packet_count = 0
        self.sampling_start_time = None  # 采样开始时间
        self.auto_stop_timer = None  # 30秒自动停止定时器
        self.max_sampling_duration = 30  # 最大采样时长（秒）
        self.raw_packet_data: List[bytes] = []  # 存储原始数据包
    
    def _get_local_ip(self, target_ip: str) -> Optional[str]:
        """获取与目标IP在同一网段的本地IP地址"""
        try:
            # 方法1：通过UDP连接获取
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            
            target_parts = target_ip.split('.')
            local_parts = local_ip.split('.')
            if len(target_parts) == 4 and len(local_parts) == 4:
                if target_parts[:3] == local_parts[:3]:
                    print(f"[INFO] 检测到本地IP: {local_ip}")
                    return local_ip
        except:
            pass
        
        # 方法2：通过hostname获取
        try:
            hostname = socket.gethostname()
            ip_list = socket.gethostbyname_ex(hostname)[2]
            
            target_parts = target_ip.split('.')
            if len(target_parts) != 4:
                return None
            
            target_net = '.'.join(target_parts[:3])
            for ip in ip_list:
                if ip.startswith(target_net):
                    print(f"[INFO] 检测到本地IP: {ip}")
                    return ip
            
            if ip_list:
                print(f"[INFO] 使用第一个可用IP: {ip_list[0]}")
                return ip_list[0]
        except:
            pass
        
        return None
    
    def _create_config(self, lidar_ip: str, host_ip: str) -> str:
        """创建配置文件 - 严格按照官方示例格式"""
        CONFIG_DIR.mkdir(exist_ok=True)
        
        # 严格按照官方示例的配置文件格式
        config = {
            "MID360": {
                "lidar_net_info": {
                    "cmd_data_port": 56100,
                    "push_msg_port": 56200,
                    "point_data_port": 56300,
                    "imu_data_port": 56400,
                    "log_data_port": 56500
                },
                "host_net_info": [
                    {
                        "host_ip": host_ip,
                        "multicast_ip": "224.1.1.5",
                        "cmd_data_port": 56101,
                        "push_msg_port": 56201,
                        "point_data_port": 56301,
                        "imu_data_port": 56401,
                        "log_data_port": 56501
                    }
                ]
            }
        }
        
        config_path = str(CONFIG_FILE)
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        print(f"[INFO] 配置文件已生成: {config_path}")
        return config_path
    
    def connect(self, ip: str = LIDAR_IP, port: int = LIDAR_PORT) -> bool:
        """
        连接雷达 - 严格按照官方示例
        注意：连接后不会自动启动采样，需要调用start_sampling()
        
        Args:
            ip: 雷达IP地址
            port: 端口（保留用于兼容，实际不使用）
        
        Returns:
            True if successful, False otherwise
        """
        try:
            print(f"[CONNECT] 正在连接雷达: {ip}")
            
            # 1. 获取本地IP
            host_ip = self._get_local_ip(ip)
            if not host_ip:
                print("[ERROR] 无法获取本地IP地址")
                return False
            
            # 2. 创建配置文件
            config_path = self._create_config(ip, host_ip)
            
            # 3. 初始化SDK - 严格按照官方示例
            if not self.sdk.init(config_path):
                print("[ERROR] SDK初始化失败")
                return False
            
            # 4. 设置回调函数 - 严格按照官方示例顺序
            # 官方示例顺序：先设置点云回调，再设置设备信息变化回调
            self.sdk.set_point_cloud_callback(self._on_point_cloud_data)
            self.sdk.set_info_change_callback(self._on_lidar_info_change)
            
            # 5. 等待设备检测
            time.sleep(1)
            
            self.connected = True
            print(f"[OK] 雷达连接成功: {ip} (等待前端启动采样)")
            return True
            
        except Exception as e:
            print(f"[ERROR] 连接雷达失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def start_sampling(self) -> bool:
        """
        启动采样 - 由前端按钮控制
        如果设备信息变化回调已触发（device_handle已设置），直接设置工作模式
        否则等待设备信息变化回调触发
        
        Returns:
            True if successful, False otherwise
        """
        try:
            if not self.connected:
                print("[ERROR] 雷达未连接，无法启动采样")
                return False
            
            if self.sampling:
                print("[WARNING] 采样已在进行中")
                return True
            
            print("[START_SAMPLING] 启动采样...")
            
            # 如果设备句柄已设置，直接设置工作模式
            if self.device_handle:
                def work_mode_callback(status, handle, response):
                    if response.ret_code == 0 and response.error_key == 0:
                        print(f"[OK] 工作模式设置成功，handle: {handle}")
                        self.sampling = True
                        self.sampling_start_time = time.time()
                        # 启动30秒自动停止保护
                        self._start_auto_stop_timer()
                    else:
                        print(f"[ERROR] 工作模式设置失败，handle: {handle}, ret_code: {response.ret_code}, error_key: {response.error_key}")
                
                result = self.sdk.set_work_mode(self.device_handle, kLivoxLidarNormal, work_mode_callback)
                if result:
                    print("[OK] 采样启动命令已发送，等待工作模式设置完成...")
                    return True
                else:
                    print("[ERROR] 采样启动命令发送失败")
                    return False
            else:
                # 设备句柄尚未设置，等待设备信息变化回调
                print("[INFO] 设备句柄尚未获取，等待设备信息变化回调...")
                print("[INFO] SDK会在后台检测设备，检测到后会触发回调并自动设置工作模式")
                # 设置标志，让_on_lidar_info_change知道需要启动采样
                self._pending_start_sampling = True
                return True
                
        except Exception as e:
            print(f"[ERROR] 启动采样失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def stop_sampling(self) -> tuple[bool, dict]:
        """
        停止采样 - 由前端按钮控制
        
        Returns:
            (success: bool, save_result: dict)
        """
        try:
            if not self.sampling:
                print("[WARNING] 采样未在进行中")
                return True, {"success": False, "message": "采样未在进行中", "packet_count": 0}
            
            print("[STOP_SAMPLING] 停止采样...")
            
            # 停止自动停止定时器
            self._stop_auto_stop_timer()
            
            # 设置sampling为False，停止接收数据
            self.sampling = False
            
            # 保存收集的原始数据
            save_result = self._save_raw_data_to_file()
            
            # 重置采样时间
            self.sampling_start_time = None
            
            print(f"[OK] 采样已停止，共接收 {self.packet_count} 个数据包")
            return True, save_result
            
        except Exception as e:
            print(f"[ERROR] 停止采样失败: {e}")
            import traceback
            traceback.print_exc()
            return False, {"success": False, "message": f"停止采样失败: {str(e)}", "packet_count": 0}
    
    def _save_raw_data_to_file(self) -> dict:
        """
        保存原始数据包到文件
        
        Returns:
            {"success": bool, "message": str, "filepath": str, "packet_count": int}
        """
        try:
            if not self.raw_packet_data:
                print("[WARNING] 没有原始数据需要保存")
                return {
                    "success": False,
                    "message": "没有数据需要保存",
                    "filepath": None,
                    "packet_count": 0
                }
            
            # 确保数据目录存在
            CONFIG_DIR.mkdir(exist_ok=True)
            
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"lidar_raw_data_{timestamp}.bin"
            filepath = CONFIG_DIR / filename
            
            # 保存原始数据包
            packet_count = len(self.raw_packet_data)
            total_bytes = sum(len(p) for p in self.raw_packet_data)
            
            with open(filepath, 'wb') as f:
                # 写入文件头：数据包数量（4字节）
                f.write(packet_count.to_bytes(4, byteorder='little'))
                # 写入每个数据包：先写入长度（4字节），再写入数据
                for packet_bytes in self.raw_packet_data:
                    packet_len = len(packet_bytes)
                    f.write(packet_len.to_bytes(4, byteorder='little'))
                    f.write(packet_bytes)
            
            print(f"[SAVE] 原始数据已保存到: {filepath} (共 {packet_count} 个数据包, {total_bytes} 字节)")
            
            # 清空已保存的数据
            self.raw_packet_data.clear()
            
            return {
                "success": True,
                "message": f"数据保存成功，共 {packet_count} 个数据包",
                "filepath": str(filepath),
                "packet_count": packet_count,
                "total_bytes": total_bytes
            }
            
        except Exception as e:
            print(f"[ERROR] 保存原始数据失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "message": f"保存失败: {str(e)}",
                "filepath": None,
                "packet_count": 0
            }
    
    def _start_auto_stop_timer(self):
        """启动30秒自动停止保护定时器"""
        def auto_stop():
            time.sleep(self.max_sampling_duration)
            if self.sampling:
                print(f"[AUTO_STOP] 已达到最大采样时长({self.max_sampling_duration}秒)，自动停止采样")
                self.stop_sampling()
        
        self._stop_auto_stop_timer()  # 先停止之前的定时器
        self.auto_stop_timer = threading.Thread(target=auto_stop, daemon=True)
        self.auto_stop_timer.start()
        print(f"[INFO] 已启动{self.max_sampling_duration}秒自动停止保护")
    
    def _stop_auto_stop_timer(self):
        """停止自动停止定时器"""
        if self.auto_stop_timer and self.auto_stop_timer.is_alive():
            # 定时器是daemon线程，会在主线程退出时自动停止
            # 这里只需要标记停止即可
            pass
    
    def disconnect(self) -> bool:
        """
        断开雷达连接 - 严格按照官方示例
        
        Returns:
            True if successful, False otherwise
        """
        try:
            if not self.connected:
                print("[WARNING] 雷达未连接")
                return False
            
            print("[DISCONNECT] 正在断开雷达连接...")
            
            # 如果正在采样，先停止采样（会自动保存数据）
            save_result = None
            if self.sampling:
                self.stop_sampling()
                # stop_sampling内部已调用保存，这里不需要再次保存
            
            # 如果还有未保存的数据（可能stop_sampling失败），尝试保存
            if self.raw_packet_data:
                save_result = self._save_raw_data_to_file()
            
            # 反初始化SDK - 严格按照官方示例
            self.sdk.uninit()
            
            self.connected = False
            self.sampling = False
            self.device_handle = None
            self.sampling_start_time = None
            self._stop_auto_stop_timer()
            
            print("[OK] 雷达断开成功")
            return True
            
        except Exception as e:
            print(f"[ERROR] 断开雷达失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _on_lidar_info_change(self, handle: int, info):
        """
        设备信息变化回调 - 严格按照官方示例
        
        注意：不再自动设置工作模式，等待前端调用start_sampling()
        """
        try:
            sn = info.sn.decode('utf-8') if hasattr(info.sn, 'decode') else str(info.sn)
            lidar_ip = info.lidar_ip.decode('utf-8') if hasattr(info.lidar_ip, 'decode') else str(info.lidar_ip)
            
            print(f"[INFO] 设备信息变化: handle={handle}, SN={sn}, IP={lidar_ip}")
            
            # 保存设备句柄
            self.device_handle = handle
            
            # 如果前端已请求启动采样，现在设置工作模式
            if hasattr(self, '_pending_start_sampling') and self._pending_start_sampling:
                def work_mode_callback(status, handle, response):
                    if response.ret_code == 0 and response.error_key == 0:
                        print(f"[OK] 工作模式设置成功，handle: {handle}")
                        self.sampling = True
                        self.sampling_start_time = time.time()
                        # 启动30秒自动停止保护
                        self._start_auto_stop_timer()
                    else:
                        print(f"[ERROR] 工作模式设置失败，handle: {handle}, ret_code: {response.ret_code}, error_key: {response.error_key}")
                
                self.sdk.set_work_mode(handle, kLivoxLidarNormal, work_mode_callback)
                self._pending_start_sampling = False
            else:
                print("[INFO] 设备句柄已保存，等待前端启动采样...")
            
        except Exception as e:
            print(f"[ERROR] 设备信息变化回调失败: {e}")
            import traceback
            traceback.print_exc()
    
    def _on_point_cloud_data(self, handle: int, dev_type: int, packet):
        """
        点云数据回调 - 严格按照官方示例
        
        只在sampling=True时处理数据，收集原始数据包
        """
        try:
            if packet is None:
                return
            
            # 只在采样状态下处理数据
            if not self.sampling:
                return
            
            self.packet_count += 1
            
            # 收集原始数据包（不做任何解析）
            try:
                # 获取数据包的原始字节
                packet_size = packet.length + 36  # length字段 + 36字节头部
                packet_bytes = ctypes.string_at(ctypes.addressof(packet), packet_size)
                self.raw_packet_data.append(packet_bytes)
            except Exception as e:
                print(f"[WARNING] 收集原始数据包失败: {e}")
            
            # 严格按照官方示例：只打印基本信息
            if self.packet_count % 100 == 0:
                elapsed = time.time() - self.sampling_start_time if self.sampling_start_time else 0
                print(f"[POINT_CLOUD] 数据包#{self.packet_count}: handle={handle}, dot_num={packet.dot_num}, "
                      f"data_type={packet.data_type}, length={packet.length}, frame_cnt={packet.frame_cnt}, "
                      f"已采样{elapsed:.1f}秒, 已收集{len(self.raw_packet_data)}个原始数据包")
            
        except Exception as e:
            print(f"[ERROR] 点云数据回调失败: {e}")
    
    def get_status(self) -> dict:
        """获取状态信息"""
        elapsed_time = 0
        if self.sampling and self.sampling_start_time:
            elapsed_time = time.time() - self.sampling_start_time
        
        return {
            "connected": self.connected,
            "sampling": self.sampling,
            "device_handle": self.device_handle,
            "packet_count": self.packet_count,
            "sampling_duration": round(elapsed_time, 1) if elapsed_time > 0 else 0,
            "max_duration": self.max_sampling_duration
        }

# ============================================================================
# FastAPI应用
# ============================================================================

app = FastAPI(title="MID-360激光雷达控制系统", version="2.0.0")

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 创建雷达控制器实例
lidar_controller = LidarController()

# ============================================================================
# API路由
# ============================================================================

@app.get("/api/status")
async def get_status():
    """获取雷达状态"""
    return lidar_controller.get_status()

@app.post("/api/connect")
async def connect_lidar(ip: str = "192.168.1.135", port: int = 8000):
    """连接雷达（不自动启动采样）"""
    try:
        result = lidar_controller.connect(ip, port)
        if result:
            return {
                "success": True,
                "message": "雷达连接成功",
                "status": lidar_controller.get_status()
            }
        else:
            raise HTTPException(status_code=500, detail="雷达连接失败")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/start_sampling")
async def start_sampling():
    """启动采样（由前端按钮控制）"""
    try:
        result = lidar_controller.start_sampling()
        if result:
            return {
                "success": True,
                "message": "采样已启动",
                "status": lidar_controller.get_status()
            }
        else:
            raise HTTPException(status_code=500, detail="启动采样失败")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/stop_sampling")
async def stop_sampling():
    """停止采样（由前端按钮控制）"""
    try:
        result, save_result = lidar_controller.stop_sampling()
        if result:
            return {
                "success": True,
                "message": "采样已停止",
                "status": lidar_controller.get_status(),
                "save_result": save_result
            }
        else:
            raise HTTPException(status_code=500, detail="停止采样失败")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/disconnect")
async def disconnect_lidar():
    """断开雷达连接"""
    try:
        result, save_result = lidar_controller.disconnect()
        if result:
            return {
                "success": True,
                "message": "雷达断开成功",
                "status": lidar_controller.get_status(),
                "save_result": save_result
            }
        else:
            raise HTTPException(status_code=500, detail="断开雷达失败")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================================
# 主函数
# ============================================================================

if __name__ == "__main__":
    print("="*60)
    print("MID-360激光雷达控制系统 - FastAPI版本")
    print("支持前端UI控制：连接、启动采样、停止采样、断开")
    print("="*60)
    
    uvicorn.run(
        "master:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
