# 基于人设的自动邮件助手

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

一个运行于Windows服务器环境的智能邮件助手，集成Outlook API、DeepSeek API和MCP记忆服务器，具备农历节日感知能力，完全由用户自定义人设驱动。

## ✨ 核心功能

### 1. 🧠 人设驱动
- **完全自定义人设**：通过JSON或Markdown定义助手的性格、语气、兴趣、知识背景
- **动态状态更新**：记录近期经历，保持对话连贯性
- **风格一致性**：确保所有邮件回复符合设定的人设

### 2. 📧 邮件自动化
- **自动回复**：监控白名单发件人邮件，智能生成符合人设的回复
- **主动发送**：按随机间隔（2-7天）主动发送生活分享邮件
- **节日触发**：农历/公历节日自动发送特别问候
- **纯文本处理**：专注于文本内容，不处理附件

### 3. 🧠 长期记忆系统
- **对话历史**：通过MCP Memory Server存储所有邮件往来记录
- **用户偏好**：记录用户兴趣、重要日期等信息
- **话题管理**：避免重复分享相同内容，保持话题新鲜度

### 4. 📅 农历节日感知
- **农历计算**：公历转农历，支持传统节日
- **节日优先级**：高/中/低优先级管理
- **节气支持**：可选二十四节气问候

### 5. 👥 多账户与用户导向结构（新）
- **用户‑邮箱‑人设三层架构**：灵活管理不同客户或团队的多个邮箱
- **配置继承**：用户级配置（API密钥、节日设置）可被下属邮箱继承
- **记忆隔离**：每个用户拥有独立的MCP命名空间，防止记忆混淆

### 6. 🎯 前端简化模型（新）
- **简化数据模型**：一个自动回复邮箱对应一个人设md文件，并对应一个用户邮箱
- **移除冗余配置**：取消独立的senders.txt文件，使用user_email字段作为收件人
- **统一回复策略**：将用户配置中的reply_strategy合并到邮箱配置
- **精简页面数量**：从12个页面减少到9个，移除冗余配置页面
- **配置步骤简化**：用户配置步骤减少50%，配置项减少30%

### 7. ⏱️ 排队与打断功能（新）
- **智能回复时间决策**：AI根据人设、邮件内容和时间动态决定最佳回复时间
- **邮件队列管理**：待回复邮件持久化存储，支持优先级和状态管理
- **打断处理机制**：新邮件到达时评估紧急程度，支持临时回复和计划调整
- **回复合并判断**：AI判断同一发件人的多封邮件是否应合并回复

### 7. 🔧 动态提示词生成（新）
- **上下文感知提示词**：基于时间、人设、记忆、触发条件动态构建提示词，而非使用固定模板
- **智能话题选择**：随机日期触发时，基于对话历史、用户偏好和人设兴趣进行加权话题选择
- **时间上下文集成**：自动检测节日、特殊日期、节气，生成自然的时间描述

### 8. 🖥️ 配置集成与管理（新）
- **单一文件配置导出**：将所有核心配置文件打包为单个JSON文件，便于备份和迁移
- **Web配置编辑器**：基于Flask的图形化界面，实时编辑所有配置项
- **配置验证**：启动时自动验证配置完整性和正确性
- **迁移工具**：提供从旧版扁平账户结构到新版用户导向结构的自动迁移

### 9. 🔌 多模式Outlook集成
- **Graph API模式**：使用Microsoft Graph API（推荐，功能完整）
- **COM模式**：通过Outlook桌面客户端直接操作（无需Azure应用，适合本地部署）
- **OAuth 2.0设备代码流**：适配服务器环境的无交互认证

## 🚀 快速开始

### 前置条件
- Python 3.9+
- Azure应用注册（Graph API模式）或已安装的Outlook客户端（COM模式）
- DeepSeek API密钥
- Outlook/Microsoft 365邮箱账户
- Windows Server 2016+（或Windows 10/11用于测试）

### 1. 获取代码
```bash
git clone <repository-url>
cd email_persona_assistant
```

