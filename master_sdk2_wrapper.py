#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Livox SDK2 Python包装类 - 最简版本
严格按照官方C++示例代码（livox_lidar_quick_start/main.cpp）实现
"""

import ctypes
import sys
from pathlib import Path
from typing import Callable, Optional

# ============================================================================
# 路径配置
# ============================================================================
project_root = Path(__file__).parent
sdk2_dll_path = project_root / "livox_development" / "Livox-SDK2" / "build" / "sdk_core" / "Release" / "livox_lidar_sdk_shared.dll"

# ============================================================================
# C类型定义（严格按照官方头文件）
# ============================================================================
c_bool = ctypes.c_bool
c_int32 = ctypes.c_int32
c_uint8 = ctypes.c_uint8
c_uint16 = ctypes.c_uint16
c_uint32 = ctypes.c_uint32
c_char_p = ctypes.c_char_p
c_void_p = ctypes.c_void_p

# 状态枚举
kLivoxLidarStatusSuccess = 0

# 工作模式
kLivoxLidarNormal = 0x01

# ============================================================================
# C结构体定义（严格按照官方头文件）
# ============================================================================

class LivoxLidarEthernetPacket(ctypes.Structure):
    """点云数据包 - 严格按照官方定义"""
    _fields_ = [
        ("version", c_uint8),
        ("length", c_uint16),
        ("time_interval", c_uint16),
        ("dot_num", c_uint16),
        ("udp_cnt", c_uint16),
        ("frame_cnt", c_uint8),
        ("data_type", c_uint8),
        ("time_type", c_uint8),
        ("rsvd", c_uint8 * 12),
        ("crc32", c_uint32),
        ("timestamp", c_uint8 * 8),
        ("data", c_uint8 * 1),  # 可变长度
    ]

class LivoxLidarInfo(ctypes.Structure):
    """雷达信息 - 严格按照官方定义"""
    _fields_ = [
        ("dev_type", c_uint8),
        ("sn", ctypes.c_char * 16),
        ("lidar_ip", ctypes.c_char * 16),
    ]

class LivoxLidarAsyncControlResponse(ctypes.Structure):
    """异步控制响应 - 严格按照官方定义"""
    _fields_ = [
        ("ret_code", c_uint8),
        ("error_key", c_uint8),
    ]

# ============================================================================
# 回调函数类型定义（严格按照官方定义）
# ============================================================================

# void (*LivoxLidarPointCloudCallBack)(uint32_t handle, const uint8_t dev_type, LivoxLidarEthernetPacket* data, void* client_data)
LivoxLidarPointCloudCallBack = ctypes.CFUNCTYPE(
    None,
    c_uint32,  # handle
    c_uint8,   # dev_type
    ctypes.POINTER(LivoxLidarEthernetPacket),  # data
    c_void_p   # client_data
)

# void (*LivoxLidarInfoChangeCallback)(const uint32_t handle, const LivoxLidarInfo* info, void* client_data)
LivoxLidarInfoChangeCallback = ctypes.CFUNCTYPE(
    None,
    c_uint32,  # handle
    ctypes.POINTER(LivoxLidarInfo),  # info
    c_void_p   # client_data
)

# void (*LivoxLidarAsyncControlCallback)(livox_status status, uint32_t handle, LivoxLidarAsyncControlResponse *response, void *client_data)
LivoxLidarAsyncControlCallback = ctypes.CFUNCTYPE(
    None,
    c_int32,   # status
    c_uint32,  # handle
    ctypes.POINTER(LivoxLidarAsyncControlResponse),  # response
    c_void_p   # client_data
)

# ============================================================================
# SDK2包装类 - 最简版本
# ============================================================================

class MasterSDK2Wrapper:
    """Livox SDK2 Python包装类 - 最简版本，严格按照官方示例"""
    
    def __init__(self):
        """初始化"""
        self.lib = None
        self.initialized = False
        
        # 回调函数（必须保存为实例属性，防止被垃圾回收）
        self.point_cloud_callback = None
        self.point_cloud_callback_func = None
        self.info_change_callback = None
        self.info_change_callback_func = None
        self.work_mode_callback_func = None
        
        self._load_library()
        self._setup_functions()
    
    def _load_library(self):
        """加载SDK2 DLL库"""
        if not sdk2_dll_path.exists():
            raise FileNotFoundError(f"SDK2库文件不存在: {sdk2_dll_path}")
        
        try:
            if sys.platform == "win32":
                self.lib = ctypes.WinDLL(str(sdk2_dll_path))
            else:
                self.lib = ctypes.CDLL(str(sdk2_dll_path))
            print(f"[OK] SDK2库加载成功: {sdk2_dll_path}")
        except Exception as e:
            raise RuntimeError(f"加载SDK2库失败: {e}")
    
    def _setup_functions(self):
        """设置函数签名 - 严格按照官方API"""
        # bool LivoxLidarSdkInit(const char* path, const char* host_ip, const LivoxLidarLoggerCfgInfo* log_cfg_info)
        self.lib.LivoxLidarSdkInit.argtypes = [c_char_p, c_char_p, c_void_p]
        self.lib.LivoxLidarSdkInit.restype = c_bool
        
        # void LivoxLidarSdkUninit()
        self.lib.LivoxLidarSdkUninit.argtypes = []
        self.lib.LivoxLidarSdkUninit.restype = None
        
        # void SetLivoxLidarPointCloudCallBack(LivoxLidarPointCloudCallBack cb, void* client_data)
        self.lib.SetLivoxLidarPointCloudCallBack.argtypes = [LivoxLidarPointCloudCallBack, c_void_p]
        self.lib.SetLivoxLidarPointCloudCallBack.restype = None
        
        # void SetLivoxLidarInfoChangeCallback(LivoxLidarInfoChangeCallback cb, void* client_data)
        self.lib.SetLivoxLidarInfoChangeCallback.argtypes = [LivoxLidarInfoChangeCallback, c_void_p]
        self.lib.SetLivoxLidarInfoChangeCallback.restype = None
        
        # livox_status SetLivoxLidarWorkMode(uint32_t handle, LivoxLidarWorkMode work_mode, LivoxLidarAsyncControlCallback cb, void* client_data)
        self.lib.SetLivoxLidarWorkMode.argtypes = [c_uint32, c_uint8, LivoxLidarAsyncControlCallback, c_void_p]
        self.lib.SetLivoxLidarWorkMode.restype = c_int32
    
    def init(self, config_path: str) -> bool:
        """
        初始化SDK - 严格按照官方示例
        
        Args:
            config_path: 配置文件路径（JSON格式）
        
        Returns:
            True if successful, False otherwise
        """
        if self.initialized:
            print("[WARNING] SDK已经初始化")
            return True
        
        config_bytes = config_path.encode('utf-8') if config_path else None
        
        result = self.lib.LivoxLidarSdkInit(
            config_bytes,
            None,  # host_ip (不使用)
            None   # log_cfg_info (不使用)
        )
        
        if result:
            self.initialized = True
            print("[OK] SDK初始化成功")
        else:
            print("[ERROR] SDK初始化失败")
        
        return result
    
    def uninit(self):
        """反初始化SDK - 严格按照官方示例"""
        if self.initialized:
            self.lib.LivoxLidarSdkUninit()
            self.initialized = False
            print("[OK] SDK反初始化成功")
    
    def set_point_cloud_callback(self, callback: Callable):
        """
        设置点云数据回调函数 - 严格按照官方示例
        
        Args:
            callback: 回调函数，签名: callback(handle: int, dev_type: int, packet: LivoxLidarEthernetPacket)
        """
        self.point_cloud_callback = callback
        
        def c_callback(handle, dev_type, packet_ptr, client_data):
            """C回调函数包装器"""
            try:
                if packet_ptr and self.point_cloud_callback:
                    packet = packet_ptr.contents
                    self.point_cloud_callback(handle, dev_type, packet)
            except:
                pass  # 静默忽略异常
        
        # 保存为实例属性，防止被垃圾回收
        self.point_cloud_callback_func = LivoxLidarPointCloudCallBack(c_callback)
        self.lib.SetLivoxLidarPointCloudCallBack(self.point_cloud_callback_func, None)
        print("[OK] 点云回调函数设置成功")
    
    def set_info_change_callback(self, callback: Callable):
        """
        设置设备信息变化回调函数 - 严格按照官方示例
        
        Args:
            callback: 回调函数，签名: callback(handle: int, info: LivoxLidarInfo)
        """
        self.info_change_callback = callback
        
        def c_callback(handle, info_ptr, client_data):
            """C回调函数包装器"""
            try:
                if info_ptr and self.info_change_callback:
                    info = info_ptr.contents
                    self.info_change_callback(handle, info)
            except:
                pass  # 静默忽略异常
        
        # 保存为实例属性，防止被垃圾回收
        self.info_change_callback_func = LivoxLidarInfoChangeCallback(c_callback)
        self.lib.SetLivoxLidarInfoChangeCallback(self.info_change_callback_func, None)
        print("[OK] 设备信息变化回调函数设置成功")
    
    def set_work_mode(self, handle: int, work_mode: int = kLivoxLidarNormal, callback: Optional[Callable] = None) -> bool:
        """
        设置雷达工作模式 - 严格按照官方示例
        
        Args:
            handle: 设备句柄
            work_mode: 工作模式（默认：kLivoxLidarNormal）
            callback: 可选的回调函数
        
        Returns:
            True if successful, False otherwise
        """
        def c_callback(status, handle, response_ptr, client_data):
            """C回调函数包装器"""
            try:
                if response_ptr and callback:
                    response = response_ptr.contents
                    callback(status, handle, response)
            except:
                pass
        
        self.work_mode_callback_func = LivoxLidarAsyncControlCallback(c_callback)
        result = self.lib.SetLivoxLidarWorkMode(handle, work_mode, self.work_mode_callback_func, None)
        
        if result == kLivoxLidarStatusSuccess:
            print(f"[OK] 工作模式设置命令发送成功，handle: {handle}")
            return True
        else:
            print(f"[ERROR] 工作模式设置命令发送失败，handle: {handle}, status: {result}")
            return False

