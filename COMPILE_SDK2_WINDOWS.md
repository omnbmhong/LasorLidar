# Windows下编译Livox SDK2指南

## 前置要求

### 1. 安装CMake

**方法1：使用安装程序（推荐）**
1. 访问 https://cmake.org/download/
2. 下载 Windows x64 Installer
3. 运行安装程序，**重要**：安装时选择 "Add CMake to system PATH"
4. 重启终端或重新打开PowerShell

**方法2：使用Chocolatey（如果已安装）**
```powershell
choco install cmake
```

**验证安装**：
```powershell
cmake --version
```

### 2. 安装Visual Studio

**要求**：Visual Studio 2019 或更高版本

**必须包含的组件**：
- Desktop development with C++
- Windows 10 SDK（或更高版本）

**下载地址**：
- Visual Studio 2019: https://visualstudio.microsoft.com/vs/older-downloads/
- Visual Studio 2022: https://visualstudio.microsoft.com/downloads/

## 编译步骤

### 步骤1：打开Developer Command Prompt

**重要**：必须使用 **Developer Command Prompt for VS** 或 **x64 Native Tools Command Prompt**，而不是普通的PowerShell。

**方法1：从开始菜单**
- 搜索 "Developer Command Prompt for VS" 或 "x64 Native Tools Command Prompt"
- 打开后，导航到项目目录：
```cmd
cd C:\DevProjects\mid360\livox_development\Livox-SDK2
```

**方法2：在PowerShell中启动**
```powershell
# 找到VS的路径（通常是以下之一）
& "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
# 或者
& "C:\Program Files (x86)\Microsoft Visual Studio\2019\Community\VC\Auxiliary\Build\vcvars64.bat"
```

### 步骤2：创建build目录

```cmd
mkdir build
cd build
```

### 步骤3：运行CMake配置

```cmd
cmake .. -G "Visual Studio 17 2022" -A x64
```

**注意**：根据你的Visual Studio版本调整：
- Visual Studio 2022: `-G "Visual Studio 17 2022"`
- Visual Studio 2019: `-G "Visual Studio 16 2019"`

### 步骤4：编译

```cmd
cmake --build . --config Release
```

或者使用Visual Studio打开生成的`.sln`文件，在IDE中编译。

## 验证编译结果

编译成功后，在 `build` 目录下应该有以下文件：

**库文件**（在 `build\sdk_core\Release\` 或类似路径）：
- `livox_lidar_sdk.dll` (动态库)
- `livox_lidar_sdk.lib` (静态库)

**示例程序**（在 `build\samples\...\Release\`）：
- `livox_lidar_quick_start.exe`

## 常见问题

### 问题1：CMake找不到编译器

**解决方案**：
- 确保使用Developer Command Prompt
- 或者手动指定编译器路径

### 问题2：缺少Windows SDK

**解决方案**：
- 打开Visual Studio Installer
- 修改已安装的Visual Studio
- 添加 "Windows 10 SDK" 组件

### 问题3：编译错误

**解决方案**：
- 检查Visual Studio版本是否符合要求
- 确保所有依赖项都已安装
- 查看CMake输出中的错误信息

## 下一步

编译成功后，运行：
```powershell
python test_sdk2_connection.py
```

应该能看到库文件被成功加载。



