# Master.py 精简版功能说明文档

## 概述

`master.py` 是 MID-360 激光雷达控制系统的精简版本，专注于真实雷达的核心功能。该版本移除了所有模拟器相关代码，仅保留连接、读取点云数据和断开连接三个核心 API。

**代码行数**: 约 663 行  
**主要特点**: 简洁、高效、遵循 Livox 官方 SDK2 示例代码规范

---

## 主要代码结构

### 1. 导入模块和依赖

```python
# 核心库
import ctypes          # 用于调用 C 库
import json            # JSON 配置文件处理
import logging         # 日志系统
import socket          # 网络 IP 检测
import threading       # 多线程支持
import time            # 时间处理

# 第三方库
import uvicorn         # ASGI 服务器
from fastapi import FastAPI, HTTPException  # Web API 框架
from fastapi.middleware.cors import CORSMiddleware  # CORS 支持

# 项目模块
from livox_sdk2_wrapper import LivoxSDK2Wrapper  # Livox SDK2 包装类
```

**功能说明**:
- 导入必要的标准库和第三方库
- 导入 Livox SDK2 包装类，用于与真实雷达通信

---

### 2. 数据模型定义

#### 2.1 `LidarPoint` 数据类

```python
@dataclass
class LidarPoint:
    x: float          # X 坐标（米）
    y: float          # Y 坐标（米）
    z: float          # Z 坐标（米）
    intensity: float  # 反射强度
    timestamp: float  # 时间戳
```

**功能说明**:
- 定义单个点云数据点的数据结构
- 包含坐标、反射强度和时间戳信息

#### 2.2 `LidarStatus` 数据类

```python
@dataclass
class LidarStatus:
    connected: bool = False    # 连接状态
    sampling: bool = False     # 采样状态
    point_count: int = 0      # 点云数量
```

**功能说明**:
- 定义雷达状态信息
- 用于跟踪连接、采样状态和点云数量

---

### 3. 真实雷达控制器 (`RealLidarController`)

这是整个系统的核心类，负责与 Livox MID-360 雷达的所有交互。

#### 3.1 初始化方法 `__init__()`

**功能**:
- 创建 `LivoxSDK2Wrapper` 实例
- 初始化连接状态、采样状态、点云数据列表
- 初始化设备句柄和配置路径

**关键属性**:
- `self.sdk`: SDK2 包装类实例
- `self.connected`: 连接状态标志
- `self.sampling`: 采样状态标志
- `self.point_cloud_data`: 点云数据列表
- `self.device_handle`: 设备句柄

---

#### 3.2 连接方法 `connect(ip, port)`

**功能**: 连接真实雷达并初始化 SDK

**主要步骤**:

1. **IP 地址检测**
   - 调用 `_get_local_ip()` 获取与雷达在同一网段的 PC IP 地址
   - 使用 UDP 连接方法或 hostname 方法

2. **配置文件处理**
   - 读取或创建 `lidar_data/mid360_config.json`
   - 如果配置文件已存在，保留现有的 `host_ip`（避免覆盖用户手动配置）
   - 更新 `lidar_ip` 为当前连接的雷达 IP
   - 确保所有必要的端口和配置项存在

3. **SDK 初始化**
   - 调用 `sdk.init(config_path)` 初始化 SDK
   - 按照官方示例顺序设置回调函数：
     - 先设置点云数据回调 `set_point_cloud_callback()`
     - 再设置设备信息变化回调 `set_info_change_callback()`
   - 等待 1 秒让 SDK 有机会检测设备

4. **返回结果**
   - 成功：返回 `True`，设置 `self.connected = True`
   - 失败：返回 `False`，记录错误日志

**关键特性**:
- 遵循 Livox 官方示例代码的初始化顺序
- 智能保留现有配置文件中的 `host_ip`
- 自动检测并配置网络参数

---

#### 3.3 断开方法 `disconnect()`

**功能**: 断开雷达连接，保存并清空点云数据

**主要步骤**:

1. **停止采样**
   - 如果正在采样，调用 `stop_sampling_data()` 停止

