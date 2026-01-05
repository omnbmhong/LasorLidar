# MID-360 真实雷达集成指南

## 概述

本项目现在支持两种模式：
- **模拟器模式**：使用模拟数据，无需硬件
- **真实雷达模式**：连接真实的MID-360激光雷达硬件

## 安装真实雷达支持

### 1. 安装OpenPyLivox库

```bash
# 方法1：从PyPI安装（推荐）
pip install openpylivox

# 方法2：从GitHub安装
pip install git+https://github.com/Livox-SDK/openpylivox.git

# 方法3：使用安装脚本
python install_real_lidar.py
```

### 2. 验证安装

```bash
python test_real_lidar.py
```

## 硬件连接

### 1. 网络配置

确保MID-360雷达通过网线连接到您的电脑，并配置正确的网络：

- **雷达默认IP**：192.168.1.10
- **雷达默认端口**：56000
- **电脑IP**：需要与雷达在同一网段（如192.168.1.x）

### 2. 网络配置步骤

1. 将雷达通过网线连接到电脑
2. 设置电脑网络适配器：
   - IP地址：192.168.1.100（或其他192.168.1.x）
   - 子网掩码：255.255.255.0
   - 网关：192.168.1.1

## 使用方法

### 1. 启动系统

```bash
# 安装依赖
pip install -r requirements.txt

# 启动后端
python main.py

# 启动前端（新终端）
cd frontend
npm install
npm run serve
```

### 2. 选择设备类型

1. 打开浏览器访问 `http://localhost:8080`
2. 在"设备选择"部分选择：
   - **模拟器**：使用模拟数据
   - **真实雷达**：连接硬件雷达

### 3. 连接和采样

#### 模拟器模式：
1. 选择"模拟器"
2. 点击"启动模拟器"
3. 点击"采样"进行5秒模拟采样

#### 真实雷达模式：
1. 选择"真实雷达"
2. 输入雷达IP地址（默认192.168.1.10）
3. 输入端口（默认56000）
4. 点击"连接雷达"
5. 点击"采样"进行5秒真实采样

## 数据保存

- **模拟器数据**：保存为 `lidar_data/lidar_5sec_sample_YYYYMMDD_HHMMSS.json`
- **真实雷达数据**：保存为 `lidar_data/real_lidar_5sec_sample_YYYYMMDD_HHMMSS.json`

## 故障排除

### 1. 连接失败

**问题**：无法连接到真实雷达

**解决方案**：
- 检查网线连接
- 确认网络配置正确
- 检查雷达IP地址
- 运行 `python test_real_lidar.py` 进行诊断

### 2. 库安装失败

**问题**：OpenPyLivox安装失败

**解决方案**：
```bash
# 更新pip
pip install --upgrade pip

# 安装依赖
pip install numpy

# 重新安装OpenPyLivox
pip install openpylivox
```

### 3. 采样无数据

**问题**：采样后没有数据

**解决方案**：
- 检查雷达是否正常工作
- 确认雷达朝向正确
- 检查网络连接稳定性

## API接口

### 设备类型切换

```http
POST /api/switch_device_type?device_type=real_lidar
```

### 连接雷达

```http
POST /api/connect?ip=192.168.1.10&port=56000
```

### 开始采样

```http
POST /api/start_sampling
```

### 停止采样

```http
POST /api/stop_sampling
```

## 技术细节

### 真实雷达控制器

- **类名**：`RealLidarController`
- **功能**：管理真实雷达的连接、采样和数据保存
- **依赖**：OpenPyLivox库

### 数据格式

```json
{
  "x": 1.23,
  "y": 4.56,
  "z": 7.89,
  "intensity": 128.5,
  "timestamp": 1640995200.123
}
```

## 开发说明

### 添加新功能

1. 在 `RealLidarController` 类中添加方法
2. 在 `LidarController` 中添加对应的API接口
3. 更新前端界面（如需要）

### 调试

- 查看后端控制台输出
- 检查 `lidar_data/` 目录中的数据文件
- 使用 `test_real_lidar.py` 进行独立测试

## 参考资料

- [Livox SDK 官方文档](https://www.livoxtech.com/sdk)
- [OpenPyLivox GitHub](https://github.com/Livox-SDK/openpylivox)
- [MID-360 用户手册](https://www.livoxtech.com/downloads)
