# MCP服务器连接问题修复指南

## 问题描述
邮件助手系统在启动时出现MCP服务器连接错误：
```
MCP服务器连接失败: HTTPConnectionPool(host='localhost', port=8000): Max retries exceeded with url: /health
```

## 根本原因
MCP记忆服务器未在localhost:8000端口运行，导致邮件助手无法连接。

## 解决方案

### 方案1：使用模拟MCP服务器（推荐）
项目已包含一个模拟MCP服务器 (`mock_mcp_server.py`)，提供完整的内存存储功能。

**启动方法：**
```bash
python mock_mcp_server.py --port 8000
```

**验证连接：**
```bash
python test_mcp_connection_simple.py
```

### 方案2：使用官方MCP服务器
如果需要官方MCP服务器功能，可以运行部署脚本：
```bash
deploy_mcp_server.bat
```

### 方案3：修改启动脚本（已实现）
已更新 `start_email_assistant.bat` 脚本，现在会自动启动MCP服务器：

**更新内容：**
1. 在启动邮件助手前先启动MCP服务器
2. 等待3秒确保MCP服务器就绪
3. 验证MCP服务器连接状态
4. 提供更详细的启动状态信息

## 验证步骤

1. **启动MCP服务器：**
   ```bash
   python mock_mcp_server.py --port 8000
   ```

2. **测试连接：**
   ```bash
   python test_mcp_connection_simple.py
   ```
   预期输出：`连接成功: HTTP 200`

3. **启动完整系统：**
   ```bash
   start_email_assistant.bat
   ```

## 故障排除

### 1. 端口冲突
如果端口8000已被占用，可以修改端口：
```bash
python mock_mcp_server.py --port 8001
```
同时需要修改配置文件中的MCP服务器地址。

### 2. 防火墙阻止
确保Windows防火墙允许Python通过端口8000。

### 3. 依赖缺失
确保已安装Flask：
```bash
pip install Flask
```

## 系统架构
```
邮件助手 (localhost:5000)
    ↓
MCP服务器 (localhost:8000) ← 记忆存储
    ↓
本地SQLite数据库 (data/email_history_*.db)
```

## 相关文件
- `mock_mcp_server.py` - 模拟MCP服务器
- `deploy_mcp_server.bat` - 官方MCP服务器部署脚本
- `test_mcp_connection_simple.py` - 连接测试脚本
- `src/services/mcp_memory_service.py` - MCP服务接口
- `start_email_assistant.bat` - 更新后的启动脚本

## 注意事项
1. 模拟MCP服务器使用内存存储，重启后会丢失数据
2. 生产环境建议使用官方MCP服务器或持久化存储
3. 确保MCP服务器在邮件助手之前启动
4. 多用户环境需要配置不同的命名空间

## 更新日志
- 2025-12-26: 修复启动脚本，自动启动MCP服务器
- 2025-12-26: 创建本修复指南文档