### 2. 安装依赖
```bash
pip install -r requirements.txt
```

### 3. 设置环境变量
```bash
# Windows (命令提示符)
setx DEEPSEEK_API_KEY "your_api_key_here"

# PowerShell
[Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "your_api_key_here", "User")

# Linux/macOS
echo 'export DEEPSEEK_API_KEY="your_api_key_here"' >> ~/.bashrc
source ~/.bashrc
```

### 4. 基础配置
复制示例配置文件并修改关键项：
```bash
cp config/outlook_config.com.example.json config/outlook_config.com.json
cp config/persona.json.example config/persona.json
```

### 5. 启动Web配置编辑器（推荐）
```bash
python run_config_editor.py
```
访问 http://127.0.0.1:5000 使用图形界面完成剩余配置。

### 6. 安装Windows服务
```bash
scripts\install_service.bat
net start EmailPersonaAssistant
```

### 7. 验证安装
检查服务状态：
```bash
sc query EmailPersonaAssistant
```
查看日志：
```bash
tail -f logs/email_assistant.log
```

## ⚙️ 配置详解

### 配置文件结构
```
config/
├── users.json                    # 用户主配置
├── mailboxes.json               # 邮箱配置
├── deepseek_config.json         # DeepSeek API配置
├── triggers.json                # 触发规则
├── service_config.json          # 服务配置
├── festivals.json               # 节日定义（可用户独立）
├── accounts.json                # 旧版多账户配置（兼容）
├── users/                       # 用户专属目录
│   ├── default/
│   │   ├── festivals.json       # 用户专属节日配置
│   │   └── mailboxes/
│   │       ├── default_mailbox/
│   │       │   ├── outlook_config.json
│   │       │   ├── persona.md
│   │       │   ├── senders.txt
│   │       │   └── triggers.json
│   │       └── ...
│   └── work/
│       └── ...
└── personas/                    # 共享人设目录（可选）
```

### 用户导向配置
系统支持三种配置模式：
- **旧版扁平模式**：使用`accounts.json`管理多个独立账户
- **新版用户导向模式**：使用`users.json`和`mailboxes.json`实现三层管理
- **简化模型模式**：使用`users.json`和`mailboxes.json`的简化版本，移除冗余配置

可通过Web界面或迁移工具无缝切换：
- 从扁平模式到用户导向模式：`python scripts/migrate_to_user_oriented.py`
- 从用户导向模式到简化模型：`python scripts/migrate_to_simplified_model.py`

### 简化模型配置
简化模型采用"一个自动回复邮箱对应一个人设md文件，并对应一个用户邮箱"的核心设计：

**邮箱配置示例** (`mailboxes.json`):
```json
{
  "version": "3.0",
  "schema": "simplified_v1",
  "mailboxes": [
    {
      "id": "work_mailbox",
      "name": "工作邮箱",
      "email": "sender@company.com",
      "user_email": "recipient@company.com",  // 收件邮箱（原白名单）
      "enabled": true,
      "persona_file": "personas/work_persona.md",
      "outlook_config": "config/outlook.json",
      "reply_strategy": {
        "default_mode": "ai_scheduled",
        "ai_scheduler_config": {
          "min_delay_hours": 0.5,
          "max_delay_hours": 168
        }
      }
    }
  ]
}
```

**主要改进**：
1. **移除senders.txt**：使用`user_email`字段替代独立的senders.txt文件
2. **统一回复策略**：将用户配置中的`reply_strategy`合并到邮箱配置
3. **简化配置步骤**：配置项减少30%，用户配置步骤简化50%
4. **精简页面数量**：从12个页面减少到9个，移除冗余配置页面

### 配置集成功能
**导出配置**：
```bash
python scripts/export_config.py --output config_backup.json
```

**导入配置**：
```bash
python scripts/import_config.py --input config_backup.json --force
```

**Web界面操作**：访问“配置管理”页面，一键导出/导入所有核心配置。

