# 延时回复功能部署检查清单

## 部署前检查

### 1. 环境检查
- [ ] **操作系统**: Windows 10/11, Linux, macOS
- [ ] **Python版本**: Python 3.8 或更高版本
- [ ] **内存**: 至少 2GB 可用内存
- [ ] **磁盘空间**: 至少 1GB 可用空间
- [ ] **网络连接**: 可访问邮件服务器和必要API

### 2. 依赖检查
- [ ] **Python包管理器**: pip 已安装并更新到最新版本
- [ ] **系统依赖**: 根据操作系统可能需要额外安装
- [ ] **虚拟环境**: 建议使用虚拟环境隔离依赖

### 3. 配置文件检查
- [ ] `config/service_config.json`: 服务配置存在且格式正确
- [ ] `config/reply_strategy_config.json`: 回复策略配置存在
- [ ] `config/outlook_config.json`: 邮件服务配置正确
- [ ] `config/users/`: 用户配置目录存在
- [ ] `config/delayed_reply/`: 延时回复专用配置（可选）

### 4. 数据库检查
- [ ] `data/` 目录存在且有写入权限
- [ ] 数据库文件路径可访问
- [ ] SQLite驱动正常工作

## 部署步骤

### 阶段1: 环境准备

#### 1.1 创建虚拟环境（推荐）
```bash
# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate
```

#### 1.2 安装依赖
```bash
# 安装基础依赖
pip install -r requirements.txt

# 安装开发依赖（可选）
pip install -r requirements-dev.txt
```

#### 1.3 验证安装
```bash
# 验证Python环境
python --version

# 验证关键依赖
python -c "import apscheduler; import flask; import sqlalchemy; print('依赖检查通过')"

# 运行环境检查脚本
python scripts/check_environment.py
```

### 阶段2: 配置设置

#### 2.1 复制配置文件模板
```bash
# 如果配置文件不存在，复制模板
if [ ! -f config/service_config.json ]; then
    cp config/service_config.example.json config/service_config.json
fi

if [ ! -f config/reply_strategy_config.json ]; then
    cp config/reply_strategy_config.example.json config/reply_strategy_config.json
fi
```

#### 2.2 配置邮件服务
编辑 `config/outlook_config.json`:
```json
{
  "enabled": true,
  "client_id": "YOUR_CLIENT_ID",
  "client_secret": "YOUR_CLIENT_SECRET",
  "tenant_id": "YOUR_TENANT_ID",
  "redirect_uri": "http://localhost:5000/auth/callback",
  "scopes": ["Mail.Send", "Mail.Read", "User.Read"]
}
```

#### 2.3 配置延时回复功能
编辑 `config/service_config.json`:
```json
{
  "delayed_reply": {
    "enabled": true,
    "default_strategy": "smart",
    "max_pending_tasks": 100,
    "cleanup_days": 30,
    "monitoring_interval": 60,
    
    "scheduler": {
      "jobstore": "sqlite",
      "timezone": "Asia/Shanghai",
      "misfire_grace_time": 60,
      "max_instances": 3,
      "coalesce": true
    }
  }
}
```

#### 2.4 配置用户和邮箱
```bash
# 创建用户配置目录
mkdir -p config/users/default/mailboxes/default_mailbox

# 创建发件人配置文件
echo "# 发件人重要性配置" > config/users/default/mailboxes/default_mailbox/senders.txt
echo "boss@company.com,5,直接上级" >> config/users/default/mailboxes/default_mailbox/senders.txt
echo "colleague@company.com,3,同事" >> config/users/default/mailboxes/default_mailbox/senders.txt
```

### 阶段3: 数据库初始化

#### 3.1 初始化数据库
```bash
# 运行数据库迁移脚本
python scripts/migrate_to_delayed_reply.py

# 验证数据库结构
python -c "
import sqlite3
conn = sqlite3.connect('data/email_history.db')
cursor = conn.cursor()
cursor.execute('SELECT name FROM sqlite_master WHERE type=\"table\"')
tables = cursor.fetchall()
print('数据库表:', tables)
conn.close()
"
```

