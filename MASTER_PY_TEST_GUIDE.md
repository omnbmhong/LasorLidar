# Master.py 功能测试指南

## 测试前准备

### 1. 环境检查
- ✅ 确保 Livox MID-360 雷达已连接并上电
- ✅ 确保雷达和PC在同一网段（通常雷达IP: 192.168.1.135，PC IP: 192.168.1.47）
- ✅ 确保 `livox_sdk2_wrapper.py` 文件存在
- ✅ 确保 `lidar_data/mid360_config.json` 配置文件存在（如果不存在会自动创建）

### 2. 启动后端服务

**步骤：**
```bash
# 在项目根目录下
python master.py
```

**预期输出：**
```
✅ Livox SDK2包装类已加载
📝 日志文件: logs/lidar_control_YYYYMMDD_HHMMSS.log
日志系统已启动，日志文件: logs/lidar_control_YYYYMMDD_HHMMSS.log
INFO:     Started server process [xxxx]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

**检查点：**
- [ ] 没有报错信息
- [ ] 服务成功启动在 8000 端口
- [ ] 日志文件已创建

---

## 测试步骤

### 测试 1: 根路径 API 测试

**目的：** 验证服务是否正常运行

**操作：**
1. 打开浏览器，访问：`http://localhost:8000/`
2. 或使用 curl：
```bash
curl http://localhost:8000/
```

**预期响应：**
```json
{
  "message": "MID-360激光雷达控制系统 - 精简版",
  "version": "1.0.0"
}
```

**检查点：**
- [ ] 返回正确的 JSON 响应
- [ ] 没有错误信息

---

### 测试 2: 获取初始状态

**目的：** 验证状态查询 API 是否正常工作

**操作：**
1. 访问：`http://localhost:8000/api/status`
2. 或使用 curl：
```bash
curl http://localhost:8000/api/status
```

**预期响应：**
```json
{
  "connected": false,
  "sampling": false,
  "point_count": 0
}
```

**检查点：**
- [ ] 返回正确的状态信息
- [ ] `connected` 为 `false`（初始状态）
- [ ] `sampling` 为 `false`（初始状态）
- [ ] `point_count` 为 `0`（初始状态）

---

### 测试 3: 连接真实雷达并启动采样

**目的：** 验证连接功能和自动启动采样功能

**操作：**
1. 使用 curl 发送 POST 请求：
```bash
curl -X POST "http://localhost:8000/api/connect?ip=192.168.1.135&port=8000"
```

2. 或使用浏览器访问（需要安装 REST 客户端插件）：
   - URL: `http://localhost:8000/api/connect`
   - Method: POST
   - Parameters: `ip=192.168.1.135&port=8000`

**预期响应：**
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

**检查点：**
- [ ] 返回 `"success": true`
- [ ] `status.connected` 为 `true`
- [ ] `status.sampling` 为 `true`
- [ ] 后端日志中显示：
  - `🔌 正在连接雷达: 192.168.1.135`
  - `✅ SDK初始化成功`
  - `✅ 已设置点云数据回调`
  - `✅ 已设置设备信息变化回调`
  - `✅ 雷达连接成功: 192.168.1.135`
  - `✅ 采样标志已设置`
  - `[DEVICE_INFO] ========== 设备信息变化回调被触发 ==========`
  - `[DEVICE_INFO] ✅ 工作模式设置命令已发送`

**等待时间：**
- 连接后等待 3-5 秒，让 SDK 有时间检测设备并触发回调

**如果失败：**
- 检查后端日志中的错误信息
- 确认雷达IP地址是否正确
- 确认网络连接是否正常
- 检查 `lidar_data/mid360_config.json` 中的 `host_ip` 是否正确

---

### 测试 4: 实时监控点云数据接收

**目的：** 验证点云数据是否正在接收

**操作：**
1. 连接成功后，每隔 2-3 秒查询一次状态：
```bash
curl http://localhost:8000/api/status
```

2. 重复执行 5-10 次，观察 `point_count` 的变化

