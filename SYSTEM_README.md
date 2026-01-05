# MID-360 激光雷达控制系统

##  项目概述

这是一个基于 **FastAPI** 和 **Vue.js** 的 MID-360 激光雷达控制系统，提供完整的激光雷达设备控制、数据采集、实时监控和Web界面管理功能。

##  系统架构

`
mid360/
 main.py              # 后端主程序 (FastAPI)
 requirements.txt     # Python依赖
 frontend/           # Vue.js前端项目
    src/
       views/      # 页面组件
       components/ # 通用组件
       router/     # 路由配置
    package.json    # 前端依赖
 lidar_data/         # 激光雷达数据存储目录
`

##  核心功能

### 1. 激光雷达控制
- **设备连接管理**: 支持指定IP和端口连接激光雷达设备
- **数据采样控制**: 开始/停止激光雷达数据采集
- **实时状态监控**: 设备连接状态、采样状态、点云数量等

### 2. 数据管理
- **点云数据采集**: 实时采集XYZ坐标、强度值和时间戳
- **数据存储**: 自动保存点云数据到JSON文件
- **文件管理**: 查看、下载、清空数据文件
- **数据格式**: 支持XYZ+强度格式的点云数据

### 3. 实时通信
- **WebSocket支持**: 实时推送点云数据和状态更新
- **RESTful API**: 完整的REST API接口
- **CORS支持**: 跨域请求支持

### 4. Web界面
- **控制面板**: 设备连接、采样控制
- **数据管理**: 文件查看、下载、删除
- **设置页面**: 设备配置、参数调整

##  数据结构

### 点云数据格式
`python
@dataclass
class LidarPoint:
    x: float          # X坐标
    y: float          # Y坐标  
    z: float          # Z坐标
    intensity: float  # 强度值 (0-255)
    timestamp: float  # 时间戳
`

### 设备状态
`python
@dataclass
class LidarStatus:
    connected: bool = False      # 连接状态
    sampling: bool = False       # 采样状态
    point_count: int = 0        # 点云数量
    last_update: str = ""       # 最后更新时间
    device_ip: str = "192.168.1.10"    # 设备IP
    device_port: int = 56000    # 设备端口
    sample_rate: float = 10.0   # 采样率
`

##  API接口文档

### 基础信息
- **基础URL**: http://localhost:8000
- **API前缀**: /api
- **WebSocket**: ws://localhost:8000/ws

### REST API接口

| 方法 | 路径 | 描述 | 参数 |
|------|------|------|------|
| GET | / | 系统信息 | - |
| GET | /api/status | 获取设备状态 | - |
| GET | /api/config | 获取设备配置 | - |
| POST | /api/connect | 连接设备 | ip, port |
| POST | /api/disconnect | 断开连接 | - |
| POST | /api/start_sampling | 开始采样 | - |
| POST | /api/stop_sampling | 停止采样 | - |
| GET | /api/data_files | 获取数据文件列表 | - |
| POST | /api/clear_data | 清空所有数据 | - |

### WebSocket消息格式

#### 状态更新消息
`json
{
    "type": "status",
    "status": {
        "connected": true,
        "sampling": false,
        "point_count": 1500,
        "device_ip": "192.168.1.10",
        "device_port": 56000,
        "sample_rate": 10.0,
        "last_update": "2024-01-01 12:00:00"
    }
}
`

#### 点云数据消息
`json
{
    "type": "point_cloud",
    "data": [
        {
            "x": 1.23,
            "y": -2.45,
            "z": 0.67,
            "intensity": 128,
            "timestamp": 1704067200.123
        }
    ],
    "timestamp": 1704067200.123
}
`

##  安装和运行

### 环境要求
- Python 3.8+
- Node.js 14+
- npm 或 yarn

### 后端安装
`ash
# 安装Python依赖
pip install -r requirements.txt

# 运行后端服务
python main.py
`

### 前端安装
`ash
# 进入前端目录
cd frontend

# 安装依赖
npm install

# 开发模式运行
npm run serve

# 构建生产版本
npm run build
`

### 访问地址
- **后端API**: http://localhost:8000
- **API文档**: http://localhost:8000/docs
- **前端界面**: http://localhost:8080 (开发模式)

##  配置说明

### 默认配置
`python
class LidarConfig:
    device_ip: str = "192.168.1.10"      # 设备IP地址
    device_port: int = 56000              # 设备端口
    sample_rate: float = 10.0             # 采样率 (Hz)
    data_format: str = "xyz_intensity"    # 数据格式
    save_raw_data: bool = True            # 是否保存原始数据
    max_points_per_file: int = 100000     # 每个文件最大点数
`

### 修改配置
可以通过API接口动态修改配置，或直接修改代码中的默认值。

##  数据存储

### 数据目录结构
`
lidar_data/
 lidar_data_20240101_120000.json
 lidar_data_20240101_120100.json
 ...
`

### 数据文件格式
`json
[
    {
        "x": 1.23,
        "y": -2.45,
        "z": 0.67,
        "intensity": 128,
        "timestamp": 1704067200.123
    }
]
`

##  使用示例

### 1. 连接设备
`ash
curl -X POST "http://localhost:8000/api/connect" \
     -H "Content-Type: application/json" \
     -d '{"ip": "192.168.1.10", "port": 56000}'
`

### 2. 开始采样
`ash
curl -X POST "http://localhost:8000/api/start_sampling"
`

### 3. 获取状态
`ash
curl "http://localhost:8000/api/status"
`

### 4. WebSocket连接 (JavaScript)
`javascript
const ws = new WebSocket('ws://localhost:8000/ws');

ws.onmessage = function(event) {
    const message = JSON.parse(event.data);
    if (message.type === 'point_cloud') {
        console.log('收到点云数据:', message.data);
    } else if (message.type === 'status') {
        console.log('状态更新:', message.status);
    }
};
`

##  注意事项

1. **模拟模式**: 当前版本使用模拟数据，实际部署时需要连接真实的MID-360设备
2. **数据安全**: 生产环境建议添加身份验证和权限控制
3. **性能优化**: 大量点云数据时建议调整采样率和文件大小限制
4. **网络配置**: 确保设备IP和端口配置正确

##  开发说明

### 添加新功能
1. 在 LidarController 类中添加新方法
2. 在 FastAPI 应用中添加对应的路由
3. 更新前端界面以支持新功能

### 扩展数据格式
1. 修改 LidarPoint 数据类
2. 更新数据生成和保存逻辑
3. 调整前端显示组件

##  更新日志

- **v1.0.0**: 初始版本，支持基本的激光雷达控制和数据采集功能

##  贡献指南

欢迎提交 Issue 和 Pull Request 来改进这个项目。

##  许可证

本项目采用 MIT 许可证。