#### 3.2 创建必要的数据表
检查以下表是否创建成功：
- [ ] `email_queue`: 邮件队列表
- [ ] `task_metadata`: 任务元数据表
- [ ] `delayed_reply_tasks`: 延时回复任务表（可选）
- [ ] `delayed_reply_metrics`: 监控指标表（可选）

### 阶段4: 服务启动

#### 4.1 启动主服务
```bash
# 启动邮件人设助手主服务
python src/main.py --config config/service_config.json

# 或者使用启动脚本
./start_email_assistant.bat  # Windows
./start_email_assistant.sh   # Linux/macOS
```

#### 4.2 启动Web管理界面
```bash
# 启动Web服务（如果未集成在主服务中）
python src/web/app.py --port 5000 --debug
```

#### 4.3 验证服务状态
```bash
# 检查服务进程
ps aux | grep -E "(main.py|app.py)"

# 检查端口监听
netstat -tlnp | grep :5000

# 访问Web界面
curl http://localhost:5000/health
```

### 阶段5: 功能验证

#### 5.1 基本功能测试
```bash
# 运行单元测试
python -m pytest tests/test_delayed_reply_system.py -v

# 运行集成测试
python scripts/test_delayed_reply_integration.py

# 运行端到端测试
python scripts/verify_delayed_reply_system.py
```

#### 5.2 邮件处理测试
```bash
# 创建测试邮件
python -c "
import json
from datetime import datetime

test_email = {
    'email_id': 'test_deploy_001',
    'sender_email': 'test@example.com',
    'sender_name': '测试用户',
    'subject': '部署测试邮件',
    'body': '这是一封用于验证延时回复功能部署的测试邮件。',
    'received_time': datetime.now().isoformat(),
    'account_id': 'default'
}

with open('data/test_email.json', 'w') as f:
    json.dump(test_email, f, indent=2, ensure_ascii=False)

print('测试邮件已创建: data/test_email.json')
"
```

#### 5.3 手动触发邮件处理
```python
# 使用Python交互式环境测试
from src.core.delayed_reply_integrator import DelayedReplyIntegrator
import json

# 初始化集成器
integrator = DelayedReplyIntegrator("data/email_history.db")
integrator.start()

# 加载测试邮件
with open("data/test_email.json", "r") as f:
    email_data = json.load(f)

# 处理邮件
result = integrator.process_email(email_data)
print("处理结果:", json.dumps(result, indent=2, ensure_ascii=False))

# 检查任务是否创建
if result.get("success") and result.get("execution", {}).get("task_id"):
    task_id = result["execution"]["task_id"]
    task_status = integrator.task_scheduler.get_task_status(task_id)
    print("任务状态:", task_status)
```

#### 5.4 Web界面验证
1. 打开浏览器访问 `http://localhost:5000/delayed_reply`
2. 验证以下功能：
   - [ ] 页面正常加载
   - [ ] 任务统计显示正确
   - [ ] 待处理任务列表显示
   - [ ] 系统状态信息显示
   - [ ] 操作按钮可用（取消、重新安排等）

## 生产环境部署

### 1. 安全配置

#### 1.1 保护敏感信息
- [ ] 将敏感配置移到环境变量
- [ ] 使用配置文件加密
- [ ] 设置适当的文件权限

#### 1.2 环境变量配置
```bash
# 创建.env文件
cat > .env << EOF
# 邮件服务配置
OUTLOOK_CLIENT_ID=your_client_id
OUTLOOK_CLIENT_SECRET=your_client_secret
OUTLOOK_TENANT_ID=your_tenant_id

# 数据库配置
DATABASE_PATH=data/email_history.db
DATABASE_ENCRYPTION_KEY=your_encryption_key

# 服务配置
SERVICE_PORT=5000
SERVICE_DEBUG=false
LOG_LEVEL=INFO
EOF

# 设置文件权限
chmod 600 .env
```

