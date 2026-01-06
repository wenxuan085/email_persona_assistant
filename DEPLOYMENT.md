# 邮件助手快速部署指南

本文档提供基于人设的自动邮件助手的快速部署步骤，适用于Windows服务器环境。

## 前置条件

- Python 3.9+ 已安装并添加到PATH
- Azure应用注册（获取客户端ID、租户ID、客户端密钥）
- DeepSeek API密钥
- Outlook/Microsoft 365邮箱账户
- Windows Server 2016+（或Windows 10/11用于测试）

## 1. 获取代码

```bash
git clone <repository-url>
cd email_persona_assistant
```

## 2. 安装依赖

```bash
pip install -r requirements.txt
```

## 3. 设置环境变量

设置必要的环境变量（或直接在配置文件中填写）：

**Windows (命令提示符):**
```cmd
setx DEEPSEEK_API_KEY "your_api_key_here"
```

**PowerShell:**
```powershell
[Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "your_api_key_here", "User")
```

**Linux/macOS:**
```bash
echo 'export DEEPSEEK_API_KEY="your_api_key_here"' >> ~/.bashrc
source ~/.bashrc
```

## 4. 配置文件

### 4.1 Outlook API配置 (`config/outlook_config.json`)
```json
{
  "client_id": "你的Azure应用客户端ID",
  "tenant_id": "你的租户ID",
  "client_secret": "你的客户端密钥",
  "redirect_uri": "http://localhost:8000/callback",
  "scopes": ["Mail.Read", "Mail.Send", "Mail.ReadWrite", "User.Read"]
}
```

### 4.2 人设配置 (`config/persona.json`)
使用默认配置或根据需求修改。

### 4.3 白名单配置 (`config/senders.txt`)
添加允许自动回复的邮箱地址，每行一个：
```
example@example.com
friend@domain.com
```

### 4.4 触发规则 (`config/triggers.json`)
默认配置已启用自动回复、主动发送和节日触发。

## 5. OAuth认证

运行OAuth认证脚本，按照提示完成Azure应用授权：

```bash
scripts\setup_oauth.bat
```

## 6. 安装Windows服务

```bash
scripts\install_service.bat
```

按照提示完成服务安装。

## 7. 启动服务

```bash
net start EmailPersonaAssistant
```

检查服务状态：
```bash
sc query EmailPersonaAssistant
```

## 8. 验证安装

### 8.1 检查日志
```bash
tail -f logs/email_assistant.log
```
查看是否有“所有组件初始化完成”、“邮件助手已启动”等日志，确保无错误。

### 8.2 手动触发邮件检查（可选）
在项目目录下运行：
```bash
python -c "from src.main import EmailPersonaAssistant; assistant = EmailPersonaAssistant(); assistant._check_emails()"
```

### 8.3 发送测试邮件
向白名单中的邮箱发送一封测试邮件，等待几分钟检查是否收到自动回复。

## 9. 日常管理

- **停止服务**：`net stop EmailPersonaAssistant`
- **重启服务**：`net stop EmailPersonaAssistant && net start EmailPersonaAssistant`
- **查看服务状态**：`sc query EmailPersonaAssistant`
- **卸载服务**：运行 `scripts\uninstall_service.bat`

## 10. 故障排除

如果遇到问题，请检查：

1. **服务无法启动**：查看Windows事件日志或 `logs/email_assistant.log` 中的错误信息。
2. **OAuth认证失败**：检查Azure应用配置、重定向URI和权限。
3. **DeepSeek API不可用**：确认 `DEEPSEEK_API_KEY` 环境变量设置正确，并检查网络连接。
4. **邮件发送失败**：检查Outlook API权限和收件人邮箱地址。

详细故障排除请参阅 [README.md](README.md) 中的“故障排除”章节。

---

**提示**：首次部署建议在测试环境中进行，使用测试邮箱验证功能正常后再部署到生产环境。