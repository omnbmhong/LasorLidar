#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简单的真实雷达测试脚本
"""

import time
import requests
import json

def test_api_connection():
    """测试API连接"""
    print("🔌 [TEST] 测试API连接...")
    
    try:
        # 测试基本连接
        response = requests.get("http://localhost:8000/")
        if response.status_code == 200:
            print("✅ [TEST] API连接成功")
            return True
        else:
            print(f"❌ [TEST] API连接失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ [TEST] API连接异常: {e}")
        return False

def test_livox_available():
    """测试OpenPyLivox库状态"""
    print("📚 [TEST] 检查OpenPyLivox库状态...")
    
    try:
        response = requests.get("http://localhost:8000/api/livox_available")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ [TEST] OpenPyLivox状态: {data['message']}")
            return data['livox_available']
        else:
            print(f"❌ [TEST] 获取库状态失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ [TEST] 获取库状态异常: {e}")
        return False

def test_device_type_switch():
    """测试设备类型切换"""
    print("🔄 [TEST] 测试设备类型切换...")
    
    try:
        # 切换到真实雷达模式
        response = requests.post("http://localhost:8000/api/switch_device_type", 
                               params={"device_type": "real_lidar"})
        if response.status_code == 200:
            data = response.json()
            print(f"✅ [TEST] 切换到真实雷达: {data['message']}")
            return True
        else:
            print(f"❌ [TEST] 切换设备类型失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ [TEST] 切换设备类型异常: {e}")
        return False

def test_real_lidar_connection(ip="192.168.1.10", port=56000):
    """测试真实雷达连接"""
    print(f"🔌 [TEST] 测试真实雷达连接 {ip}:{port}...")
    
    try:
        response = requests.post("http://localhost:8000/api/connect", 
                               params={"ip": ip, "port": port})
        if response.status_code == 200:
            data = response.json()
            print(f"✅ [TEST] 雷达连接: {data['message']}")
            return data['success']
        else:
            print(f"❌ [TEST] 雷达连接失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ [TEST] 雷达连接异常: {e}")
        return False

def test_real_lidar_sampling():
    """测试真实雷达采样"""
    print("📡 [TEST] 测试真实雷达采样...")
    
    try:
        # 开始采样
        response = requests.post("http://localhost:8000/api/start_sampling")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ [TEST] 开始采样: {data['message']}")
            
            if data['success']:
                print("⏳ [TEST] 等待5秒采样完成...")
                time.sleep(6)  # 等待采样完成
                
                # 检查状态
                status_response = requests.get("http://localhost:8000/api/status")
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    print(f"📊 [TEST] 采样状态: {status_data}")
                    return True
                else:
                    print("❌ [TEST] 获取状态失败")
                    return False
            else:
                print("❌ [TEST] 采样启动失败")
                return False
        else:
            print(f"❌ [TEST] 采样请求失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ [TEST] 采样测试异常: {e}")
        return False

def main():
    """主函数"""
    print("🧪 [MAIN] 真实雷达功能测试")
    print("=" * 50)
    
    # 测试步骤
    tests = [
        ("API连接", test_api_connection),
        ("OpenPyLivox库状态", test_livox_available),
        ("设备类型切换", test_device_type_switch),
        ("真实雷达连接", lambda: test_real_lidar_connection()),
        ("真实雷达采样", test_real_lidar_sampling),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n🔍 [TEST] 执行测试: {test_name}")
        try:
            result = test_func()
            results.append((test_name, result))
            if result:
                print(f"✅ [TEST] {test_name} 通过")
            else:
                print(f"❌ [TEST] {test_name} 失败")
        except Exception as e:
            print(f"❌ [TEST] {test_name} 异常: {e}")
            results.append((test_name, False))
    
    # 显示测试结果
    print("\n" + "=" * 50)
    print("📋 [MAIN] 测试结果总结")
    print("=" * 50)
    
    passed = 0
    for test_name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\n📊 [MAIN] 通过率: {passed}/{len(results)} ({passed/len(results)*100:.1f}%)")
    
    if passed == len(results):
        print("🎉 [MAIN] 所有测试通过！真实雷达功能正常")
    else:
        print("⚠️ [MAIN] 部分测试失败，请检查配置")

if __name__ == "__main__":
    main()
