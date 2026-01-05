# OpenPyLivox与MID-360连接问题排查指南

## 当前状态

- ✅ 网络连接正常（ping成功）
- ✅ LivoxView2.0可以正常连接
- ❌ OpenPyLivox无法连接（所有端口配置都失败）

## 已尝试的端口配置

1. MID-360雷达端端口（56300/56100）- **优先尝试**
2. MID-360主机端端口（56301/56101）
3. 混合配置（56300/56101）
4. 混合配置（56301/56100）
5. 标准端口（56000/56001）

## 可能的原因

### 1. OpenPyLivox库兼容性问题

OpenPyLivox库最初是为Mid-40设计的，可能不完全支持MID-360。

**检查方法：**
- 查看OpenPyLivox的GitHub仓库：https://github.com/Livox-SDK/openpylivox
- 查看README和Issues，确认是否有MID-360的支持说明
- 查看是否有其他用户报告类似问题

### 2. 需要特殊的初始化步骤

可能需要在连接前执行某些初始化操作。

**建议：**
- 查看OpenPyLivox的示例代码
- 检查是否需要先调用其他方法

### 3. 端口配置理解不同

OpenPyLivox的`connect`方法可能对参数的理解与官方SDK不同。

**建议：**
- 查看OpenPyLivox的源代码，确认`connect`方法的实现
- 对比LivoxView2.0和OpenPyLivox的端口使用方式

## 替代方案

### 方案1：使用Livox官方SDK2

如果OpenPyLivox无法工作，可以考虑：
1. 使用Livox官方SDK2（C++）
2. 创建Python绑定或使用ctypes调用C++库
3. 或者使用现有的Python绑定（如果有）

### 方案2：继续使用模拟器

在真实硬件连接问题解决之前，可以继续使用模拟器模式进行开发和测试。

### 方案3：联系OpenPyLivox维护者

在OpenPyLivox的GitHub仓库提交Issue，询问MID-360的支持情况。

## 下一步操作

1. **检查OpenPyLivox的GitHub仓库**
   - 查看是否有MID-360的支持说明
   - 查看Issues中是否有类似问题

2. **查看OpenPyLivox的示例代码**
   - 查找是否有MID-360的示例
   - 对比我们的代码与示例代码的差异

3. **测试其他连接方式**
   - 尝试只使用`auto_connect()`，不手动指定端口
   - 尝试不同的初始化参数

4. **考虑使用官方SDK2**
   - 如果OpenPyLivox确实不支持MID-360，考虑使用官方SDK2

## 当前配置信息

- 雷达IP: 192.168.1.135
- 电脑IP: 192.168.1.47
- LivoxView2.0点云端口: 56301（主机端）
- MID-360雷达端命令端口: 56100
- MID-360雷达端点云端口: 56300

