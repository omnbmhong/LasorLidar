#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
修复配置文件，添加lidar_ip字段
用于Windows上可能需要的直接连接方式
"""

import json
import sys
from pathlib import Path

def get_local_ip():
    """获取本地IP地址"""
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        try:
            hostname = socket.gethostname()
            ip = socket.gethostbyname(hostname)
            return ip
        except:
            return None

def main():
    config_path = Path("lidar_data/mid360_config.json")
    
    if not config_path.exists():
        print(f"[ERROR] 配置文件不存在: {config_path}")
        return False
    
    # 读取配置文件
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    print("=" * 80)
    print("配置文件修复工具")
    print("=" * 80)
    print()
    
    # 显示当前配置
    print("当前配置:")
    print(json.dumps(config, indent=2, ensure_ascii=False))
    print()
    
    # 获取本地IP
    local_ip = get_local_ip()
    print(f"检测到的本地IP: {local_ip}")
    
    # 获取设备IP
    print()
    print("请输入设备IP地址（通常为192.168.1.135，如果不知道可以先用LivoxView2查看）:")
    print("提示：如果使用LivoxView2可以连接，可以在LivoxView2中查看设备IP")
    lidar_ip = input("设备IP (直接回车使用默认192.168.1.135): ").strip()
    
    if not lidar_ip:
        lidar_ip = "192.168.1.135"  # 默认IP
        print(f"[INFO] 使用默认IP: {lidar_ip}")
    
    # 检查是否已经有lidar_ip
    try:
        host_net_info = config["MID360"]["host_net_info"][0]
        if "lidar_ip" in host_net_info:
            print(f"[WARNING] 配置文件中已有lidar_ip: {host_net_info['lidar_ip']}")
            choice = input("是否覆盖? (y/n): ").strip().lower()
            if choice != 'y':
                print("取消操作")
                return False
    except:
        pass
    
    # 更新配置
    try:
        host_net_info = config["MID360"]["host_net_info"][0]
        
        # 更新host_ip为检测到的本地IP
        if local_ip:
            old_host_ip = host_net_info.get("host_ip", "")
            if old_host_ip != local_ip:
                print(f"[INFO] 更新host_ip: {old_host_ip} -> {local_ip}")
                host_net_info["host_ip"] = local_ip
        
        # 添加lidar_ip
        host_net_info["lidar_ip"] = [lidar_ip]
        
        print()
        print("=" * 80)
        print("更新后的配置:")
        print("=" * 80)
        print(json.dumps(config, indent=2, ensure_ascii=False))
        print()
        
        # 确认保存
        choice = input("是否保存配置? (y/n): ").strip().lower()
        if choice != 'y':
            print("取消保存")
            return False
        
        # 备份原配置
        backup_path = config_path.with_suffix('.json.backup')
        import shutil
        shutil.copy(config_path, backup_path)
        print(f"[INFO] 原配置已备份到: {backup_path}")
        
        # 保存新配置
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        print(f"[OK] 配置已保存到: {config_path}")
        print()
        print("=" * 80)
        print("配置修复完成！")
        print("=" * 80)
        print("现在可以重新运行测试脚本: python test_sdk2_clean.py")
        return True
        
    except Exception as e:
        print(f"[ERROR] 更新配置失败: {e}")
        import traceback
        traceback.print_exc()
        return False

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

