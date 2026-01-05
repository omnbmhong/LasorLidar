# MID-360 雷达控制系统 API 测试脚本
# 解决 PowerShell 中文乱码问题

# 设置控制台编码为 UTF-8（多种方法确保生效）
$PSDefaultParameterValues['*:Encoding'] = 'utf8'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

# 设置代码页为 UTF-8
chcp 65001 | Out-Null

# 设置 PowerShell 输出编码
$PSDefaultParameterValues['Out-File:Encoding'] = 'utf8'
$PSDefaultParameterValues['Export-Csv:Encoding'] = 'utf8'

# 辅助函数：正确显示中文消息
function Show-Message {
    param(
        [string]$Message,
        [string]$Color = "White"
    )
    # 使用 UTF-8 编码输出
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    Write-Host $Message -ForegroundColor $Color
}

# 辅助函数：显示 API 响应（处理中文乱码）
function Show-Response {
    param($Response)
    if ($Response -is [PSCustomObject]) {
        # 转换为 JSON 字符串，然后正确显示
        $json = $Response | ConvertTo-Json -Depth 10 -Compress
        # 使用 UTF-8 编码输出 JSON
        [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
        Write-Host $json
    } else {
        Write-Host $Response
    }
}

Write-Host "=== MID-360 雷达控制系统 API 测试 ===" -ForegroundColor Green
Write-Host ""

# 测试1：检查系统状态
Write-Host "1. 检查系统状态..." -ForegroundColor Yellow
try {
    $status = Invoke-RestMethod -Uri "http://localhost:8000/api/status"
    $status | ConvertTo-Json -Depth 3
    Write-Host "✓ 状态检查成功" -ForegroundColor Green
} catch {
    Write-Host "✗ 状态检查失败: $_" -ForegroundColor Red
}
Write-Host ""

# 测试2：切换设备类型为真实雷达
Write-Host "2. 切换设备类型为真实雷达..." -ForegroundColor Yellow
try {
    $switch = Invoke-RestMethod -Uri "http://localhost:8000/api/switch_device_type?device_type=real_lidar" -Method POST
    $switch | ConvertTo-Json -Depth 3
    if ($switch.success) {
        Write-Host "✓ 设备类型切换成功" -ForegroundColor Green
    } else {
        Write-Host "✗ 设备类型切换失败: $($switch.message)" -ForegroundColor Red
    }
} catch {
    Write-Host "✗ 设备类型切换失败: $_" -ForegroundColor Red
}
Write-Host ""

# 测试3：连接雷达
Write-Host "3. 连接雷达 (IP: 192.168.1.135, Port: 56000)..." -ForegroundColor Yellow
try {
    $connect = Invoke-RestMethod -Uri "http://localhost:8000/api/connect?ip=192.168.1.135&port=56000" -Method POST
    $connect | ConvertTo-Json -Depth 3
    if ($connect.success) {
        Write-Host "✓ 雷达连接成功" -ForegroundColor Green
    } else {
        Write-Host "✗ 雷达连接失败: $($connect.message)" -ForegroundColor Red
    }
} catch {
    Write-Host "✗ 雷达连接失败: $_" -ForegroundColor Red
}
Write-Host ""

# 测试4：检查连接后的状态
Write-Host "4. 检查连接后的状态..." -ForegroundColor Yellow
try {
    $status = Invoke-RestMethod -Uri "http://localhost:8000/api/status"
    $status | ConvertTo-Json -Depth 3
    Write-Host "连接状态: $($status.connected)" -ForegroundColor Cyan
    Write-Host "设备类型: $($status.device_type)" -ForegroundColor Cyan
} catch {
    Write-Host "✗ 状态检查失败: $_" -ForegroundColor Red
}
Write-Host ""

# 测试5：开始采样
Write-Host "5. 开始采样..." -ForegroundColor Yellow
try {
    $start = Invoke-RestMethod -Uri "http://localhost:8000/api/start_sampling" -Method POST
    $start | ConvertTo-Json -Depth 3
    if ($start.success) {
        Write-Host "✓ 采样启动成功" -ForegroundColor Green
    } else {
        Write-Host "✗ 采样启动失败: $($start.message)" -ForegroundColor Red
    }
} catch {
    Write-Host "✗ 采样启动失败: $_" -ForegroundColor Red
}
Write-Host ""

# 等待采样进行
Write-Host "6. 等待采样进行中（5秒）..." -ForegroundColor Yellow
for ($i = 5; $i -gt 0; $i--) {
    Write-Host "   剩余时间: $i 秒" -ForegroundColor Cyan
    Start-Sleep -Seconds 1
}
Write-Host ""

# 测试7：检查采样状态
Write-Host "7. 检查采样状态..." -ForegroundColor Yellow
try {
    $status = Invoke-RestMethod -Uri "http://localhost:8000/api/status"
    $status | ConvertTo-Json -Depth 3
    Write-Host "采样状态: $($status.sampling)" -ForegroundColor Cyan
    Write-Host "点云数量: $($status.point_count)" -ForegroundColor Cyan
} catch {
    Write-Host "✗ 状态检查失败: $_" -ForegroundColor Red
}
Write-Host ""

# 测试8：获取当前数据
Write-Host "8. 获取当前数据..." -ForegroundColor Yellow
try {
    $data = Invoke-RestMethod -Uri "http://localhost:8000/api/current_data" -Method GET
    Write-Host "点云数量: $($data.point_count)" -ForegroundColor Cyan
    if ($data.point_count -gt 0) {
        Write-Host "✓ 数据采集成功，共采集 $($data.point_count) 个点" -ForegroundColor Green
    } else {
        Write-Host "⚠ 数据采集中或暂无数据" -ForegroundColor Yellow
    }
} catch {
    Write-Host "✗ 获取数据失败: $_" -ForegroundColor Red
}
Write-Host ""

Write-Host "=== 测试完成 ===" -ForegroundColor Green
