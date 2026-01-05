#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MID-360 真实雷达诊断工具
用于测试和诊断真实雷达的连接和功能
"""

import time
import json
import sys
from pathlib import Path

def check_openpylivox():
    """检查OpenPyLivox库"""
    print("🔍 [DIAGNOSTIC] 检查OpenPyLivox库...")
    
    try:
        import openpylivox as opl
        print("✅ [DIAGNOSTIC] OpenPyLivox库已安装")
        
        # 检查版本信息
        if hasattr(opl, '__version__'):
            print(f"📋 [DIAGNOSTIC] 版本: {opl.__version__}")
        else:
            print("📋 [DIAGNOSTIC] 版本信息不可用")
        
        # 检查可用的类
        print("🔧 [DIAGNOSTIC] 检查可用的类...")
        available_classes = []
        
        for attr_name in dir(opl):
            attr = getattr(opl, attr_name)
            if isinstance(attr, type) and 'Livox' in attr_name:
                available_classes.append(attr_name)
                print(f"  - {attr_name}")
        
        if not available_classes:
            print("⚠️ [DIAGNOSTIC] 未找到Livox相关类")
        
        return True, available_classes
        
    except ImportError as e:
        print(f"❌ [DIAGNOSTIC] OpenPyLivox库未安装: {e}")
        return False, []

def test_lidar_classes(available_classes):
    """测试可用的雷达类"""
    print("\n🧪 [DIAGNOSTIC] 测试雷达类...")
    
    try:
        import openpylivox as opl
        
        for class_name in available_classes:
            print(f"\n🔧 [DIAGNOSTIC] 测试 {class_name}...")
            
            try:
                # 尝试实例化类
                if class_name == 'LivoxMid360':
                    # 尝试不同的初始化方式
                    try:
                        lidar = opl.LivoxMid360("192.168.1.10")
                        print(f"✅ [DIAGNOSTIC] {class_name} 实例化成功 (带IP参数)")
                    except Exception as e1:
                        try:
                            lidar = opl.LivoxMid360()
                            print(f"✅ [DIAGNOSTIC] {class_name} 实例化成功 (无参数)")
                        except Exception as e2:
                            print(f"❌ [DIAGNOSTIC] {class_name} 实例化失败: {e1}, {e2}")
                            continue
                else:
                    lidar = getattr(opl, class_name)()
                    print(f"✅ [DIAGNOSTIC] {class_name} 实例化成功")
                
                # 检查可用方法
                methods = [method for method in dir(lidar) if not method.startswith('_')]
                print(f"📋 [DIAGNOSTIC] {class_name} 可用方法: {methods}")
                
                # 检查关键方法
                key_methods = ['connect', 'disconnect', 'start', 'stop', 'get_point_cloud', 'get_data']
                for method in key_methods:
                    if hasattr(lidar, method):
                        print(f"  ✅ {method}")
                    else:
                        print(f"  ❌ {method}")
                
            except Exception as e:
                print(f"❌ [DIAGNOSTIC] 测试 {class_name} 失败: {e}")
    
    except Exception as e:
        print(f"❌ [DIAGNOSTIC] 测试雷达类失败: {e}")

def test_network_connection(ip="192.168.1.10", port=56000):
    """测试网络连接"""
    print(f"\n🌐 [DIAGNOSTIC] 测试网络连接 {ip}:{port}...")
    
    try:
        import socket
        
        # 创建socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)  # 5秒超时
        
        # 尝试连接
        result = sock.connect_ex((ip, port))
        sock.close()
        
        if result == 0:
            print(f"✅ [DIAGNOSTIC] 网络连接成功 {ip}:{port}")
            return True
        else:
            print(f"❌ [DIAGNOSTIC] 网络连接失败 {ip}:{port} (错误代码: {result})")
            return False
            
    except Exception as e:
        print(f"❌ [DIAGNOSTIC] 网络连接测试异常: {e}")
        return False

def test_lidar_connection(ip="192.168.1.10"):
    """测试雷达连接"""
    print(f"\n🔌 [DIAGNOSTIC] 测试雷达连接 {ip}...")
    
    try:
        import openpylivox as opl
        
        # 尝试不同的连接方式
        connection_methods = [
            ("LivoxMid360", lambda: opl.LivoxMid360(ip)),
            ("LivoxLidar", lambda: opl.LivoxLidar()),
        ]
        
        for method_name, create_func in connection_methods:
            print(f"\n🔧 [DIAGNOSTIC] 尝试 {method_name}...")
            
            try:
                lidar = create_func()
                
                # 尝试连接
                if hasattr(lidar, 'connect'):
                    if lidar.connect():
                        print(f"✅ [DIAGNOSTIC] {method_name} 连接成功")
                        
                        # 测试基本功能
                        if hasattr(lidar, 'start'):
                            print("🧪 [DIAGNOSTIC] 测试start()方法...")
                            lidar.start()
                            time.sleep(1)
                            lidar.stop()
                            print("✅ [DIAGNOSTIC] start/stop测试成功")
                        
                        # 断开连接
                        if hasattr(lidar, 'disconnect'):
                            lidar.disconnect()
                            print("✅ [DIAGNOSTIC] 断开连接成功")
                        
                        return True
                    else:
                        print(f"❌ [DIAGNOSTIC] {method_name} 连接失败")
                else:
                    print(f"❌ [DIAGNOSTIC] {method_name} 没有connect方法")
                    
            except Exception as e:
                print(f"❌ [DIAGNOSTIC] {method_name} 测试失败: {e}")
        
        return False
        
    except Exception as e:
        print(f"❌ [DIAGNOSTIC] 雷达连接测试异常: {e}")
        return False

def generate_diagnostic_report():
    """生成诊断报告"""
    print("\n📊 [DIAGNOSTIC] 生成诊断报告...")
    
    report = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "openpylivox_available": False,
        "available_classes": [],
        "network_connection": False,
        "lidar_connection": False,
        "recommendations": []
    }
    
    # 检查OpenPyLivox
    livox_available, classes = check_openpylivox()
    report["openpylivox_available"] = livox_available
    report["available_classes"] = classes
    
    if livox_available:
        # 测试雷达类
        test_lidar_classes(classes)
        
        # 测试网络连接
        network_ok = test_network_connection()
        report["network_connection"] = network_ok
        
        if network_ok:
            # 测试雷达连接
            lidar_ok = test_lidar_connection()
            report["lidar_connection"] = lidar_ok
        else:
            report["recommendations"].append("检查网络连接和IP配置")
    else:
        report["recommendations"].append("安装OpenPyLivox库: pip install openpylivox")
    
    # 保存报告
    report_file = Path("lidar_diagnostic_report.json")
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"📄 [DIAGNOSTIC] 诊断报告已保存到: {report_file}")
    
    # 显示总结
    print("\n" + "="*50)
    print("📋 [DIAGNOSTIC] 诊断总结")
    print("="*50)
    print(f"OpenPyLivox库: {'✅ 已安装' if report['openpylivox_available'] else '❌ 未安装'}")
    print(f"可用类: {', '.join(report['available_classes']) if report['available_classes'] else '无'}")
    print(f"网络连接: {'✅ 正常' if report['network_connection'] else '❌ 失败'}")
    print(f"雷达连接: {'✅ 成功' if report['lidar_connection'] else '❌ 失败'}")
    
    if report["recommendations"]:
        print("\n💡 [DIAGNOSTIC] 建议:")
        for i, rec in enumerate(report["recommendations"], 1):
            print(f"  {i}. {rec}")
    
    return report

def main():
    """主函数"""
    print("🔧 [MAIN] MID-360 真实雷达诊断工具")
    print("="*50)
    
    # 获取IP地址
    ip = input("请输入雷达IP地址 (默认: 192.168.1.10): ").strip()
    if not ip:
        ip = "192.168.1.10"
    
    print(f"🎯 [MAIN] 使用IP地址: {ip}")
    
    # 生成诊断报告
    report = generate_diagnostic_report()
    
    # 根据结果给出建议
    if report["lidar_connection"]:
        print("\n🎉 [MAIN] 诊断完成！雷达连接正常，可以开始使用")
    elif report["network_connection"]:
        print("\n⚠️ [MAIN] 网络连接正常，但雷达连接失败，请检查雷达状态")
    else:
        print("\n❌ [MAIN] 网络连接失败，请检查网络配置")

if __name__ == "__main__":
    main()