2. **保存数据**
   - 如果有点云数据，调用 `_save_points_to_file()` 保存到文件
   - 文件保存在 `lidar_data/` 目录下
   - 文件名格式：`real_lidar_{point_count}points_{timestamp}.json`

3. **清空数据**
   - 清空 `self.point_cloud_data` 列表

4. **SDK 反初始化**
   - 调用 `sdk.uninit()` 断开 SDK 连接
   - 重置连接和采样状态标志

**关键特性**:
- 自动保存数据，防止数据丢失
- 清理内存，释放资源

---

#### 3.4 开始采样方法 `start_sampling_data()`

**功能**: 启动雷达采样（按照官方示例，工作模式在回调中设置）

**主要步骤**:

1. **检查连接状态**
   - 验证雷达是否已连接
   - 验证 SDK 是否已初始化

2. **设置采样标志**
   - 设置 `self.sampling = True`
   - 实际的工作模式设置会在 `_on_lidar_info_change()` 回调中完成

**关键特性**:
- 遵循官方示例：工作模式设置在 `LidarInfoChangeCallback` 中完成
- 不需要手动调用 `EnableLivoxLidarPointSend`（设置工作模式为 Normal 后自动启用）

---

#### 3.5 停止采样方法 `stop_sampling_data()`

**功能**: 停止雷达采样，保存并清空点云数据

**主要步骤**:

1. **检查采样状态**
   - 如果未在采样，直接返回

2. **停止采样**
   - 设置 `self.sampling = False`

3. **保存并清空数据**
   - 保存当前点云数据到文件
   - 清空 `self.point_cloud_data` 列表

**关键特性**:
- 自动保存数据
- 清理内存

---

#### 3.6 设备信息变化回调 `_on_lidar_info_change(handle, info)`

**功能**: 处理设备检测回调（按照官方示例代码）

**主要步骤**:

1. **解析设备信息**
   - 从 `info` 结构体中提取设备序列号（SN）和 IP 地址

2. **保存设备句柄**
   - 保存 `handle` 到 `self.device_handle`
   - 同时保存到 SDK 实例中

3. **设置工作模式**
   - 调用 `sdk.set_work_mode(handle, kLivoxLidarNormal)`
   - 按照官方示例，设置工作模式为 Normal 后，点云数据会自动开始发送
   - 不需要单独调用 `EnableLivoxLidarPointSend`

**关键特性**:
- 完全遵循 Livox 官方示例代码的写法
- 工作模式设置成功后，点云数据自动开始发送

---

#### 3.7 点云数据回调 `_on_point_cloud_data(handle, dev_type, packet)`

**功能**: 处理接收到的点云数据包

**主要步骤**:

1. **检查采样状态**
   - 如果 `self.sampling = False`，不处理数据

2. **解析点云数据包**
   - 调用 `_parse_point_cloud_packet()` 解析数据包

3. **存储点云数据**
   - 将解析后的点添加到 `self.point_cloud_data` 列表
   - 每 1000 个点记录一次日志

**关键特性**:
- 实时接收和存储点云数据
- 根据采样状态决定是否处理数据

---

#### 3.8 点云数据包解析 `_parse_point_cloud_packet(packet)`

**功能**: 解析 Livox SDK2 的点云数据包

**支持的数据类型**:

1. **高精度笛卡尔坐标** (`kLivoxLidarCartesianCoordinateHighData`)
   - 每个点 14 字节
   - X, Y, Z: int32（单位：毫米，转换为米）
   - Reflectivity: uint8

2. **低精度笛卡尔坐标** (`kLivoxLidarCartesianCoordinateLowData`)
   - 每个点 7 字节
   - X, Y, Z: int16（单位：厘米，转换为米）
   - Reflectivity: uint8

**关键特性**:
- 支持高精度和低精度两种数据格式
- 自动进行单位转换（毫米/厘米 → 米）

---

#### 3.9 保存点云数据 `_save_points_to_file()`

**功能**: 将点云数据保存到 JSON 文件

**文件格式**:
- **目录**: `lidar_data/`
- **文件名**: `real_lidar_{point_count}points_{timestamp}.json`
- **内容**: JSON 格式，包含时间戳、点数和点云数据数组

