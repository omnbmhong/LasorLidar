# MID-360 Lidar Control System API Test Script
# English version to avoid encoding issues

# Set UTF-8 encoding
$PSDefaultParameterValues['*:Encoding'] = 'utf8'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "=== MID-360 Lidar Control System API Test ===" -ForegroundColor Green
Write-Host ""

# Test 1: Check System Status
Write-Host "1. Checking system status..." -ForegroundColor Yellow
try {
    $status = Invoke-RestMethod -Uri "http://localhost:8000/api/status"
    Write-Host "  Connected: $($status.connected)" -ForegroundColor Cyan
    Write-Host "  Sampling: $($status.sampling)" -ForegroundColor Cyan
    Write-Host "  Point Count: $($status.point_count)" -ForegroundColor Cyan
    Write-Host "  Device Type: $($status.device_type)" -ForegroundColor Cyan
    Write-Host "  Last Update: $($status.last_update)" -ForegroundColor Cyan
    Write-Host "  [OK] Status check successful" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] Status check failed: $_" -ForegroundColor Red
}
Write-Host ""

# Test 2: Switch Device Type to Real Lidar
Write-Host "2. Switching device type to real_lidar..." -ForegroundColor Yellow
try {
    $switch = Invoke-RestMethod -Uri "http://localhost:8000/api/switch_device_type?device_type=real_lidar" -Method POST
    if ($switch.success) {
        Write-Host "  [OK] Device type switched successfully" -ForegroundColor Green
    } else {
        Write-Host "  [ERROR] Failed to switch device type" -ForegroundColor Red
    }
} catch {
    Write-Host "  [ERROR] Switch failed: $_" -ForegroundColor Red
}
Write-Host ""

# Test 3: Connect Lidar
Write-Host "3. Connecting to lidar (IP: 192.168.1.135, Port: 56000)..." -ForegroundColor Yellow
try {
    $connect = Invoke-RestMethod -Uri "http://localhost:8000/api/connect?ip=192.168.1.135&port=56000" -Method POST
    if ($connect.success) {
        Write-Host "  [OK] Lidar connected successfully" -ForegroundColor Green
    } else {
        Write-Host "  [ERROR] Connection failed" -ForegroundColor Red
    }
} catch {
    Write-Host "  [ERROR] Connection failed: $_" -ForegroundColor Red
}
Write-Host ""

# Test 4: Check Status After Connection
Write-Host "4. Checking status after connection..." -ForegroundColor Yellow
try {
    $status = Invoke-RestMethod -Uri "http://localhost:8000/api/status"
    Write-Host "  Connected: $($status.connected)" -ForegroundColor Cyan
    Write-Host "  Device Type: $($status.device_type)" -ForegroundColor Cyan
    Write-Host "  [OK] Status check successful" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] Status check failed: $_" -ForegroundColor Red
}
Write-Host ""

# Test 5: Start Sampling
Write-Host "5. Starting sampling..." -ForegroundColor Yellow
try {
    $start = Invoke-RestMethod -Uri "http://localhost:8000/api/start_sampling" -Method POST
    if ($start.success) {
        Write-Host "  [OK] Sampling started successfully" -ForegroundColor Green
    } else {
        Write-Host "  [ERROR] Failed to start sampling" -ForegroundColor Red
    }
} catch {
    Write-Host "  [ERROR] Start sampling failed: $_" -ForegroundColor Red
}
Write-Host ""

# Wait for sampling
Write-Host "6. Waiting for sampling (5 seconds)..." -ForegroundColor Yellow
for ($i = 5; $i -gt 0; $i--) {
    Write-Host "  Remaining: $i seconds" -ForegroundColor Cyan
    Start-Sleep -Seconds 1
}
Write-Host ""

# Test 7: Check Sampling Status
Write-Host "7. Checking sampling status..." -ForegroundColor Yellow
try {
    $status = Invoke-RestMethod -Uri "http://localhost:8000/api/status"
    Write-Host "  Sampling: $($status.sampling)" -ForegroundColor Cyan
    Write-Host "  Point Count: $($status.point_count)" -ForegroundColor Cyan
    Write-Host "  Last Update: $($status.last_update)" -ForegroundColor Cyan
    Write-Host "  [OK] Status check successful" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] Status check failed: $_" -ForegroundColor Red
}
Write-Host ""

# Test 8: Get Current Data
Write-Host "8. Getting current data..." -ForegroundColor Yellow
try {
    $data = Invoke-RestMethod -Uri "http://localhost:8000/api/current_data" -Method GET
    Write-Host "  Point Count: $($data.point_count)" -ForegroundColor Cyan
    if ($data.point_count -gt 0) {
        Write-Host "  [OK] Data collection successful, collected $($data.point_count) points" -ForegroundColor Green
    } else {
        Write-Host "  [WARNING] No data collected yet" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  [ERROR] Failed to get data: $_" -ForegroundColor Red
}
Write-Host ""

Write-Host "=== Test Completed ===" -ForegroundColor Green
