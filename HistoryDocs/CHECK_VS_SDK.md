# 检查Visual Studio和Windows SDK安装

## 方法1：使用Visual Studio Installer（最直观）

1. **打开Visual Studio Installer**
   - 在开始菜单搜索 "Visual Studio Installer"
   - 或者运行：`C:\Program Files (x86)\Microsoft Visual Studio\Installer\vs_installer.exe`

2. **查看已安装的组件**
   - 找到 "Visual Studio 2022"
   - 点击 "修改" 按钮
   - 在右侧组件列表中查找：
     - ✅ **Windows 10 SDK** (版本号，如 10.0.19041.0 或 10.0.22621.0)
     - ✅ **Windows 11 SDK** (如果有)
     - ✅ **Desktop development with C++** (必须勾选)

3. **如果没有安装Windows SDK**
   - 勾选 "Windows 10 SDK" 或 "Windows 11 SDK"
   - 点击 "修改" 按钮进行安装

## 方法2：在Visual Studio中查看

1. **打开Visual Studio 2022**
2. **创建新项目** → **C++** → **Windows** → **控制台应用**
3. **项目属性** → **配置属性** → **常规**
   - 查看 "Windows SDK 版本" 下拉框
   - 如果有可选项，说明已安装

## 方法3：通过注册表检查（命令行）

```powershell
# 检查Windows SDK安装路径
reg query "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows Kits\Installed Roots" /v KitsRoot10

# 查看已安装的SDK版本
dir "C:\Program Files (x86)\Windows Kits\10\Include"
```

## 方法4：通过文件系统检查

检查以下目录是否存在：

```
C:\Program Files (x86)\Windows Kits\10\Include\
C:\Program Files (x86)\Windows Kits\10\Lib\
```

如果这些目录存在，说明已安装Windows SDK。

## 方法5：使用PowerShell快速检查

运行以下命令查看已安装的SDK版本：

```powershell
Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\Include" -Directory | Select-Object Name
```

## 如果未安装Windows SDK

### 通过Visual Studio Installer安装：

1. 打开 **Visual Studio Installer**
2. 找到 **Visual Studio 2022** → 点击 **修改**
3. 在 **单个组件** 标签页中搜索 "Windows SDK"
4. 勾选需要的版本（推荐选择最新版本）
5. 点击 **修改** 开始安装

### 或者单独下载安装：

访问：https://developer.microsoft.com/zh-cn/windows/downloads/windows-sdk/

## 验证编译环境是否完整

安装完成后，可以运行以下命令验证：

```powershell
# 检查CMake
cmake --version

# 检查Visual Studio编译器（需要先启动Developer Command Prompt）
cl
```

## 下一步

确认Windows SDK已安装后，我们可以开始编译Livox SDK2。