**预期结果：**
- `point_count` 应该持续增长
- 每次查询应该看到点数增加（例如：1000, 2000, 3000...）

**检查点：**
- [ ] `point_count` 持续增长
- [ ] 后端日志中每 1000 个点显示一次：
  - `[POINT_CLOUD] ✅ 累计接收点云: 1000点`
  - `[POINT_CLOUD] ✅ 累计接收点云: 2000点`
  - ...

**如果点数为 0：**
- 检查后端日志中是否有 `[POINT_CLOUD]` 相关日志
- 检查是否有 `[DEVICE_INFO]` 回调被触发的日志
- 确认 `sampling` 状态是否为 `true`
- 等待更长时间（可能需要 10-30 秒）

---

### 测试 5: 停止采样（通过断开连接）

**目的：** 验证断开连接功能，以及数据保存功能

**操作：**
1. 在点云数据正在接收时（`point_count > 0`），执行断开：
```bash
curl -X POST http://localhost:8000/api/disconnect
```

**预期响应：**
```json
{
  "success": true,
  "message": "雷达断开成功，数据已保存并清空"
}
```

**检查点：**
- [ ] 返回 `"success": true`
- [ ] 后端日志中显示：
  - `[DISCONNECT] 正在停止采样...`
  - `[STOP_SAMPLING] 保存数据（X 点）...`
  - `💾 [SAVE] 真实雷达数据已保存到: lidar_data/real_lidar_Xpoints_YYYYMMDD_HHMMSS.json`
  - `[STOP_SAMPLING] 点云数据已清空`
  - `✅ [DISCONNECT] 雷达断开成功`
- [ ] 检查 `lidar_data/` 目录，应该有一个新的 JSON 文件：
  - 文件名格式：`real_lidar_{point_count}points_{timestamp}.json`
  - 文件应该包含点云数据

**验证保存的文件：**
1. 打开保存的 JSON 文件
2. 检查文件内容：
   - `point_count` 应该大于 0
   - `points` 数组应该包含点云数据
   - 每个点应该包含 `x`, `y`, `z`, `intensity`, `timestamp` 字段

---

### 测试 6: 断开后状态验证

**目的：** 验证断开后状态是否正确重置

**操作：**
```bash
curl http://localhost:8000/api/status
```

**预期响应：**
```json
{
  "connected": false,
  "sampling": false,
  "point_count": 0
}
```

**检查点：**
- [ ] `connected` 为 `false`
- [ ] `sampling` 为 `false`
- [ ] `point_count` 为 `0`（已清空）

---

### 测试 7: 重复连接测试

**目的：** 验证是否可以多次连接和断开

**操作：**
1. 再次执行连接：
```bash
curl -X POST "http://localhost:8000/api/connect?ip=192.168.1.135&port=8000"
```

2. 等待 5-10 秒，让点云数据开始接收

3. 查询状态，确认点云数量增长：
```bash
curl http://localhost:8000/api/status
```

4. 再次断开：
```bash
curl -X POST http://localhost:8000/api/disconnect
```

**检查点：**
- [ ] 可以成功重复连接
- [ ] 每次断开都会保存数据文件
- [ ] 每次断开后状态正确重置

---

## 使用前端 Master 面板测试（推荐）

### 启动前端

**步骤：**
```bash
cd frontend
npm run serve
```

**访问：**
- 打开浏览器：`http://localhost:3000/master`

### 前端测试步骤

1. **查看初始状态**
   - 打开 Master 面板页面
   - 观察"实时状态"卡片
   - 应该显示：未连接、待机、点云数量 0

2. **连接雷达**
   - 在"连接控制"区域，确认 IP 地址（默认：192.168.1.135）
   - 点击"连接真实雷达"按钮
   - 观察按钮变为 loading 状态
   - 等待 3-5 秒

3. **验证连接成功**
   - 观察"实时状态"卡片：
     - 连接状态应该变为"已连接"（绿色）
     - 采样状态应该变为"采集中"（黄色）
   - 观察"操作信息"时间线，应该显示"连接成功"日志

