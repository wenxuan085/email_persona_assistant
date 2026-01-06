# 邮件助手系统快速启动指南

## 问题修复总结

已成功修复诊断服务反复轮询但无进展的问题：

### 修复的问题
1. **前端与后端字段名不匹配**：
   - 修复前：前端期望 `status.state`，后端返回 `status.status`
   - 修复后：前端使用 `status.status`
   
2. **步骤字段名不匹配**：
   - 修复前：前端期望 `status.steps`，后端返回 `status.step_results`
   - 修复后：前端使用 `status.step_results`
   
3. **步骤ID定义不一致**：
   - 修复前：前端步骤ID与后端不匹配
   - 修复后：更新前端步骤ID以匹配后端

### 验证结果
✅ 所有修复已通过验证，诊断功能现在可以正常工作。

## 一键启动脚本

提供了两种启动方式：

### 1. Windows批处理脚本（推荐Windows用户）
```bash
双击运行: start_email_assistant.bat
```

### 2. Python脚本（跨平台，推荐macOS/Linux用户）
```bash
python start_email_assistant.py
```

## 启动脚本功能

### 自动检查环境
- ✅ 检查Python版本（需要3.8+）
- ✅ 检查并安装依赖（Flask等）
- ✅ 检查配置文件目录
- ✅ 创建示例配置文件（如果不存在）

### 自动启动服务
- ✅ 启动Flask后端服务（端口5000）
- ✅ 自动打开浏览器访问前端界面
- ✅ 显示后端日志和控制面板

### 访问地址
- 前端界面：http://127.0.0.1:5000
- 诊断功能：http://127.0.0.1:5000/#diagnostics

## 主要功能

### 1. 配置管理
- 用户配置管理
- 邮箱账户配置
- 人设（Persona）配置
- 触发条件配置
- 白名单管理

### 2. 一键诊断
- 配置文件完整性验证
- Outlook COM连接测试
- DeepSeek API连通性测试
- MCP服务器测试
- 系统资源检查
- 自动生成修复建议

### 3. 邮件处理
- 自动邮件监控
- 智能回复生成
- 邮件队列管理
- 记忆存储功能

## 故障排除

### 常见问题

#### 1. 诊断服务反复轮询
**问题**：诊断启动后，前端不断轮询但无进展
**解决**：已修复，确保使用最新代码

#### 2. Outlook COM连接失败
**问题**：Outlook COM测试失败
**解决**：
- 确保Microsoft Outlook已安装并登录
- 检查Python架构（32位/64位）与Outlook匹配
- 尝试以管理员身份运行
- 或启用测试模式（修改`outlook_config.json`中的`test_mode: true`）

#### 3. 依赖安装失败
**解决**：
```bash
pip install -r requirements.txt
```

#### 4. 端口5000被占用
**解决**：
- 停止占用5000端口的其他程序
- 或修改`src/web/app.py`中的端口号

## 配置文件说明

### 核心配置文件
1. `config/outlook_config.json` - Outlook连接配置
2. `config/users.json` - 用户配置
3. `config/mailboxes.json` - 邮箱配置
4. `config/personas/` - 人设文件目录
5. `config/deepseek_config.json` - DeepSeek API配置

### 启用测试模式
如果不想进行实际的Outlook连接测试，可以启用测试模式：
```json
{
  "mode": "com",
  "test_mode": true,
  "simulate_emails": true
}
```

## 开发与调试

### 运行测试
```bash
# 运行诊断测试
python debug_diagnostic_test.py

# 验证修复
python verify_fix.py
```

### 查看日志
- 后端日志：控制台输出
- 应用日志：`logs/email_assistant.log`

## 技术支持

如果遇到问题：
1. 检查日志文件获取详细错误信息
2. 运行诊断功能获取修复建议
3. 查看`一键自检功能测试报告.md`了解系统状态

---

**系统状态**：✅ 诊断功能已修复，所有系统正常