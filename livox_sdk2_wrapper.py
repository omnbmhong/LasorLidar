#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Livox SDK2 Python包装类
使用ctypes调用Livox官方SDK2的C库
"""

import ctypes
import sys
import os
import gc
import logging
from pathlib import Path
from typing import List, Callable, Optional
from dataclasses import dataclass

# 项目根目录
project_root = Path(__file__).parent
sdk2_dll_path = project_root / "livox_development" / "Livox-SDK2" / "build" / "sdk_core" / "Release" / "livox_lidar_sdk_shared.dll"

# ============================================================================
# C类型定义
# ============================================================================

# 基本类型
c_bool = ctypes.c_bool
c_int32 = ctypes.c_int32
c_uint8 = ctypes.c_uint8
c_uint16 = ctypes.c_uint16
c_uint32 = ctypes.c_uint32
c_char_p = ctypes.c_char_p
c_void_p = ctypes.c_void_p

# 状态枚举
kStatusSuccess = 0
kStatusFailure = -1

# 点云数据类型
kLivoxLidarCartesianCoordinateHighData = 0
kLivoxLidarCartesianCoordinateLowData = 1
kLivoxLidarSphericalCoordinateData = 2

# 工作模式
kLivoxLidarNormal = 0x01

# ============================================================================
# C结构体定义
# ============================================================================

class LivoxLidarSdkVer(ctypes.Structure):
    """SDK版本信息"""
    _fields_ = [
        ("major", ctypes.c_int),
        ("minor", ctypes.c_int),
        ("patch", ctypes.c_int),
    ]

class LivoxLidarEthernetPacket(ctypes.Structure):
    """点云数据包"""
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
        ("data", c_uint8 * 1),  # 可变长度，实际使用时需要动态分配
    ]

class LivoxLidarCartesianHighRawPoint(ctypes.Structure):
    """高精度笛卡尔坐标点"""
    _fields_ = [
        ("x", ctypes.c_int32),  # 单位：mm
        ("y", ctypes.c_int32),
        ("z", ctypes.c_int32),
        ("reflectivity", c_uint8),
        ("tag", c_uint8),
    ]

class LivoxLidarCartesianLowRawPoint(ctypes.Structure):
    """低精度笛卡尔坐标点"""
    _fields_ = [
        ("x", ctypes.c_int16),  # 单位：cm
        ("y", ctypes.c_int16),
        ("z", ctypes.c_int16),
        ("reflectivity", c_uint8),
    ]

class LivoxLidarInfo(ctypes.Structure):
    """雷达信息"""
    _fields_ = [
        ("dev_type", c_uint8),
        ("sn", ctypes.c_char * 16),
        ("lidar_ip", ctypes.c_char * 16),
    ]

class LivoxLidarAsyncControlResponse(ctypes.Structure):
    """异步控制响应"""
    _fields_ = [
        ("ret_code", c_uint8),
        ("error_key", c_uint8),
    ]

# ============================================================================
# 回调函数类型定义
# ============================================================================

# 点云数据回调函数类型
# void (*LivoxLidarPointCloudCallBack)(uint32_t handle, const uint8_t dev_type, LivoxLidarEthernetPacket* data, void* client_data)
LivoxLidarPointCloudCallBack = ctypes.CFUNCTYPE(
    None,  # 返回类型：void
    c_uint32,  # handle
    c_uint8,   # dev_type
    ctypes.POINTER(LivoxLidarEthernetPacket),  # data
    c_void_p  # client_data
)

# 设备信息变化回调函数类型
# void (*LivoxLidarInfoChangeCallback)(const uint32_t handle, const LivoxLidarInfo* info, void* client_data)
LivoxLidarInfoChangeCallback = ctypes.CFUNCTYPE(
    None,  # 返回类型：void
    c_uint32,  # handle
    ctypes.POINTER(LivoxLidarInfo),  # info
    c_void_p  # client_data
)

# 异步控制回调函数类型
# void (*LivoxLidarAsyncControlCallback)(livox_status status, uint32_t handle, LivoxLidarAsyncControlResponse *response, void *client_data)
LivoxLidarAsyncControlCallback = ctypes.CFUNCTYPE(
    None,  # 返回类型：void
    c_int32,  # status (livox_status)
    c_uint32,  # handle
    ctypes.POINTER(LivoxLidarAsyncControlResponse),  # response
    c_void_p  # client_data
)

# ============================================================================
# SDK2包装类
# ============================================================================

class LivoxSDK2Wrapper:
    """Livox SDK2 Python包装类"""
    
    def __init__(self):
        """初始化SDK2包装类"""
        self.lib = None
        self.initialized = False
        self.point_cloud_callback = None
        self.callback_func = None
        self.info_change_callback = None
        self.info_change_callback_func = None
        self.work_mode_callback = None
        self.work_mode_callback_func = None
        self.device_handle = None  # 存储检测到的设备句柄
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
        """设置函数签名"""
        # GetLivoxLidarSdkVer
        self.lib.GetLivoxLidarSdkVer.argtypes = [ctypes.POINTER(LivoxLidarSdkVer)]
        self.lib.GetLivoxLidarSdkVer.restype = None
        
        # LivoxLidarSdkInit
        # bool LivoxLidarSdkInit(const char* path, const char* host_ip, const LivoxLidarLoggerCfgInfo* log_cfg_info)
        self.lib.LivoxLidarSdkInit.argtypes = [c_char_p, c_char_p, c_void_p]
        self.lib.LivoxLidarSdkInit.restype = c_bool
        
        # LivoxLidarSdkStart
        self.lib.LivoxLidarSdkStart.argtypes = []
        self.lib.LivoxLidarSdkStart.restype = c_bool
        
        # LivoxLidarSdkUninit
        self.lib.LivoxLidarSdkUninit.argtypes = []
        self.lib.LivoxLidarSdkUninit.restype = None
        
        # SetLivoxLidarPointCloudCallBack
        # void SetLivoxLidarPointCloudCallBack(LivoxLidarPointCloudCallBack cb, void* client_data)
        self.lib.SetLivoxLidarPointCloudCallBack.argtypes = [LivoxLidarPointCloudCallBack, c_void_p]
        self.lib.SetLivoxLidarPointCloudCallBack.restype = None
        
        # SetLivoxLidarInfoChangeCallback
        # void SetLivoxLidarInfoChangeCallback(LivoxLidarInfoChangeCallback cb, void* client_data)
        self.lib.SetLivoxLidarInfoChangeCallback.argtypes = [LivoxLidarInfoChangeCallback, c_void_p]
        self.lib.SetLivoxLidarInfoChangeCallback.restype = None
        
        # SetLivoxLidarWorkMode
        # livox_status SetLivoxLidarWorkMode(uint32_t handle, LivoxLidarWorkMode work_mode, LivoxLidarAsyncControlCallback cb, void* client_data)
        self.lib.SetLivoxLidarWorkMode.argtypes = [c_uint32, c_uint8, LivoxLidarAsyncControlCallback, c_void_p]
        self.lib.SetLivoxLidarWorkMode.restype = c_int32
        
        # EnableLivoxLidarPointSend
        # livox_status EnableLivoxLidarPointSend(uint32_t handle, LivoxLidarAsyncControlCallback cb, void* client_data)
        self.lib.EnableLivoxLidarPointSend.argtypes = [c_uint32, LivoxLidarAsyncControlCallback, c_void_p]
        self.lib.EnableLivoxLidarPointSend.restype = c_int32
    
    def get_version(self) -> dict:
        """获取SDK版本信息"""
        version = LivoxLidarSdkVer()
        self.lib.GetLivoxLidarSdkVer(ctypes.byref(version))
        return {
            "major": version.major,
            "minor": version.minor,
            "patch": version.patch
        }
    
    def init(self, config_path: Optional[str] = None, host_ip: Optional[str] = None) -> bool:
        """
        初始化SDK
        
        Args:
            config_path: 配置文件路径（JSON格式）
            host_ip: 主机IP地址（如果使用IP方式初始化）
        
        Returns:
            True if successful, False otherwise
        """
        if self.initialized:
            print("[WARNING] SDK已经初始化")
            return True
        
        config_bytes = None
        ip_bytes = None
        
        if config_path:
            config_bytes = config_path.encode('utf-8')
        if host_ip:
            ip_bytes = host_ip.encode('utf-8')
        
        result = self.lib.LivoxLidarSdkInit(
            config_bytes if config_path else None,
            ip_bytes if host_ip else None,
            None  # log_cfg_info
        )
        
        if result:
            self.initialized = True
            print(f"[OK] SDK初始化成功")
        else:
            print(f"[ERROR] SDK初始化失败")
        
        return result
    
    def start(self) -> bool:
        """启动SDK"""
        if not self.initialized:
            print("[ERROR] SDK未初始化")
            return False
        
        # 检查是否已经启动（避免重复启动）
        if hasattr(self, '_sdk_started') and self._sdk_started:
            print("[WARNING] SDK已经启动，跳过")
            return True
        
        result = self.lib.LivoxLidarSdkStart()
        if result:
            self._sdk_started = True
            print("[OK] SDK启动成功")
        else:
            print("[ERROR] SDK启动失败")
        return result
    
    def uninit(self):
        """反初始化SDK"""
        if self.initialized:
            self.lib.LivoxLidarSdkUninit()
            self.initialized = False
            print("[OK] SDK反初始化成功")
    
    def set_point_cloud_callback(self, callback: Callable):
        """
        设置点云数据回调函数
        
        Args:
            callback: 回调函数，签名: callback(handle: int, dev_type: int, packet: LivoxLidarEthernetPacket)
        """
        self.point_cloud_callback = callback
        
        def c_callback(handle, dev_type, packet_ptr, client_data):
            """C回调函数包装器 - 最简版本：最小化操作，防止崩溃"""
            # 最外层异常处理：确保任何异常都不会导致程序崩溃
            try:
                # 添加一个简单的计数器，确认回调被调用
                try:
                    callback_count = getattr(self, '_c_callback_count', 0) + 1
                    setattr(self, '_c_callback_count', callback_count)
                except:
                    callback_count = 0
                
                # 每1000次回调打印一次，确认回调被调用
                if callback_count > 0 and callback_count % 1000 == 0:
                    print(f"[C_CALLBACK] C回调被调用 #{callback_count}次", flush=True)
                
                if packet_ptr and self.point_cloud_callback:
                    try:
                        # 直接访问packet_ptr.contents
                        packet_contents = packet_ptr.contents
                        # 调用Python回调函数
                        self.point_cloud_callback(handle, dev_type, packet_contents)
                    except Exception as e:
                        # 只在第一个错误时打印，避免输出过多
                        if not hasattr(self, '_callback_error_printed'):
                            print(f"[C_CALLBACK_ERROR] 点云回调执行失败: {e}", flush=True)
                            import traceback
                            traceback.print_exc()
                            self._callback_error_printed = True
                elif not packet_ptr:
                    # 只在第一次时打印
                    if not hasattr(self, '_packet_ptr_none_printed'):
                        print(f"[C_CALLBACK] packet_ptr为None", flush=True)
                        self._packet_ptr_none_printed = True
                elif not self.point_cloud_callback:
                    # 只在第一次时打印
                    if not hasattr(self, '_callback_none_printed'):
                        print(f"[C_CALLBACK] point_cloud_callback未设置", flush=True)
                        self._callback_none_printed = True
            except Exception as e:
                # 只在第一个错误时打印
                if not hasattr(self, '_callback_critical_error_printed'):
                    print(f"[C_CALLBACK_CRITICAL] 点云回调严重错误: {e}", flush=True)
                    import traceback
                    traceback.print_exc()
                    self._callback_critical_error_printed = True
        
        # 关键修复：将C回调函数保存为实例属性，防止被垃圾回收
        self.callback_func = LivoxLidarPointCloudCallBack(c_callback)
        # 同时保存c_callback函数本身，防止被垃圾回收
        self.c_callback_func = c_callback
        self.lib.SetLivoxLidarPointCloudCallBack(self.callback_func, None)
        print("[OK] 点云回调函数设置成功")
    
    def set_info_change_callback(self, callback: Callable):
        """
        设置设备信息变化回调函数
        
        Args:
            callback: 回调函数，签名: callback(handle: int, info: LivoxLidarInfo)
        """
        import logging
        self.info_change_callback = callback
        logging.info(f"[SDK_WRAPPER] 设置设备信息变化回调函数: callback={callback}")
        
        # 关键修复：将回调函数保存为实例属性，防止被垃圾回收
        def c_callback(handle, info_ptr, client_data):
            """C回调函数包装器 - 最简版本：最小化操作，防止崩溃"""
            # 最外层异常处理：静默忽略所有异常，确保程序不会崩溃
            try:
                if info_ptr and self.info_change_callback:
                    try:
                        # 直接访问info_ptr.contents，不进行任何日志记录
                        info = info_ptr.contents
                        # 保存设备句柄（如果需要）
                        self.device_handle = handle
                        # 调用Python回调函数
                        self.info_change_callback(handle, info)
                    except:
                        # 静默忽略所有异常
                        pass
            except:
                # 最外层异常处理：静默忽略所有异常
                pass
        
        # 关键修复：将C回调函数保存为实例属性，防止被垃圾回收
        self.info_change_callback_func = LivoxLidarInfoChangeCallback(c_callback)
        logging.info(f"[SDK_WRAPPER] C回调函数已创建: {self.info_change_callback_func}")
        
        # 调用SDK设置回调
        self.lib.SetLivoxLidarInfoChangeCallback(self.info_change_callback_func, None)
        logging.info(f"[SDK_WRAPPER] ✅ 设备信息变化回调函数已设置到SDK")
        print("[OK] 设备信息变化回调函数设置成功")
    
    def set_work_mode(self, handle: int, work_mode: int = kLivoxLidarNormal, callback: Optional[Callable] = None) -> bool:
        """
        设置雷达工作模式
        
        Args:
            handle: 设备句柄
            work_mode: 工作模式（默认：kLivoxLidarNormal）
            callback: 可选的回调函数
        
        Returns:
            True if successful, False otherwise
        """
        def c_callback(status, handle, response_ptr, client_data):
            """C回调函数包装器"""
            print(f"[WORK_MODE_CALLBACK] 工作模式设置回调被触发: status={status}, handle={handle}")
            if response_ptr:
                ret_code = response_ptr.contents.ret_code
                error_key = response_ptr.contents.error_key
                print(f"[WORK_MODE_CALLBACK] ret_code={ret_code}, error_key={error_key}")
                if ret_code == 0 and error_key == 0:
                    print(f"[OK] 工作模式设置成功，handle: {handle}")
                    # 设置工作模式成功后，启用点云数据发送
                    print(f"[INFO] 正在启用点云数据发送，handle: {handle}")
                    if handle:
                        self.enable_point_send(handle)
                    elif self.device_handle:
                        self.enable_point_send(self.device_handle)
                else:
                    print(f"[ERROR] 工作模式设置失败，handle: {handle}, ret_code: {ret_code}, error_key: {error_key}")
            else:
                print(f"[WARNING] 工作模式回调：response_ptr为空")
            if callback:
                try:
                    callback(status, handle, response_ptr.contents if response_ptr else None)
                except Exception as e:
                    print(f"[ERROR] 工作模式回调函数执行失败: {e}")
        
        self.work_mode_callback_func = LivoxLidarAsyncControlCallback(c_callback)
        logging.info(f"[SDK_WRAPPER] 调用SetLivoxLidarWorkMode: handle={handle} (0x{handle:08X}), work_mode={work_mode}")
        print(f"[DEBUG] 调用SetLivoxLidarWorkMode: handle={handle}, work_mode={work_mode}")
        result = self.lib.SetLivoxLidarWorkMode(handle, work_mode, self.work_mode_callback_func, None)
        logging.info(f"[SDK_WRAPPER] SetLivoxLidarWorkMode返回: {result} (kStatusSuccess={kStatusSuccess})")
        print(f"[DEBUG] SetLivoxLidarWorkMode返回: {result} (kStatusSuccess={kStatusSuccess})")
        if result == kStatusSuccess:
            logging.info(f"[SDK_WRAPPER] ✅ 发送工作模式设置命令成功，handle: {handle}")
            print(f"[OK] 发送工作模式设置命令成功，handle: {handle}")
            return True
        else:
            logging.error(f"[SDK_WRAPPER] ❌ 发送工作模式设置命令失败，handle: {handle} (0x{handle:08X}), status: {result}")
            print(f"[ERROR] 发送工作模式设置命令失败，handle: {handle}, status: {result}")
            return False
    
    def enable_point_send(self, handle: int, callback: Optional[Callable] = None) -> bool:
        """
        启用点云数据发送
        
        Args:
            handle: 设备句柄
            callback: 可选的回调函数
        
        Returns:
            True if successful, False otherwise
        """
        def c_callback(status, handle, response_ptr, client_data):
            """C回调函数包装器"""
            print(f"[ENABLE_POINT_SEND_CALLBACK] 启用点云发送回调被触发: status={status}, handle={handle}")
            if response_ptr:
                ret_code = response_ptr.contents.ret_code
                error_key = response_ptr.contents.error_key
                print(f"[ENABLE_POINT_SEND_CALLBACK] ret_code={ret_code}, error_key={error_key}")
                if ret_code == 0 and error_key == 0:
                    print(f"[OK] ========== 点云数据发送已启用，handle: {handle} ==========")
                    print(f"[INFO] 现在应该开始接收点云数据了...")
                else:
                    print(f"[ERROR] 启用点云数据发送失败，handle: {handle}, ret_code: {ret_code}, error_key: {error_key}")
            else:
                print(f"[WARNING] 启用点云发送回调：response_ptr为空")
            if callback:
                try:
                    callback(status, handle, response_ptr.contents if response_ptr else None)
                except Exception as e:
                    print(f"[ERROR] 点云发送回调函数执行失败: {e}")
        
        callback_func = LivoxLidarAsyncControlCallback(c_callback)
        logging.info(f"[SDK_WRAPPER] 调用EnableLivoxLidarPointSend: handle={handle} (0x{handle:08X})")
        print(f"[DEBUG] 调用EnableLivoxLidarPointSend: handle={handle}")
        result = self.lib.EnableLivoxLidarPointSend(handle, callback_func, None)
        logging.info(f"[SDK_WRAPPER] EnableLivoxLidarPointSend返回: {result} (kStatusSuccess={kStatusSuccess})")
        print(f"[DEBUG] EnableLivoxLidarPointSend返回: {result} (kStatusSuccess={kStatusSuccess})")
        if result == kStatusSuccess:
            logging.info(f"[SDK_WRAPPER] ✅ 发送启用点云数据命令成功，handle: {handle}")
            print(f"[OK] 发送启用点云数据命令成功，handle: {handle}")
            return True
        else:
            logging.error(f"[SDK_WRAPPER] ❌ 发送启用点云数据命令失败，handle: {handle} (0x{handle:08X}), status: {result}")
            print(f"[ERROR] 发送启用点云数据命令失败，handle: {handle}, status: {result}")
            return False
    
    def __del__(self):
        """析构函数"""
        if self.initialized:
            self.uninit()

