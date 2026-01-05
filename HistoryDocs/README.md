# HistoryDocs - 历史文档和临时文件

本文件夹包含项目开发过程中的临时测试脚本、已废弃的文档和过渡性文件。

## 文件分类

### 临时测试脚本

- `test_sdk2_connection.py` - SDK2连接测试脚本（已集成到主程序）
- `test_real_lidar_simple.py` - 真实雷达简单测试脚本
- `test_real_lidar.py` - 真实雷达测试脚本
- `test_api.ps1`, `test_api_simple.ps1`, `test_api_en.ps1` - PowerShell API测试脚本
- `install_real_lidar.py` - 真实雷达安装脚本
- `real_lidar_diagnostic.py` - 真实雷达诊断脚本
- `livox_sdk2_simulator.py` - SDK2模拟器脚本

### OpenPyLivox相关废弃文档

**注意：** 项目已从 OpenPyLivox 迁移到 Livox 官方 SDK2，以下文档已不再适用。

- `INSTALL_OPENPYLIVOX.md` - OpenPyLivox安装说明
- `OPENPYLIVOX_MID360_TROUBLESHOOTING.md` - OpenPyLivox故障排除指南
- `REAL_LIDAR_CODE_UPDATE.md` - 真实雷达代码更新文档（基于OpenPyLivox）

### 过渡性文档

这些文档记录了开发过程中的临时步骤，现在已被正式文档替代。

- `REAL_LIDAR_TESTING_GUIDE.md` - 真实雷达测试指南（旧版）
- `REAL_LIDAR_SETUP.md` - 真实雷达设置文档（旧版）
- `README_REAL_LIDAR.md` - 真实雷达README（旧版）
- `CHECK_VS_SDK.md` - Visual Studio SDK检查文档（编译时临时使用）
- `CHECK_LIVOXVIEW_PORTS.md` - LivoxView端口检查文档（临时使用）
- `SDK2_MIGRATION_PLAN.md` - SDK2迁移计划（已完成）

### 备份文件

- `main - 副本20250914-1200.py` - main.py的备份副本

## 当前项目状态

项目已成功迁移到 **Livox 官方 SDK2**，使用以下核心文件：

- `main.py` - 主程序
- `livox_sdk2_wrapper.py` - SDK2 Python包装类
- `COMPILE_SDK2_WINDOWS.md` - SDK2编译指南（保留）
- `INSTALL.md` - 安装说明（保留）
- `POINT_CLOUD_PREVIEW.md` - 点云预览功能文档（保留）

## 清理日期

2025年1月2日