**JSON 结构**:
```json
{
  "timestamp": "20240104_120000",
  "point_count": 10000,
  "device_type": "real_lidar",
  "points": [
    {
      "x": 1.234,
      "y": 2.345,
      "z": 3.456,
      "intensity": 128,
      "timestamp": 1704355200.123
    },
    ...
  ]
}
```

**关键特性**:
- 自动生成带时间戳的文件名
- 包含点数信息，便于识别
- 使用 UTF-8 编码，支持中文

---

#### 3.10 获取本地 IP `_get_local_ip(target_ip)`

**功能**: 获取与目标 IP 在同一网段的本地 IP 地址

**方法**:

1. **UDP 连接方法**（优先）
   - 通过 UDP 连接到 `8.8.8.8:80` 获取本地 IP
   - 验证是否与目标 IP 在同一网段（前 3 段相同）

2. **Hostname 方法**（备选）
   - 通过 `socket.gethostname()` 获取所有 IP 地址
   - 筛选与目标 IP 在同一网段的 IP

**关键特性**:
- 自动检测本地 IP，无需手动配置
- 确保与雷达在同一网段

---

#### 3.11 状态查询方法

- `get_point_count()`: 返回当前点云数量
- `get_status_info()`: 返回完整状态信息（连接状态、采样状态、点云数量）

---

### 4. 日志系统配置

#### `setup_logging()`

**功能**: 配置日志系统

**配置项**:
- **日志目录**: `logs/`
- **日志文件名**: `lidar_control_{timestamp}.log`
- **日志级别**: INFO（文件和控制台）
- **日志格式**: `%(asctime)s [%(levelname)s] %(message)s`

**关键特性**:
- 同时输出到文件和控制台
- 自动生成带时间戳的日志文件

---

### 5. FastAPI 应用和 API 路由

#### 5.1 应用初始化

```python
app = FastAPI(title="MID-360激光雷达控制系统", version="1.0.0")
```

**中间件**:
- CORS 中间件：允许跨域请求

**控制器实例**:
- `lidar_controller = RealLidarController()`: 创建真实雷达控制器实例

---

#### 5.2 API 路由

##### `/` (GET)

**功能**: 根路径，返回系统信息

**响应**:
```json
{
  "message": "MID-360激光雷达控制系统 - 精简版",
  "version": "1.0.0"
}
```

---

##### `/api/connect` (POST)

**功能**: 连接真实雷达并启动采样

**参数**:
- `ip` (str, 可选): 雷达 IP 地址，默认 `"192.168.1.135"`
- `port` (int, 可选): 端口，默认 `8000`（SDK2 使用配置文件，此参数保留兼容性）

**流程**:
1. 调用 `lidar_controller.connect(ip, port)` 连接雷达
2. 连接成功后，调用 `lidar_controller.start_sampling_data()` 启动采样
3. 工作模式设置会在设备信息变化回调中自动完成

**响应**:
```json
{
  "success": true,
  "message": "雷达连接成功，采样已启动",
  "status": {
    "connected": true,
    "sampling": true,
    "point_count": 0
  }
}
```

**关键特性**:
- 连接和采样一步完成
- 遵循官方示例，工作模式在回调中设置

---

##### `/api/status` (GET)

**功能**: 获取雷达状态和点云数量

**响应**:
```json
{
  "connected": true,
  "sampling": true,
  "point_count": 12345
}
```

**用途**:
- 实时查询连接状态
- 实时查询采样状态
- 实时查询点云数量

---

##### `/api/disconnect` (POST)

**功能**: 断开雷达连接

**流程**:
1. 停止采样（如果正在采样）
2. 保存当前所有点云数据到 `lidar_data/` 目录
3. 清空点云数据列表
4. 断开 SDK 连接

**响应**:
```json
{
  "success": true,
  "message": "雷达断开成功，数据已保存并清空"
}
```

**关键特性**:
- 自动保存数据，防止数据丢失
- 自动清空内存，释放资源

---

### 6. 主函数

#### `main()`

**功能**: 启动 FastAPI 服务器

**配置**:
- **主机**: `0.0.0.0`（监听所有网络接口）
- **端口**: `8000`
- **重载**: `False`（生产模式）
- **日志级别**: `info`