#### 1.3 配置文件加密
```python
# 使用加密的配置文件
from cryptography.fernet import Fernet

# 生成密钥
key = Fernet.generate_key()
cipher = Fernet(key)

# 加密配置
config = {"password": "secret"}
encrypted = cipher.encrypt(json.dumps(config).encode())
```

### 2. 性能优化

#### 2.1 数据库优化
```sql
-- 创建索引
CREATE INDEX IF NOT EXISTS idx_task_metadata_status 
ON task_metadata(status, scheduled_time);

CREATE INDEX IF NOT EXISTS idx_email_queue_status 
ON email_queue(status, scheduled_reply_time);

-- 设置WAL模式（提高并发性能）
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
```

#### 2.2 内存优化
```json
{
  "delayed_reply": {
    "cache_size": 1000,
    "max_pending_tasks": 500,
    "cleanup_days": 7,
    "scheduler": {
      "thread_pool_size": 10,
      "process_pool_size": 3
    }
  }
}
```

#### 2.3 连接池配置
```python
# 数据库连接池配置
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    'sqlite:///data/email_history.db',
    poolclass=QueuePool,
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=3600
)
```

### 3. 高可用性配置

#### 3.1 进程管理
```bash
# 使用systemd管理服务（Linux）
# /etc/systemd/system/email-assistant.service
[Unit]
Description=Email Persona Assistant
After=network.target

[Service]
Type=simple
User=emailuser
WorkingDirectory=/opt/email_persona_assistant
Environment="PATH=/opt/email_persona_assistant/venv/bin"
ExecStart=/opt/email_persona_assistant/venv/bin/python src/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

#### 3.2 监控和告警
```json
{
  "monitoring": {
    "enabled": true,
    "metrics_interval": 60,
    "alert_thresholds": {
      "pending_tasks": 100,
      "failed_tasks_24h": 10,
      "avg_processing_time": 300,
      "memory_usage_mb": 500
    },
    "notification": {
      "email": "admin@example.com",
      "slack_webhook": "https://hooks.slack.com/..."
    }
  }
}
```

#### 3.3 备份策略
```bash
#!/bin/bash
# backup_delayed_reply.sh
BACKUP_DIR="/backup/email_assistant"
DATE=$(date +%Y%m%d_%H%M%S)

# 创建备份
mkdir -p $BACKUP_DIR/$DATE

# 备份数据库
cp data/email_history.db $BACKUP_DIR/$DATE/

# 备份配置
tar -czf $BACKUP_DIR/$DATE/config.tar.gz config/

# 备份日志
tar -czf $BACKUP_DIR/$DATE/logs.tar.gz logs/

# 保留最近7天的备份
find $BACKUP_DIR -type d -mtime +7 -exec rm -rf {} \;
```

### 4. 扩展性配置

#### 4.1 负载均衡
```python
# 多实例配置
{
  "instance_id": "instance_01",
  "cluster_mode": true,
  "cluster_nodes": [
    "http://node1:5000",
    "http://node2:5000",
    "http://node3:5000"
  ],
  "task_distribution": "round_robin"
}
```

#### 4.2 外部数据库
```python
# 使用PostgreSQL或MySQL
DATABASE_URL = "postgresql://user:password@localhost/email_assistant"
# 或
DATABASE_URL = "mysql://user:password@localhost/email_assistant"
```

## 部署验证清单

### 功能验证
- [ ] 邮件接收和处理正常
- [ ] 延时回复任务正确创建
- [ ] 任务按时执行
- [ ] Web管理界面可访问
- [ ] 监控指标正常收集
- [ ] 告警功能正常工作

### 性能验证
- [ ] 单邮件处理时间 < 1秒
- [ ] 内存使用 < 500MB
- [ ] 数据库响应时间 < 100ms
- [ ] 支持并发处理 > 10个邮件/秒

### 稳定性验证
- [ ] 服务可连续运行24小时无异常
- [ ] 数据库连接稳定
- [ ] 网络中断后自动恢复
- [ ] 任务失败后正确重试

### 安全验证
- [ ] 配置文件权限正确
- [ ] 敏感信息加密存储
- [ ] API接口有适当认证
- [ ] 日志不包含敏感信息

## 故障排除

### 常见问题

#### 1. 服务启动失败
**症状**: 服务无法启动，报错信息显示依赖缺失或配置错误
**解决方案**:
```bash
# 检查依赖
pip install -r requirements.txt --upgrade

