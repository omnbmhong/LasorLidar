#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Livox SDK2 连接测试脚本
用于测试Livox官方SDK2的Python绑定和连接功能

步骤1：测试SDK2库的加载和基本API调用
"""

import os
import sys
import ctypes
from pathlib import Path

# 设置Windows控制台编码为UTF-8
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

# 添加项目路径
project_root = Path(__file__).parent
sdk2_path = project_root / "livox_development" / "Livox-SDK2"

print("=" * 60)
print("Livox SDK2 连接测试脚本")
print("=" * 60)
print(f"项目根目录: {project_root}")
print(f"SDK2路径: {sdk2_path}")
print()

# 步骤1：检查SDK2是否存在
print("步骤1: 检查Livox SDK2是否存在...")
if not sdk2_path.exists():
    print(f"[ERROR] SDK2路径不存在: {sdk2_path}")
    print("   请确保Livox-SDK2已下载到正确位置")
    sys.exit(1)
print(f"[OK] SDK2路径存在: {sdk2_path}")

# 步骤2：检查SDK2是否已编译
print("\n步骤2: 检查SDK2是否已编译...")
build_path = sdk2_path / "build"
if not build_path.exists():
    print(f"[WARNING] SDK2未编译，build目录不存在: {build_path}")
    print("   需要先编译SDK2:")
    print("   cd livox_development/Livox-SDK2")
    print("   mkdir build && cd build")
    print("   cmake ..")
    print("   cmake --build .")
    sys.exit(1)
print(f"[OK] build目录存在: {build_path}")

# 步骤3：查找SDK2库文件
print("\n步骤3: 查找SDK2库文件...")
# Windows: .dll, Linux: .so, macOS: .dylib
lib_extensions = [".dll", ".so", ".dylib"]
lib_files = []

for ext in lib_extensions:
    # 查找所有可能的库文件
    for lib_file in build_path.rglob(f"*livox*{ext}"):
        lib_files.append(lib_file)
    for lib_file in build_path.rglob(f"*sdk*{ext}"):
        lib_files.append(lib_file)

if not lib_files:
    print(f"[ERROR] 未找到SDK2库文件（查找扩展名: {lib_extensions}）")
    print(f"   在目录中查找: {build_path}")
    print("   可能需要重新编译SDK2")
    sys.exit(1)

print(f"[OK] 找到 {len(lib_files)} 个可能的库文件:")
for lib_file in lib_files[:5]:  # 只显示前5个
    print(f"   - {lib_file}")

# 选择第一个库文件进行测试
test_lib = lib_files[0]
print(f"\n使用库文件: {test_lib}")

# 步骤4：尝试加载库
print("\n步骤4: 尝试加载SDK2库...")
lib = None
try:
    if sys.platform == "win32":
        # Windows: 尝试WinDLL（stdcall调用约定）
        try:
            lib = ctypes.WinDLL(str(test_lib))
            print(f"[OK] 使用WinDLL加载成功: {test_lib}")
        except:
            # 如果WinDLL失败，尝试CDLL（cdecl调用约定）
            lib = ctypes.CDLL(str(test_lib))
            print(f"[OK] 使用CDLL加载成功: {test_lib}")
    else:
        # Linux/macOS
        lib = ctypes.CDLL(str(test_lib))
        print(f"[OK] 库文件加载成功: {test_lib}")
except Exception as e:
    print(f"[ERROR] 库文件加载失败: {e}")
    print("   可能的原因:")
    print("   1. 库文件格式不正确")
    print("   2. 缺少依赖库")
    print("   3. 架构不匹配（32位/64位）")
    sys.exit(1)

# 步骤4.5：尝试列出所有导出符号（Windows）
if sys.platform == "win32":
    print("\n步骤4.5: 尝试列出库中的导出符号...")
    try:
        # 使用pefile库（如果可用）或直接尝试常见函数名
        import subprocess
        import shutil
        
        # 尝试使用objdump或dumpbin（如果可用）
        found_symbols = []
        
        # 直接尝试访问一些可能的函数名变体
        test_names = [
            "LivoxLidarSdkInit",
            "?LivoxLidarSdkInit@@",  # C++名称修饰的可能形式
            "_LivoxLidarSdkInit",     # C名称修饰
            "LivoxLidarSdkInit@",    # stdcall
        ]
        
        for name in test_names:
            try:
                func = getattr(lib, name)
                found_symbols.append(name)
            except:
                pass
        
        if found_symbols:
            print(f"   找到 {len(found_symbols)} 个可能的符号: {found_symbols}")
        else:
            print("   [WARNING] 无法自动列出符号，将尝试直接访问函数名")
    except Exception as e:
        print(f"   [WARNING] 无法列出符号: {e}")

# 步骤5：检查关键API函数
print("\n步骤5: 检查关键API函数...")
required_functions = [
    "LivoxLidarSdkInit",
    "LivoxLidarSdkStart",
    "LivoxLidarSdkUninit",
    "SetLivoxLidarPointCloudCallBack",
]

# 也尝试C++名称修饰的版本（如果有默认参数）
cpp_variants = {
    "LivoxLidarSdkInit": [
        "LivoxLidarSdkInit",
        "?LivoxLidarSdkInit@@YA_NPBD0PBULivoxLidarLoggerCfgInfo@@@Z",  # 可能的C++名称
    ]
}

missing_functions = []
found_functions = []

for func_name in required_functions:
    found = False
    # 先尝试原始名称
    try:
        func = getattr(lib, func_name)
        print(f"[OK] 找到函数: {func_name}")
        found_functions.append(func_name)
        found = True
    except AttributeError:
        # 如果原始名称失败，尝试C++变体
        if func_name in cpp_variants:
            for variant in cpp_variants[func_name]:
                try:
                    func = getattr(lib, variant)
                    print(f"[OK] 找到函数（C++变体）: {variant} -> {func_name}")
                    found_functions.append(func_name)
                    found = True
                    break
                except:
                    pass
    
    if not found:
        print(f"[ERROR] 未找到函数: {func_name}")
        missing_functions.append(func_name)

if missing_functions:
    print(f"\n[WARNING] 缺少 {len(missing_functions)} 个关键函数")
    print("   可能需要检查库文件是否正确编译")
    print("   或者需要查看SDK2的头文件，确认函数名称")
else:
    print("\n[OK] 所有关键函数都存在")

# 步骤6：检查配置文件
print("\n步骤6: 检查MID-360配置文件...")
config_file = sdk2_path / "samples" / "livox_lidar_quick_start" / "mid360_config.json"
if not config_file.exists():
    print(f"❌ 配置文件不存在: {config_file}")
    sys.exit(1)
print(f"[OK] 配置文件存在: {config_file}")

# 读取配置文件内容
try:
    import json
    with open(config_file, 'r', encoding='utf-8') as f:
        config = json.load(f)
    print("[OK] 配置文件格式正确")
    print(f"   配置内容: {json.dumps(config, indent=2, ensure_ascii=False)}")
except Exception as e:
    print(f"[ERROR] 读取配置文件失败: {e}")
    sys.exit(1)

print("\n" + "=" * 60)
print("步骤1完成：SDK2库检查和加载测试")
print("=" * 60)
print("\n下一步：")
print("1. 如果所有检查都通过，可以继续测试SDK2的初始化")
print("2. 如果库文件加载失败，需要检查编译和依赖")
print("3. 如果缺少函数，需要检查库文件是否正确")

