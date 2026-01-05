#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MID-360 真实雷达测试脚本
用于测试真实雷达的连接和采样功能
"""

import time
import json
from pathlib import Path

def test_real_lidar():
    """测试真实雷达功能"""
    print("🚀 [TEST] 开始测试真实雷达功能")
    print("=" * 50)
    
    try:
        import openpylivox as opl
        print("✅ [TEST] OpenPyLivox库导入成功")
    except ImportError:
        print("❌ [TEST] OpenPyLivox库未安装，请先运行 install_real_lidar.py")
        return False
    
    # 初始化雷达
    print("🔧 [TEST] 初始化雷达...")
    lidar = opl.LivoxLidar()
    lidar.initialize()
    
    # 连接雷达
    print("🔌 [TEST] 尝试连接雷达...")
    if not lidar.connect():
        print("❌ [TEST] 雷达连接失败，请检查：")
        print("   1. 雷达是否通过网线连接到电脑")
        print("   2. 网络配置是否正确")
        print("   3. 雷达IP地址是否正确")
        return False
    
    print("✅ [TEST] 雷达连接成功")
    
    # 开始采样
    print("📡 [TEST] 开始5秒采样...")
    lidar.start_sampling()
    
    # 收集数据
    all_points = []
    start_time = time.time()
    
    while time.time() - start_time < 5.0:
        try:
            point_cloud = lidar.get_point_cloud()
            if point_cloud:
                all_points.extend(point_cloud)
                print(f"📊 [TEST] 已采集 {len(point_cloud)} 个点，总计 {len(all_points)} 个点")
        except Exception as e:
            print(f"⚠️ [TEST] 获取点云数据异常: {e}")
        
        time.sleep(0.1)
    
    # 停止采样
    print("🛑 [TEST] 停止采样...")
    lidar.stop_sampling()
    
    # 保存数据
    if all_points:
        print(f"💾 [TEST] 保存 {len(all_points)} 个点到文件...")
        
        # 创建数据目录
        data_dir = Path("lidar_data")
        data_dir.mkdir(exist_ok=True)
        
        # 保存原始数据
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = f"real_lidar_test_{timestamp}.json"
        filepath = data_dir / filename
        
        # 转换数据格式
        data = []
        for point in all_points:
            if len(point) >= 4:  # x, y, z, intensity
                data.append({
                    "x": float(point[0]),
                    "y": float(point[1]),
                    "z": float(point[2]),
                    "intensity": float(point[3]),
                    "timestamp": time.time()
                })
        
        # 保存到文件
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        print(f"✅ [TEST] 数据已保存到: {filepath}")
        print(f"📈 [TEST] 共采集了 {len(data)} 个有效点")
    else:
        print("❌ [TEST] 没有采集到任何数据")
    
    # 断开连接
    print("🔌 [TEST] 断开雷达连接...")
    lidar.disconnect()
    
    print("=" * 50)
    print("✅ [TEST] 真实雷达测试完成")
    return True

def main():
    """主函数"""
    print("🧪 [MAIN] MID-360 真实雷达功能测试")
    print("请确保雷达已通过网线连接到电脑")
    print("按 Enter 键开始测试...")
    input()
    
    success = test_real_lidar()
    
    if success:
        print("🎉 [MAIN] 测试成功！现在可以使用真实雷达功能了")
    else:
        print("❌ [MAIN] 测试失败，请检查硬件连接和配置")

if __name__ == "__main__":
    main()
