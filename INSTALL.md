# 安装说明

## Python 依赖安装

### 必需依赖（核心功能）

```bash
pip install fastapi==0.104.1
pip install "uvicorn[standard]==0.24.0"
pip install python-socketio==5.10.0
pip install numpy==1.24.3
pip install python-multipart==0.0.6
pip install aiofiles==23.2.1
```

或者使用 requirements.txt（已移除pydantic和openpylivox）：

```bash
pip install -r requirements.txt
```

### 可选依赖

- **openpylivox**: 仅在需要使用真实雷达硬件时安装（模拟器模式不需要）
- **pydantic**: 已使用Python标准库的dataclass替代，不再需要

## 快速安装（推荐）

```bash
# 在项目根目录执行
pip install fastapi uvicorn[standard] python-socketio numpy python-multipart aiofiles
```

## 验证安装

```bash
python -c "import fastapi; import uvicorn; import numpy; print('✅ 核心依赖安装成功')"
```

## 启动服务

```bash
# 启动后端
python main.py

# 前端（在另一个终端）
cd frontend
npm install
npm run serve
```

## 注意事项

1. **模拟器模式**：不需要安装openpylivox，可以直接使用
2. **真实雷达模式**：需要安装openpylivox（如果安装困难，可以继续使用模拟器模式）
3. **Python版本**：建议使用Python 3.8或更高版本

