#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Livox SDK2 纯净测试脚本
严格按照官方示例（livox_lidar_quick_start/main.cpp）实现
用于测试设备回调响应和点云数据传输
"""

import sys
import os
import time
import json
import socket
import struct
from pathlib import Path

# 设置Windows控制台编码为UTF-8
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 导入SDK包装类
from livox_sdk2_wrapper import LivoxSDK2Wrapper, kLivoxLidarNormal

print("=" * 80)
print("Livox SDK2 纯净测试脚本")
print("严格按照官方示例（livox_lidar_quick_start/main.cpp）实现")
print("=" * 80)
print()

# ============================================================================
# 全局变量
# ============================================================================
device_handle = None
point_count = 0
callback_triggered = False
sdk_instance = None  # SDK实例，供回调函数使用

# ============================================================================
# 回调函数（严格按照官方示例）
# ============================================================================

def point_cloud_callback(handle, dev_type, packet):
    """点云数据回调函数（对应官方示例的PointCloudCallback）"""
    global point_count
    if packet is None:
        return
    
    # 解析点云数据
    dot_num = packet.dot_num
    data_type = packet.data_type
    length = packet.length
    frame_cnt = packet.frame_cnt
    
    point_count += dot_num
    
    print(f"[POINT_CLOUD] handle={handle}, data_num={dot_num}, data_type={data_type}, "
          f"length={length}, frame_counter={frame_cnt}, total_points={point_count}")

def imu_data_callback(handle, dev_type, packet):
    """IMU数据回调函数（对应官方示例的ImuDataCallback）"""
    if packet is None:
        return
    print(f"[IMU] handle={handle}, data_num={packet.dot_num}, data_type={packet.data_type}, "
          f"length={packet.length}, frame_counter={packet.frame_cnt}")

def info_callback(handle, dev_type, info):
    """设备信息推送回调（对应官方示例的LivoxLidarPushMsgCallback）"""
    print(f"[INFO] handle={handle}, dev_type={dev_type}, info={info}")

def work_mode_callback(status, handle, response, client_data):
    """工作模式设置回调（对应官方示例的WorkModeCallback）"""
    if response is None:
        return
    print(f"[WORK_MODE] status={status}, handle={handle}, ret_code={response.ret_code}, "
          f"error_key={response.error_key}")

def lidar_info_change_callback(handle, info):
    """
    设备信息变化回调（对应官方示例的LidarInfoChangeCallback）
    这是关键回调，用于获取设备句柄并设置工作模式
    """
    global device_handle, callback_triggered, sdk_instance
    
    if info is None:
        print("[ERROR] lidar info change callback failed, the info is nullptr.")
        return
    
    # 解析设备信息
    sn = info.sn.decode('utf-8') if hasattr(info.sn, 'decode') else str(info.sn)
    lidar_ip = info.lidar_ip.decode('utf-8') if hasattr(info.lidar_ip, 'decode') else str(info.lidar_ip)
    
    print("=" * 80)
    print(f"[INFO_CHANGE] ✅ 设备信息变化回调被触发！")
    print(f"[INFO_CHANGE] handle={handle}, SN={sn}, IP={lidar_ip}, dev_type={info.dev_type}")
    print("=" * 80)
    
    device_handle = handle
    callback_triggered = True
    
    # ========== 严格按照官方示例：设置工作模式为Normal ==========
    # 官方示例第162行：SetLivoxLidarWorkMode(handle, kLivoxLidarNormal, WorkModeCallback, nullptr);
    print(f"[INFO_CHANGE] 设置工作模式为Normal（会自动启用点云数据发送）...")
    
    # 在回调中直接调用set_work_mode（严格按照官方示例）
    if sdk_instance:
        if sdk_instance.set_work_mode(handle, kLivoxLidarNormal, work_mode_callback):
            print(f"[INFO_CHANGE] ✅ 工作模式设置命令已发送（handle={handle}）")
        else:
            print(f"[INFO_CHANGE] ❌ 工作模式设置命令发送失败（handle={handle}）")
    else:
        print("[WARNING] SDK实例未设置，无法在回调中设置工作模式")

# ============================================================================
# 主函数（严格按照官方示例的顺序）
# ============================================================================

def get_local_ip():
    """获取本地IP地址"""
    try:
        # 方法1：通过UDP连接获取
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        try:
            # 方法2：通过hostname获取
            hostname = socket.gethostname()
            ip = socket.gethostbyname(hostname)
            return ip
        except:
            return None

def check_network_config(config):
    """检查网络配置"""
    print("=" * 80)
    print("网络配置诊断")
    print("=" * 80)
    
    # 获取本地IP
    local_ip = get_local_ip()
    print(f"[NETWORK] 检测到的本地IP: {local_ip}")
    
    # 检查配置文件中的host_ip
    try:
        host_ip = config["MID360"]["host_net_info"][0]["host_ip"]
        print(f"[NETWORK] 配置文件中的host_ip: {host_ip}")
        
        if local_ip and local_ip != host_ip:
            print(f"[WARNING] ⚠️ 配置文件中的host_ip ({host_ip}) 与检测到的本地IP ({local_ip}) 不一致！")
            print(f"[WARNING] 这可能导致SDK无法正确检测设备")
            print(f"[WARNING] 建议：将配置文件中的host_ip改为: {local_ip}")
        else:
            print(f"[OK] host_ip配置正确")
    except Exception as e:
        print(f"[ERROR] 无法读取配置文件中的host_ip: {e}")
    
    # 检查是否有lidar_ip
    try:
        if "lidar_ip" in config["MID360"]["host_net_info"][0]:
            lidar_ip = config["MID360"]["host_net_info"][0]["lidar_ip"]
            print(f"[NETWORK] 配置文件中的lidar_ip: {lidar_ip}")
        else:
            print(f"[NETWORK] 配置文件中没有lidar_ip（使用广播检测）")
    except:
        pass
    
    print()

def main():
    global device_handle, callback_triggered, point_count
    
    print("步骤1: 检查配置文件...")
    config_path = project_root / "lidar_data" / "mid360_config.json"
    if not config_path.exists():
        print(f"[ERROR] 配置文件不存在: {config_path}")
        return False
    
    # 读取并显示配置文件
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    print(f"[OK] 配置文件存在: {config_path}")
    print(f"[CONFIG] 配置内容:")
    print(json.dumps(config, indent=2, ensure_ascii=False))
    print()
    
    # 网络配置诊断
    check_network_config(config)
    
    # 检查是否缺少lidar_ip
    try:
        if "lidar_ip" not in config["MID360"]["host_net_info"][0]:
            print()
            print("=" * 80)
            print("⚠️  重要提示：配置文件中没有lidar_ip字段")
            print("=" * 80)
            print("在Windows上，SDK的广播检测可能不工作。")
            print("建议添加lidar_ip字段来直接指定设备IP。")
            print()
            print("可以运行以下命令来修复配置：")
            print("  python fix_config_with_lidar_ip.py")
            print()
            print("或者手动编辑 lidar_data/mid360_config.json，添加：")
            print('  "lidar_ip": ["192.168.1.135"],  // 使用你的设备IP')
            print()
            choice = input("是否继续测试（可能失败）? (y/n): ").strip().lower()
            if choice != 'y':
                print("测试已取消")
                return False
            print()
    except:
        pass
    
    print("步骤2: 初始化SDK...")
    sdk = LivoxSDK2Wrapper()
    global sdk_instance
    sdk_instance = sdk  # 设置全局SDK实例，供回调函数使用
    
    # ========== 严格按照官方示例的顺序 ==========
    # 官方示例第189行：LivoxLidarSdkInit
    if not sdk.init(config_path=str(config_path)):
        print("[ERROR] SDK初始化失败")
        sdk.uninit()
        return False
    print("[OK] SDK初始化成功")
    print()
    
    # 官方示例第196行：SetLivoxLidarPointCloudCallBack
    print("步骤3: 设置点云数据回调...")
    sdk.set_point_cloud_callback(point_cloud_callback)
    print("[OK] 点云数据回调已设置")
    print()
    
    # 官方示例第200行：SetLivoxLidarImuDataCallback（可选，暂时跳过）
    # print("步骤4: 设置IMU数据回调...")
    # sdk.set_imu_data_callback(imu_data_callback)
    # print("[OK] IMU数据回调已设置")
    # print()
    
    # 官方示例第202行：SetLivoxLidarInfoCallback（可选，暂时跳过）
    # print("步骤5: 设置设备信息推送回调...")
    # sdk.set_info_callback(info_callback)
    # print("[OK] 设备信息推送回调已设置")
    # print()
    
    # 官方示例第205行：SetLivoxLidarInfoChangeCallback（关键！）
    print("步骤4: 设置设备信息变化回调（关键！）...")
    sdk.set_info_change_callback(lidar_info_change_callback)
    print("[OK] 设备信息变化回调已设置")
    print()
    
    # 注意：官方示例中没有调用LivoxLidarSdkStart
    # SDK在Init时已经启动了检测线程
    
    print("=" * 80)
    print("SDK初始化完成，关键信息:")
    print("=" * 80)
    print(f"[SDK] SDK已初始化: {sdk.initialized}")
    print(f"[SDK] 点云回调已设置: {sdk.point_cloud_callback is not None}")
    print(f"[SDK] 设备信息变化回调已设置: {sdk.info_change_callback is not None}")
    print(f"[SDK] 回调函数对象ID: {id(sdk.info_change_callback_func) if hasattr(sdk, 'info_change_callback_func') else 'N/A'}")
    print()
    print("=" * 80)
    print("等待设备检测和回调触发...")
    print("=" * 80)
    print("[INFO] SDK会通过UDP广播（端口56000）发送设备检测消息")
    print("[INFO] 如果设备在同一网段，应该会响应并触发回调")
    print("[INFO] 如果30秒内没有回调，请检查：")
    print("  1. 设备是否已连接并上电")
    print("  2. 网络配置是否正确（host_ip是否匹配PC的IP）")
    print("  3. 防火墙是否阻止了UDP通信")
    print("  4. 设备IP是否在192.168.1.x网段")
    print()
    
    # 等待设备检测（官方示例等待300秒，我们等待30秒）
    max_wait_time = 30
    start_time = time.time()
    
    while time.time() - start_time < max_wait_time:
        if callback_triggered and device_handle is not None:
            print()
            print("=" * 80)
            print("✅ 设备检测成功！")
            print("=" * 80)
            print()
            
            # 注意：工作模式已经在回调中设置了（严格按照官方示例）
            # 如果回调中没有设置，这里作为备用方案
            if device_handle:
                print(f"确认工作模式设置（handle={device_handle}）...")
                # 工作模式应该已经在回调中设置了，这里只是确认
            
            # 等待点云数据
            print()
            print("=" * 80)
            print("等待点云数据...")
            print("=" * 80)
            print()
            
            # 再等待20秒收集点云数据
            point_count = 0
            for i in range(20):
                time.sleep(1)
                if point_count > 0:
                    print(f"[PROGRESS] 已接收 {point_count} 个点云数据点...")
            
            print()
            print("=" * 80)
            print("测试结果:")
            print("=" * 80)
            print(f"✅ 设备回调触发: {callback_triggered}")
            print(f"✅ 设备句柄: {device_handle}")
            print(f"✅ 点云数据点数: {point_count}")
            print()
            
            break
        
        time.sleep(0.5)
        elapsed = time.time() - start_time
        if int(elapsed) % 5 == 0 and elapsed > 0:
            print(f"[WAIT] 已等待 {int(elapsed)} 秒，等待设备检测...")
    
    if not callback_triggered:
        print()
        print("=" * 80)
        print("❌ 测试失败：设备回调未触发")
        print("=" * 80)
        print()
        print("可能的原因:")
        print("1. 设备未连接或未上电")
        print("2. 网络配置不正确（host_ip可能不匹配PC的IP）")
        print("3. 防火墙阻止了UDP通信")
        print("4. 配置文件中的IP地址不正确")
        print("5. Windows上广播检测可能不工作，需要指定lidar_ip")
        print()
        print("=" * 80)
        print("建议的排查步骤:")
        print("=" * 80)
        print("1. 检查设备IP地址（通常为192.168.1.135或其他192.168.1.x）")
        print("2. 检查PC的IP地址是否与配置文件中的host_ip一致")
        print("3. 尝试ping设备IP: ping <设备IP>")
        print("4. 如果知道设备IP，可以尝试修改配置文件，添加lidar_ip字段:")
        print("   {")
        print('     "MID360": {')
        print('       "host_net_info": [{')
        print('         "lidar_ip": ["192.168.1.135"],  // 添加这行')
        print('         "host_ip": "<PC的IP>",')
        print('         ...')
        print("       }]")
        print("     }")
        print("   }")
        print()
        print("5. 检查防火墙设置，确保允许UDP端口56000-56500")
        print("6. 如果使用LivoxView2可以连接，说明网络正常，问题可能在SDK配置")
        print()
        return False
    
    print("步骤7: 清理SDK...")
    sdk.uninit()
    print("[OK] SDK清理完成")
    print()
    
    print("=" * 80)
    print("测试完成")
    print("=" * 80)
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n[INFO] 用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] 发生异常: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