4. **监控点云数据**
   - 观察"点云数量"显示，应该持续增长
   - 每 2 秒自动刷新一次状态
   - 观察操作日志，应该显示"状态更新"记录

5. **停止采样**
   - 点击"停止采样"按钮
   - 确认对话框，点击"确定"
   - 观察状态变化：
     - 连接状态变为"未连接"
     - 采样状态变为"待机"
     - 点云数量变为 0
   - 应该弹出"数据保存成功"对话框

6. **验证数据保存**
   - 检查 `lidar_data/` 目录
   - 应该有一个新的 JSON 文件
   - 打开文件，验证数据内容

---

## 常见问题排查

### 问题 1: 连接失败

**症状：** API 返回 `"success": false`

**排查步骤：**
1. 检查后端日志，查看具体错误信息
2. 确认雷达 IP 地址是否正确
3. 使用 `ping 192.168.1.135` 测试网络连通性
4. 检查 `lidar_data/mid360_config.json` 中的 `host_ip` 是否正确
5. 确认 Livox SDK2 DLL 文件是否存在

### 问题 2: 连接成功但点云数量为 0

**症状：** `connected: true`, `sampling: true`, 但 `point_count: 0`

**排查步骤：**
1. 检查后端日志，查看是否有 `[DEVICE_INFO]` 回调被触发
2. 检查是否有 `[POINT_CLOUD]` 相关日志
3. 等待更长时间（可能需要 10-30 秒）
4. 确认设备信息变化回调是否成功设置了工作模式
5. 检查 `sampling` 标志是否正确设置为 `true`

### 问题 3: 数据未保存

**症状：** 断开连接后，`lidar_data/` 目录中没有新文件

**排查步骤：**
1. 检查后端日志，查看是否有 `[SAVE]` 相关日志
2. 确认断开时 `point_count > 0`
3. 检查 `lidar_data/` 目录的写入权限
4. 查看日志中的错误信息

### 问题 4: 配置文件被覆盖

**症状：** `host_ip` 被错误覆盖

**排查步骤：**
1. 检查 `lidar_data/mid360_config.json` 中的 `host_ip`
2. 如果被错误覆盖，手动修改为正确的 PC IP 地址
3. 重新连接，应该会保留手动配置的 `host_ip`

---

## 测试检查清单

### 基础功能
- [ ] 服务可以正常启动
- [ ] 根路径 API 返回正确响应
- [ ] 状态查询 API 正常工作

### 连接功能
- [ ] 可以成功连接雷达
- [ ] SDK 初始化成功
- [ ] 回调函数设置成功
- [ ] 设备信息变化回调被触发
- [ ] 工作模式设置成功

### 数据接收功能
- [ ] 点云数据回调被触发
- [ ] 点云数据正确解析
- [ ] 点云数量持续增长
- [ ] 数据正确存储到内存

### 断开功能
- [ ] 可以成功断开连接
- [ ] 数据正确保存到文件
- [ ] 内存中的数据被清空
- [ ] 状态正确重置

### 数据保存功能
- [ ] 保存的文件格式正确
- [ ] 文件包含完整的点云数据
- [ ] 文件名包含点数和时间戳
- [ ] 文件内容可以正常读取

---

## 测试报告模板

完成测试后，请提供以下信息：

```
测试日期：YYYY-MM-DD
测试人员：[您的名字]

1. 连接测试：
   - 连接是否成功：是/否
   - 连接耗时：X 秒
   - 遇到的问题：[如有]

2. 数据接收测试：
   - 点云数据是否开始接收：是/否
   - 开始接收的等待时间：X 秒
   - 接收速率：约 X 点/秒
   - 遇到的问题：[如有]

3. 数据保存测试：
   - 数据是否成功保存：是/否
   - 保存的文件名：[文件名]
   - 保存的点数：X 点
   - 遇到的问题：[如有]

4. 整体评价：
   - 功能是否正常：是/否
   - 需要改进的地方：[如有]
```

---

## 下一步

测试完成后，请将测试结果和遇到的问题反馈给我，我会根据结果进行优化和修复。