### Outlook配置模式
#### Graph API模式（推荐）
```json
{
  "mode": "graph",
  "client_id": "your_client_id",
  "tenant_id": "your_tenant_id",
  "client_secret": "your_client_secret",
  "redirect_uri": "http://localhost:8000/callback",
  "scopes": ["Mail.Read", "Mail.Send", "Mail.ReadWrite", "User.Read"]
}
```

#### COM模式（无需Azure应用）
```json
{
  "mode": "com",
  "profile": "默认",
  "mailbox": "user@example.com"
}
```

## 🏗️ 系统架构

```mermaid
graph TB
    subgraph "外部服务"
        Outlook[Microsoft Outlook]
        DeepSeek[DeepSeek API]
        MCP[MCP Memory Server]
    end

    subgraph "核心引擎"
        Main[主调度器]
        Queue[邮件队列管理器]
        Scheduler[回复调度器]
        Interrupt[打断处理器]
    end

    subgraph "配置与管理"
        Web[Web配置编辑器]
        Config[配置管理器]
        Validator[配置验证器]
    end

    subgraph "数据层"
        SQLite[(SQLite数据库)]
        Memory[(MCP长期记忆)]
        Logs[日志系统]
    end

    Outlook -->|邮件收发| Main
    Main -->|生成回复| DeepSeek
    Main -->|存储记忆| MCP
    Main -->|队列操作| Queue
    Queue -->|调度决策| Scheduler
    Queue -->|紧急处理| Interrupt
    Web -->|配置更新| Config
    Config -->|验证| Validator
    Validator -->|加载| Main
    Main -->|数据存储| SQLite
    Main -->|日志记录| Logs
```

### 组件说明
- **主调度器** (`src/main.py`)：协调所有组件，执行定时任务
- **邮件处理器** (`src/core/email_handler.py`)：处理邮件收发、回复生成
- **人设引擎** (`src/core/persona_engine.py`)：解析人设配置，维护状态
- **记忆管理器** (`src/core/memory_manager.py`)：对接MCP服务器，管理长期记忆
- **队列管理器** (`src/core/queue_manager.py`)：管理待回复邮件队列
- **回复调度器** (`src/core/reply_scheduler.py`)：智能决定回复时间
- **打断处理器** (`src/core/interruption_handler.py`)：处理紧急邮件
- **配置管理器** (`src/utils/config_exporter.py`, `config_importer.py`)：配置导入导出
- **Web配置编辑器** (`src/web/app.py`)：提供图形化配置界面

## 🖥️ 管理界面

系统内置基于Flask的Web配置编辑器，提供以下功能：

- **仪表板**：系统状态概览，服务运行状态
- **用户管理**：添加、编辑、删除用户，配置API密钥和节日设置
- **邮箱管理**：管理每个用户的邮箱，配置Outlook连接、白名单、触发器
- **人设编辑**：在线编辑Markdown格式的人设文件，实时预览
- **配置集成**：一键导出/导入所有配置，支持备份和迁移
- **配置验证**：实时验证配置完整性，提示错误和警告

启动编辑器：
```bash
python run_config_editor.py
```
然后访问 http://127.0.0.1:5000

## 🔄 工作流程

### 邮件处理流程
1. **监听阶段**
   - Graph API订阅收件箱变更（或COM轮询）
   - 白名单过滤
2. **动态提示词生成**
   - 收集时间上下文（节日、节气、特殊日期）
   - 加载人设上下文（性格、兴趣、约束）
   - 查询记忆上下文（近期对话、用户偏好）
   - 构建完整提示词
3. **回复生成**
   - 调用DeepSeek API生成个性化回复
   - 添加人设签名
   - 发送回复
4. **记忆存储**
   - 将对话记录存储到MCP服务器
   - 更新本地SQLite缓存

### 排队与打断流程
1. **新邮件到达** → 检查同一发件人是否有待回复邮件
   - 无：AI决策回复时间，加入队列
   - 有：进入打断处理流程
2. **打断处理** → 评估紧急程度
   - 紧急：发送临时回复，调整原计划
   - 非紧急：保持原队列
3. **队列处理** → 定期检查到期邮件，生成并发送回复

