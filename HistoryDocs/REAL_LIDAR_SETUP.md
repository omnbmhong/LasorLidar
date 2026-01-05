# MID-360 真实雷达设置指南

## 快速开始

### 1. 安装OpenPyLivox库

```bash
# 方法1：从PyPI安装（推荐）
pip install openpylivox

# 方法2：从GitHub安装
pip install git+https://github.com/Livox-SDK/openpylivox.git

# 方法3：使用诊断工具
python real_lidar_diagnostic.py
```

### 2. 运行诊断工具

```bash
python real_lidar_diagnostic.py
```

这将检查：
- OpenPyLivox库是否正确安装
- 可用的雷达类和方法
- 网络连接状态
- 雷达连接状态

### 3. 启动系统

```bash
# 启动后端
python main.py

# 启动前端（新终端）
cd frontend
npm run serve
```

### 4. 使用真实雷达

1. 打开浏览器访问 `http://localhost:8080`
2. 选择"真实雷达"设备类型
3. 输入雷达IP地址（默认192.168.1.10）
4. 点击"连接雷达"
5. 点击"采样"进行5秒采样

## 网络配置

### 雷达默认设置
- **IP地址**: 192.168.1.10
- **端口**: 56000
- **子网掩码**: 255.255.255.0

### 电脑网络配置
1. 将雷达通过网线连接到电脑
2. 设置电脑网络适配器：
   - IP地址: 192.168.1.100（或其他192.168.1.x）
   - 子网掩码: 255.255.255.0
   - 网关: 192.168.1.1

## 故障排除

### 问题1：OpenPyLivox安装失败

**解决方案**：
```bash
# 更新pip
pip install --upgrade pip

# 安装依赖
pip install numpy

# 重新安装
pip install openpylivox
```

### 问题2：网络连接失败

**检查步骤**：
1. 确认网线连接
2. 检查IP地址配置
3. 运行诊断工具：`python real_lidar_diagnostic.py`
4. 尝试ping雷达：`ping 192.168.1.10`

### 问题3：雷达连接失败

**可能原因**：
- 雷达未开机
- 网络配置错误
- 雷达IP地址不正确
- 防火墙阻止连接

**解决方案**：
1. 检查雷达电源和状态指示灯
2. 重新配置网络
3. 检查防火墙设置
4. 尝试不同的IP地址

### 问题4：采样无数据

**可能原因**：
- 雷达朝向问题
- 环境光线问题
- 采样时间太短
- 数据格式问题

**解决方案**：
1. 调整雷达朝向
2. 检查环境条件
3. 延长采样时间
4. 查看后端日志

## API接口

### 检查库状态
```http
GET /api/livox_available
```

### 获取真实雷达状态
```http
GET /api/real_lidar_status
```

### 切换设备类型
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

## 数据格式

### 点云数据格式
```json
{
  "x": 1.23,
  "y": 4.56,
  "z": 7.89,
  "intensity": 128.5,
  "timestamp": 1640995200.123
}
```

### 文件命名规则
- **模拟器数据**: `lidar_5sec_sample_YYYYMMDD_HHMMSS.json`
- **真实雷达数据**: `real_lidar_5sec_sample_YYYYMMDD_HHMMSS.json`

## 开发调试

### 查看日志
后端控制台会显示详细的调试信息：
- 连接状态
- 采样进度
- 数据采集数量
- 错误信息

### 测试脚本
```bash
# 运行独立测试
python test_real_lidar.py

# 运行诊断工具
python real_lidar_diagnostic.py
```

### 常见错误信息

| 错误信息 | 原因 | 解决方案 |
|---------|------|---------|
| `OpenPyLivox库未安装` | 库未安装 | 安装OpenPyLivox |
| `网络连接失败` | IP配置错误 | 检查网络配置 |
| `雷达连接失败` | 硬件问题 | 检查雷达状态 |
| `无法找到合适的开始采样方法` | API不兼容 | 更新OpenPyLivox版本 |

## 技术支持

如果遇到问题，请：
1. 运行诊断工具获取详细信息
2. 查看后端控制台日志
3. 检查网络连接和硬件状态
4. 参考官方文档：https://www.livoxtech.com/sdk