**启动命令**:
```bash
python master.py
```

---

## 配置文件说明

### `lidar_data/mid360_config.json`

**功能**: Livox SDK2 配置文件

**结构**:
```json
{
  "master_sdk": true,
  "MID360": {
    "lidar_net_info": {
      // 雷达网络信息（端口配置）
    },
    "host_net_info": [{
      "lidar_ip": ["192.168.1.135"],  // 雷达 IP 地址
      "host_ip": "192.168.1.47",      // PC IP 地址
      "multicast_ip": "224.1.1.5",    // 多播 IP
      // 主机网络信息（端口配置）
    }]
  }
}
```

**关键特性**:
- 程序会自动读取现有配置文件
- 如果 `host_ip` 已存在，会保留（不覆盖）
- 只更新 `lidar_ip` 为当前连接的雷达 IP

---

## 数据流程

### 连接和采样流程

```
1. 客户端调用 /api/connect
   ↓
2. RealLidarController.connect()
   - 检测本地 IP
   - 读取/创建配置文件
   - 初始化 SDK
   - 设置回调函数
   ↓
3. RealLidarController.start_sampling_data()
   - 设置 sampling = True
   ↓
4. SDK 检测到设备
   ↓
5. _on_lidar_info_change() 回调触发
   - 保存设备句柄
   - 设置工作模式为 Normal
   ↓
6. 点云数据开始发送
   ↓
7. _on_point_cloud_data() 回调触发
   - 解析点云数据包
   - 存储到 point_cloud_data 列表
```

### 断开流程

```
1. 客户端调用 /api/disconnect
   ↓
2. RealLidarController.disconnect()
   - 停止采样
   - 保存点云数据到文件
   - 清空 point_cloud_data
   - SDK 反初始化
```

---

## 关键设计原则

1. **遵循官方示例**: 完全按照 Livox SDK2 官方示例代码的写法
2. **简洁高效**: 移除所有不必要的功能，专注于核心功能
3. **自动保存**: 断开时自动保存数据，防止数据丢失
4. **智能配置**: 自动检测网络配置，保留用户手动配置
5. **错误处理**: 完善的错误处理和日志记录

---

## 使用示例

### 1. 启动服务

```bash
python master.py
```

### 2. 连接雷达

```bash
curl -X POST "http://localhost:8000/api/connect?ip=192.168.1.135"
```

### 3. 查询状态

```bash
curl "http://localhost:8000/api/status"
```

### 4. 断开连接

```bash
curl -X POST "http://localhost:8000/api/disconnect"
```

---

## 文件结构

```
master.py                    # 主程序文件
├── 数据模型定义
│   ├── LidarPoint          # 点云数据点
│   └── LidarStatus         # 雷达状态
├── RealLidarController     # 真实雷达控制器
│   ├── connect()           # 连接雷达
│   ├── disconnect()        # 断开连接
│   ├── start_sampling_data()  # 开始采样
│   ├── stop_sampling_data()   # 停止采样
│   ├── _on_lidar_info_change()  # 设备信息回调
│   ├── _on_point_cloud_data()  # 点云数据回调
│   ├── _parse_point_cloud_packet()  # 解析数据包
│   ├── _save_points_to_file()  # 保存数据
│   └── _get_local_ip()     # 获取本地 IP
├── 日志系统
│   └── setup_logging()     # 配置日志
├── FastAPI 应用
│   ├── /api/connect        # 连接 API
│   ├── /api/status         # 状态 API
│   └── /api/disconnect     # 断开 API
└── main()                  # 主函数
```

---

## 总结

`master.py` 是一个精简、高效的真实雷达控制系统，专注于核心功能：

- ✅ **3 个核心 API**: 连接、状态查询、断开
- ✅ **自动数据保存**: 断开时自动保存点云数据
- ✅ **遵循官方示例**: 完全按照 Livox SDK2 官方示例代码编写
- ✅ **智能配置管理**: 自动检测网络，保留用户配置
- ✅ **完善的日志系统**: 便于调试和问题排查

该版本适合作为生产环境的基础版本，可以根据实际需求进行扩展。

