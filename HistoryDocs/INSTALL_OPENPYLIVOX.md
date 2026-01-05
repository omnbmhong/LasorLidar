# OpenPyLivox 安装指南

## 问题说明

`openpylivox` 不在 PyPI 上，需要从 GitHub 源码安装。

## 安装方法

### 方法1：从 GitHub 直接安装（推荐）

```bash
pip install git+https://github.com/Livox-SDK/openpylivox.git
```

### 方法2：使用安装脚本

```bash
python install_real_lidar.py
```

### 方法3：手动安装（如果上述方法失败）

```bash
# 1. 克隆仓库
git clone https://github.com/Livox-SDK/openpylivox.git
cd openpylivox

# 2. 安装
pip install .

# 或者
python setup.py install
```

## 前置要求

### 1. 安装 Git

如果使用 `git+` 方式安装，需要先安装 Git：

**Windows:**
- 下载：https://git-scm.com/download/win
- 或使用：`winget install Git.Git`

**验证安装：**
```bash
git --version
```

### 2. 更新 pip

```bash
python -m pip install --upgrade pip
```

## 完整安装步骤

### Windows PowerShell/CMD

```bash
# 1. 确保 pip 是最新的
python -m pip install --upgrade pip

# 2. 安装 Git（如果还没有）
# 下载：https://git-scm.com/download/win

# 3. 从 GitHub 安装 openpylivox
pip install git+https://github.com/Livox-SDK/openpylivox.git
```

### 如果遇到 SSL 错误

```bash
# 设置环境变量（临时）
set GIT_SSL_NO_VERIFY=1
pip install git+https://github.com/Livox-SDK/openpylivox.git
```

### 如果遇到权限错误

```bash
# 使用用户安装
pip install --user git+https://github.com/Livox-SDK/openpylivox.git
```

## 验证安装

```bash
python -c "import openpylivox; print('✅ OpenPyLivox安装成功')"
```

或者运行诊断工具：

```bash
python real_lidar_diagnostic.py
```

## 常见问题

### 问题1：找不到 git 命令

**错误信息：** `'git' is not recognized as an internal or external command`

**解决方案：**
1. 安装 Git：https://git-scm.com/download/win
2. 重启终端
3. 验证：`git --version`

### 问题2：SSL 证书错误

**错误信息：** `SSL: CERTIFICATE_VERIFY_FAILED`

**解决方案：**
```bash
# 临时禁用 SSL 验证
set GIT_SSL_NO_VERIFY=1
pip install git+https://github.com/Livox-SDK/openpylivox.git
```

### 问题3：网络连接问题

**错误信息：** `Failed to connect to github.com`

**解决方案：**
1. 检查网络连接
2. 如果使用代理，配置 Git 代理：
   ```bash
   git config --global http.proxy http://proxy.example.com:8080
   git config --global https.proxy https://proxy.example.com:8080
   ```
3. 或使用镜像源（如果有）

### 问题4：编译错误

**错误信息：** 安装过程中出现 C/C++ 编译错误

**解决方案：**
1. 安装 Visual Studio Build Tools（Windows）
2. 或安装 Microsoft C++ Build Tools
3. 下载：https://visualstudio.microsoft.com/visual-cpp-build-tools/

## 替代方案

如果 GitHub 安装仍然失败，可以尝试：

### 方案1：使用预编译的 wheel 文件（如果有）

```bash
# 如果有 wheel 文件
pip install openpylivox-xxx.whl
```

### 方案2：手动下载并安装

1. 访问：https://github.com/Livox-SDK/openpylivox
2. 下载 ZIP 文件
3. 解压
4. 进入目录
5. 运行：`pip install .`

## 安装后测试

```bash
# 运行诊断工具
python real_lidar_diagnostic.py

# 或运行测试脚本
python test_real_lidar.py
```