## 📊 记忆系统

### 本地存储 (SQLite)
- `conversation_history`：对话历史记录
- `user_preferences`：用户偏好
- `persona_state`：人设状态

### MCP Memory Server集成
- 长期记忆存储
- 语义搜索和检索
- 记忆相关性分析
- 自动记忆清理

### 记忆结构
```json
{
  "type": "conversation",
  "email": "user@example.com",
  "conversation_type": "incoming/proactive/festival",
  "content": "邮件内容摘要",
  "ai_response": "AI回复摘要",
  "timestamp": "ISO时间戳"
}
```

## 🛠️ 维护和监控

### 日志系统
- **控制台输出**：实时状态监控
- **文件日志**：轮转日志文件，保留5个备份
- **Windows事件日志**：系统级日志记录
- **JSON日志**：结构化日志（可选）

### 健康检查
- 每小时自动健康检查
- 组件状态监控
- 自动恢复机制

### 性能监控
- 邮件处理时间统计
- API调用成功率
- 内存使用监控

## 🔐 安全考虑

### 数据安全
- 邮件内容仅存储在本地和MCP服务器
- 敏感配置使用环境变量
- 访问令牌自动刷新
- 日志不记录敏感信息

### API安全
- 使用Azure AD OAuth 2.0认证
- 最小权限原则（仅所需API权限）
- API密钥环境变量管理
- 请求重试和错误处理

## 🐛 故障排除

### 环境验证
运行环境检查脚本：
```bash
python scripts/check_environment.py
```

### 常见问题

#### 1. OAuth认证失败
- 检查Azure应用配置
- 验证重定向URI
- 检查客户端ID/密钥

#### 2. DeepSeek API不可用
- 检查 `DEEPSEEK_API_KEY` 环境变量
- 验证网络连接
- 检查API配额

#### 3. 邮件发送失败
- 检查Outlook API权限
- 验证收件人邮箱
- 查看详细错误日志

#### 4. 节日检测不准确
- 检查系统时区设置
- 验证农历计算库
- 检查节日配置文件

#### 5. 简化模型迁移问题
- 检查数据迁移脚本：`python scripts/migrate_to_simplified_model.py --dry-run`
- 验证配置文件格式：确保`mailboxes.json`包含`user_email`字段
- 检查回滚脚本：`config/rollback_simplified_migration.py`是否存在
- 查看迁移日志：检查脚本输出和错误信息

### 日志位置
- `logs/email_assistant.log` - 主日志文件
- `logs/email_assistant.json.log` - JSON格式日志（如启用）
- Windows事件日志 - 应用日志

## 📝 自定义开发

### 添加新人设特征
1. 编辑 `config/persona.json` 或创建新人设Markdown文件
2. 在 `src/core/persona_engine.py` 中扩展解析逻辑
3. 在提示词模板中集成新特征

### 添加新节日
1. 编辑 `config/festivals.json`
2. 添加节日定义（农历/公历）
3. 可选：添加节日问候模板

### 集成其他AI服务
1. 创建新的服务类（参考 `src/services/deepseek_service.py`）
2. 更新 `EmailHandler` 初始化
3. 修改配置系统支持多AI服务

## 🤝 贡献

欢迎提交Issue和Pull Request！

### 开发环境设置
```bash
git clone <repository-url>
cd email_persona_assistant
pip install -r requirements.txt
pre-commit install  # 安装代码质量钩子
```

### 代码规范
- 使用Black进行代码格式化
- 使用Flake8进行代码检查
- 使用MyPy进行类型检查
- 提交前确保所有测试通过

### 测试
```bash
pytest tests/ -v
pytest tests/ --cov=src --cov-report=html
```

## 📄 许可证

本项目采用MIT许可证。详见LICENSE文件。

## 📞 支持

如有问题，请：
1. 查看详细日志
2. 检查配置文件
3. 查阅本文档
4. 提交Issue

---

**提示**：首次使用时，建议先在测试环境中运行，使用测试邮箱验证功能正常后再部署到生产环境。