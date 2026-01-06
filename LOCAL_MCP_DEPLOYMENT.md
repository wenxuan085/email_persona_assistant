# 本地MCP记忆服务器部署解决方案

## 问题概述
邮件助手系统出现MCP服务器连接错误：
```
MCP服务器连接失败: HTTPConnectionPool(host='localhost', port=8000): Max retries exceeded with url: /health
```

## 解决方案总结

已实现完整的本地MCP记忆服务器部署方案，包含以下组件：

### 1. 模拟MCP服务器（默认方案）
- **文件**: `mock_mcp_server.py`
- **功能**: 完整的记忆存储API，支持命名空间隔离
- **优点**: 快速启动，无需外部依赖
- **端口**: 8000

### 2. 官方MCP服务器部署
- **部署脚本**: `deploy_mcp_server.bat`
- **来源**: GitHub官方MCP服务器仓库
- **功能**: 完整的官方MCP记忆服务器
- **状态**: 已配置，可按需部署

### 3. 智能启动系统
- **MCP服务器启动器**: `start_mcp_server.bat`
  - 自动选择模拟服务器（快速启动）
  - 支持切换到官方服务器
  - 提供用户友好的交互界面

- **邮件助手启动器**: `start_email_assistant.bat`（已更新）
  - 自动启动MCP服务器
  - 验证MCP服务器连接状态
  - 提供详细的启动状态信息

## 部署步骤

### 方案A：一键启动（推荐）
```bash
# 启动完整系统（包含MCP服务器和邮件助手）
start_email_assistant.bat
```

### 方案B：单独启动MCP服务器
```bash
# 启动MCP服务器（默认使用模拟服务器）
start_mcp_server.bat

# 或直接启动模拟服务器
python mock_mcp_server.py --port 8000
```

### 方案C：部署官方MCP服务器
```bash
# 部署官方MCP服务器
deploy_mcp_server.bat

# 然后启动官方服务器
cd mcp_servers\src\memory
python server.py --port 8000
```

## 验证测试

### 1. 连接测试
```bash
python test_mcp_connection_simple.py
```
**预期输出**: `连接成功: HTTP 200`

### 2. 功能测试
```bash
# 测试记忆存储和检索
python test_mcp_connection.py
```

## 系统架构

```
邮件助手系统 (localhost:5000)
    ↓  HTTP请求
MCP记忆服务器 (localhost:8000)
    ├── 模拟服务器 (mock_mcp_server.py)
    └── 官方服务器 (mcp_servers/src/memory/server.py)
    ↓ 记忆存储
本地内存/SQLite数据库
```

## 配置文件

### 1. MCP服务器配置
- **默认URL**: `http://localhost:8000`
- **命名空间**: 按用户隔离（如 `mingwu_yingxing_memory`）

### 2. 用户配置
查看 `config/users/mingwu/mailboxes/yingxing/outlook_config.json`:
```json
{
  "mcp_server_url": "http://localhost:8000",
  "mcp_namespace": "mingwu_yingxing_memory"
}
```

## 故障排除

### 1. 端口冲突
如果端口8000被占用：
```bash
# 使用其他端口
python mock_mcp_server.py --port 8001
```
然后更新配置文件中的端口号。

### 2. 连接失败
检查步骤：
1. 确认MCP服务器正在运行
2. 测试连接：`python test_mcp_connection_simple.py`
3. 检查防火墙设置
4. 验证URL配置

### 3. 记忆功能不可用
系统已实现降级机制：
- MCP服务器不可用时，自动使用本地SQLite存储
- 基本邮件功能不受影响
- 记忆功能受限但系统不崩溃

## 性能优化

### 1. 连接池
MCP服务已实现连接池和重试机制。

### 2. 缓存
支持用户画像缓存，减少重复查询。

### 3. 异步处理
记忆存储采用异步方式，不影响主线程性能。

## 监控和日志

### 1. 服务器日志
MCP服务器输出详细日志：
- 健康检查请求
- 记忆存储操作
- 错误信息

### 2. 客户端监控
邮件助手记录MCP服务状态：
- 连接成功/失败
- 响应时间
- 错误统计

## 备份和恢复

### 1. 数据备份
- 模拟服务器：内存存储，重启后丢失
- 官方服务器：支持持久化存储
- 本地降级：SQLite数据库备份

### 2. 恢复策略
1. MCP服务器故障 → 自动降级到本地存储
2. MCP服务器恢复 → 数据同步（如支持）
3. 系统重启 → 重新连接MCP服务器

## 扩展性

### 1. 多用户支持
通过命名空间实现用户隔离：
- 每个用户有独立的记忆存储空间
- 防止数据泄露
- 支持个性化记忆

### 2. 集群部署
未来可扩展为：
- 多实例MCP服务器
- 负载均衡
- 数据同步

## 相关文件

- `mock_mcp_server.py` - 模拟MCP服务器
- `start_mcp_server.bat` - MCP服务器启动器
- `deploy_mcp_server.bat` - 官方MCP服务器部署脚本
- `start_email_assistant.bat` - 邮件助手启动脚本（已集成MCP）
- `test_mcp_connection_simple.py` - 连接测试脚本
- `src/services/mcp_memory_service.py` - MCP服务接口
- `MCP_SERVER_FIX.md` - 问题修复指南
- `MCP_SERVER_DEPLOYMENT_GUIDE.md` - 详细部署指南

## 更新日志

### 2025-12-26 重大更新
1. ✅ 修复MCP服务器连接错误
2. ✅ 创建智能MCP服务器启动系统
3. ✅ 更新邮件助手启动脚本
4. ✅ 实现完整的本地部署方案
5. ✅ 添加详细的文档和测试

### 2025-12-26 功能增强
1. ✅ 支持模拟和官方MCP服务器
2. ✅ 实现用户命名空间隔离
3. ✅ 添加连接测试和验证
4. ✅ 完善故障排除指南

## 技术支持

### 快速诊断
```bash
# 运行诊断脚本
python diagnose_mcp_issues.py
```

### 常见问题
1. **Q**: MCP服务器启动失败？
   **A**: 检查Python和Flask安装，运行 `pip install Flask`

2. **Q**: 连接被拒绝？
   **A**: 确认端口8000未被占用，检查防火墙设置

3. **Q**: 记忆数据丢失？
   **A**: 模拟服务器使用内存存储，重启后丢失。生产环境使用官方服务器。

## 结论

已成功实现本地MCP记忆服务器的完整部署方案，解决了原始连接错误问题。系统现在提供：

1. **可靠连接**: MCP服务器自动启动和验证
2. **灵活选择**: 模拟服务器（开发）和官方服务器（生产）
3. **无缝集成**: 邮件助手自动使用MCP服务
4. **完善文档**: 详细的部署、测试和故障排除指南

用户现在可以正常运行邮件助手系统，享受完整的记忆功能支持。