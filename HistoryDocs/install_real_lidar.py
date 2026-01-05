#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MID-360 真实雷达安装和测试脚本
"""

import subprocess
import sys
import os

def install_openpylivox():
    """安装OpenPyLivox库"""
    print("🔧 [INSTALL] 开始安装OpenPyLivox库...")
    
    try:
        # 方法1：尝试从PyPI安装
        print("📦 [INSTALL] 尝试从PyPI安装...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "openpylivox"])
        print("✅ [INSTALL] OpenPyLivox安装成功")
        return True
    except subprocess.CalledProcessError:
        print("❌ [INSTALL] PyPI安装失败，尝试从GitHub安装...")
        
        try:
            # 方法2：从GitHub安装
            subprocess.check_call([
                sys.executable, "-m", "pip", "install", 
                "git+https://github.com/Livox-SDK/openpylivox.git"
            ])
            print("✅ [INSTALL] 从GitHub安装OpenPyLivox成功")
            return True
        except subprocess.CalledProcessError:
            print("❌ [INSTALL] GitHub安装也失败")
            return False

def test_import():
    """测试OpenPyLivox导入"""
    print("🧪 [TEST] 测试OpenPyLivox导入...")
    
    try:
        import openpylivox as opl
        print("✅ [TEST] OpenPyLivox导入成功")
        print(f"📋 [TEST] 版本信息: {opl.__version__ if hasattr(opl, '__version__') else '未知'}")
        return True
    except ImportError as e:
        print(f"❌ [TEST] OpenPyLivox导入失败: {e}")
        return False

def test_lidar_connection():
    """测试雷达连接"""
    print("🔌 [TEST] 测试雷达连接...")
    
    try:
        import openpylivox as opl
        
        # 初始化雷达
        lidar = opl.LivoxLidar()
        lidar.initialize()
        
        # 尝试连接（这里可能会失败，因为需要真实硬件）
        if lidar.connect():
            print("✅ [TEST] 雷达连接成功")
            lidar.disconnect()
            return True
        else:
            print("⚠️ [TEST] 雷达连接失败（可能是没有连接硬件）")
            return False
            
    except Exception as e:
        print(f"❌ [TEST] 雷达连接测试异常: {e}")
        return False

def main():
    """主函数"""
    print("🚀 [MAIN] MID-360 真实雷达安装和测试")
    print("=" * 50)
    
    # 检查是否已安装
    if test_import():
        print("✅ [MAIN] OpenPyLivox已安装")
    else:
        print("📦 [MAIN] 开始安装OpenPyLivox...")
        if not install_openpylivox():
            print("❌ [MAIN] 安装失败，请手动安装")
            return False
    
    # 测试导入
    if not test_import():
        print("❌ [MAIN] 导入测试失败")
        return False
    
    # 测试连接
    test_lidar_connection()
    
    print("=" * 50)
    print("✅ [MAIN] 安装和测试完成")
    print("📝 [MAIN] 现在可以运行 main.py 使用真实雷达功能")
    
    return True

if __name__ == "__main__":
    main()