# 检查配置
python scripts/config_validator.py

# 查看详细错误
python src/main.py --debug
```

#### 2. 数据库连接失败
**症状**: 数据库相关操作失败，日志显示连接错误
**解决方案**:
```bash
# 检查数据库文件
ls -la data/*.db

# 修复数据库
sqlite3 data/email_history.db ".recover" | sqlite3 data/email_history.db.fixed
mv data/email_history.db.fixed data/email_history.db

# 检查权限
chmod 644 data/email_history.db
```

#### 3. 邮件发送失败
**症状**: 任务执行失败，错误信息显示邮件发送问题
**解决方案**:
```bash
# 检查邮件配置
python scripts/test_outlook_com.py

# 测试邮件发送
python -c "
from src.core.email_handler import EmailHandler
handler = EmailHandler('config/outlook_config.json')
test_result = handler.send_test_email()
print('测试结果:', test_result)
"
```

#### 4. 性能问题
**症状**: 系统响应缓慢，任务处理延迟
**解决方案**:
```bash
# 查看系统资源
top  # 或 htop

# 优化数据库
sqlite3 data/email_history.db "VACUUM; ANALYZE;"

# 调整配置
# 减少max_pending_tasks，增加cleanup频率
```

### 紧急恢复步骤

#### 1. 服务不可用
```bash
# 1. 停止服务
pkill -f "python.*main.py"

# 2. 备份当前状态
cp data/email_history.db data/email_history.db.backup.$(date +%Y%m%d_%H%M%S)

# 3. 检查日志
tail -100 logs/email_assistant.log

# 4. 修复问题后重启
python src/main.py --config config/service_config.json
```

#### 2. 数据损坏
```bash
# 1. 停止服务
pkill -f "python.*main.py"

# 2. 从备份恢复
cp /backup/email_assistant/latest/email_history.db data/email_history.db

# 3. 运行数据修复脚本
python scripts/database_migrator.py --repair

# 4. 重启服务
python src/main.py
```

#### 3. 配置错误
```bash
# 1. 恢复默认配置
cp config/service_config.example.json config/service_config.json
cp config/reply_strategy_config.example.json config/reply_strategy_config.json

# 2. 重新配置
# 编辑配置文件，使用正确的值

# 3. 验证配置
python scripts/config_validator.py

# 4. 重启服务
python src/main.py
```

## 维护计划

### 日常维护
- [ ] 检查服务状态
- [ ] 查看错误日志
- [ ] 监控系统资源
- [ ] 备份重要数据

### 每周维护
- [ ] 清理旧日志
- [ ] 优化数据库
- [ ] 更新依赖包
- [ ] 检查磁盘空间

### 每月维护
- [ ] 全面系统检查
- [ ] 性能测试
- [ ] 安全审计
- [ ] 备份恢复测试

## 联系支持

### 紧急支持
- **电话**: +86-XXX-XXXX-XXXX
- **邮箱**: support@example.com
- **工作时间**: 周一至周五 9:00-18:00

### 文档资源
- 用户指南: `docs/delayed_reply_user_guide.md`
- 配置说明: `